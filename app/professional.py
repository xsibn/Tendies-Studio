from localization import tr
"""Offline composition renderer and professional project helpers."""
import copy, math, tempfile, base64, json, shutil
from pathlib import Path
from job_control import no_cancel, run_ffmpeg
from PIL import Image, ImageChops, ImageDraw
import engine as E
import motion as M
import layer_groups as LG
from image_motion import spun_pose
import effects as F
import devices as D
from virtual_camera import project_pose as camera_pose, active as camera_active
from motion_curve import ease
PROPS=('x','y','scale','opacity','rotation')
DEFAULTS={'blur':0,'brightness':1,'contrast':1,'saturation':1,'glow':0,'feather':0}
def effects_at(l,t):
    out=dict(l.get('effects',{})); keys=l.get('effect_keys',{})
    for prop,values in keys.items():
        base=out.get(prop,DEFAULTS.get(prop,0)); pts={0.:base,1.:base};pts.update({float(k):v for k,v in values.items()}); times=sorted(pts)
        for a,b in zip(times,times[1:]):
            if a<=t<=b:out[prop]=pts[a]+(pts[b]-pts[a])*(t-a)/(b-a);break
    return out

def frame_image(l,t,duration):
    data=l['image']; frames=l.get('frames',[])
    if frames:data=frames[E.video_frame_index(len(frames),t)]
    if l.get('particles'):data=F.particle_at(l,t*duration,t)
    local=dict(l,effects=effects_at(l,t));return F.layer_image(local,data,cache=not frames and not l.get("effect_keys"))

def render_frame(p,t,a='Lock',b='Home',resolution=None):
    w,h,pw,ph,_=D.spec(p);pw,ph=resolution or (pw,ph);sx,sy=pw/w,ph/h
    if M.active(p):
        return M.render(p,t,a,b,(pw,ph)).convert('RGB')
    im=Image.new('RGBA',(pw,ph),p['bg'])
    for group in E.GROUPS:
        for l in p['layers']:
            if l['group']!=group or l.get('hidden') or l.get('is_null'):continue
            x,y,z,o,r=spun_pose(l,camera_pose(p,l,LG.world_pose(p,l,a,b,t),t),t*p['duration'])
            if o<=0:continue
            src=E.decode(frame_image(l,t,p['duration']))
            # Inverse affine maps directly into the output, avoiding enormous overscan allocations.
            theta=math.radians(r);c,s=math.cos(theta),math.sin(theta); iw,ih=src.size; u=iw/max(.001,l['w']*z);v=ih/max(.001,l['h']*z);cy=h-y
            coeff=(c*u/sx,-s*u/sy,iw/2-u*(c*x-s*cy),s*v/sx,c*v/sy,ih/2-v*(s*x+c*cy))
            layer=src.transform((pw,ph),Image.Transform.AFFINE,coeff,Image.Resampling.BICUBIC)
            if o<1:layer.putalpha(layer.getchannel('A').point(lambda k:round(k*max(0,min(1,o)))))
            im.alpha_composite(layer)
    return im.convert('RGB')

def render_blur(p,t,a,b,resolution,samples=1,fps=30):
    if samples<=1:return render_frame(p,t,a,b,resolution)
    result=None
    for i in range(samples):
        tt=max(0,min(1,t+(i/(samples-1)-.5)/(fps*p['duration'])))
        f=render_frame(p,tt,a,b,resolution);result=f if result is None else Image.blend(result,f,1/(i+1))
    return result

def export_mp4(p,path,ffmpeg,a='Lock',b='Home',fps=30,half=False,blur=1,gpu=False, *, checkpoint=no_cancel):
    _,_,w,h,_=D.spec(p);w,h=(w//2,h//2) if half else (w,h);w+=w%2;h+=h%2
    count=max(2,math.ceil(p['duration']*fps)+1)
    if count>1801:raise ValueError('Maximum 1801 frames per export')
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)
        for i in range(count):
            checkpoint()
            render_blur(p,i/(count-1),a,b,(w,h),blur,fps).save(d/f'{i:05d}.png')
        output=d/'output.mp4'; common=[ffmpeg,'-y','-v','error','-framerate',str(fps),'-i',str(d/'%05d.png'),'-pix_fmt','yuv420p','-movflags','+faststart']
        for codec in (['h264_nvenc','libx264'] if gpu else ['libx264']):
            r=run_ffmpeg(common+['-c:v',codec,str(output)],capture_output=True,check=False,timeout=600,checkpoint=checkpoint)
            if r.returncode==0:shutil.copyfile(output,path);return codec
        raise RuntimeError(r.stderr.decode(errors='replace'))

def compatibility(p):
    notes=[]
    if any(l.get('frames') for l in p['layers']):notes.append(tr('Видео: стабильный .tendies содержит первый кадр; покадровый экспорт экспериментальный.'))
    if any(l.get('particles') or l.get('effect_keys') for l in p['layers']):notes.append(tr('Частицы и анимированные эффекты: динамика доступна в MP4; .tendies — статический слой.'))
    if camera_active(p):
        from motion_ui import tx
        notes.append(tx('Камера доступна в Motion и MP4. Native iOS и Advanced CAML не передают движение камеры.',
                        'Use Motion or MP4 for camera effects. Native iOS and Advanced CAML omit camera motion.'))
    if any(l.get('curves') or l.get('keys') or E.dynamic_rotation(l) for l in p['layers']):notes.append(tr('Кривые и ключи CAML требуют проверки на iPhone.'))
    if p.get('device',D.DEFAULT)!=D.DEFAULT:notes.append(tr('Выбранная модель iPhone требует проверки на устройстве.'))
    return notes

def frame_project(p,a='Lock',b='Home',fps=8, *, checkpoint=no_cancel):
    """Experimental: a flattened image sequence encoded as discrete opacity keys."""
    count=min(48,max(2,math.ceil(p['duration']*fps)+1));out=copy.deepcopy(p);out['layers']=[];w,h=D.size(p)
    for i in range(count):
        checkpoint()
        im=render_frame(p,i/(count-1),a,b,(w*2,h*2));l=E.make_layer(E.png(im),f'Frame {i+1}',(w,h));l['w'],l['h']=w,h;l['ease']='linear';l['discrete_frame']=True
        l['poses']={k:[w/2,h/2,1,float(i==0),0] for k in E.STATES};l['poses'][b][3]=float(i==count-1)
        keys={};
        for j in range(1,count-1):keys[str(j/(count-1))]=[w/2,h/2,1,float(j==i),0]
        l['keys']={a+'>'+b:keys};out['layers'].append(l)
    return out

def remove_background(data):
    from automask import remove_background as run
    return run(data)
