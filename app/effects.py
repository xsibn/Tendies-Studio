"""Non-destructive raster effects and deterministic particle simulation."""
import math, random, functools, copy, base64, io
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
import engine as E
from job_control import no_cancel

@functools.lru_cache(maxsize=24)
def render(data, blur=0, brightness=1, contrast=1, saturation=1, glow=0, mask=(), feather=0, invert=False):
    im=color_mask(E.decode(data),brightness,contrast,saturation,mask,feather,invert)
    return base64.b64encode(E.png(blur_glow(im,blur,glow))).decode()


def color_mask(im,brightness,contrast,saturation,mask,feather,invert):
    if not mask and brightness==contrast==saturation==1:
        return im
    alpha=im.getchannel('A'); rgb=im.convert('RGB')
    for cls,v in [(ImageEnhance.Brightness,brightness),(ImageEnhance.Contrast,contrast),(ImageEnhance.Color,saturation)]:
        if v!=1:rgb=cls(rgb).enhance(v)
    im=rgb.convert('RGBA');im.putalpha(alpha)
    del rgb
    if mask:
        m=Image.new('L',im.size);ImageDraw.Draw(m).polygon([(x*im.width,y*im.height) for x,y in mask],fill=255)
        if feather:m=m.filter(ImageFilter.GaussianBlur(feather))
        if invert:m=ImageChops.invert(m)
        im.putalpha(ImageChops.multiply(alpha,m))
    return im


def blur_glow(im,blur,glow):
    if blur:im=im.filter(ImageFilter.GaussianBlur(blur))
    if glow:
        halo=Image.new('RGBA',im.size,(190,166,255,0));halo.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(glow)));im=Image.alpha_composite(halo,im)
    return im

def layer_image(l,data=None,*,cache=True):
    data=data or l['image'];f=l.get('effects',{});m=l.get('mask',[])
    if not f and not m:return data
    process = render if cache else render.__wrapped__
    return process(data, f.get('blur',0),f.get('brightness',1),f.get('contrast',1),f.get('saturation',1),f.get('glow',0),tuple(tuple(p) for p in m),f.get('feather',0),f.get('invert',False))

PARTICLE_SIZE = (585, 1266)
PARTICLE_FPS = 12


def particle_mode(layer):
    mode = layer.get('particles', {}).get('playback')
    return mode if mode in ('loop', 'gesture') else 'static'


def particle_frames(layer):
    return range(max(2, round(layer['particles'].get('period', 2) * PARTICLE_FPS)))


def particle_index(layer, elapsed, progress):
    count = len(particle_frames(layer))
    if particle_mode(layer) == 'gesture':
        return E.video_frame_index(count, progress)
    return int(max(0, elapsed) * PARTICLE_FPS) % count


@functools.lru_cache(maxsize=24)
def particles(kind,count,seed,speed,size,t,texture=None,period=0):
    return base64.b64encode(E.png(particle_surface(kind,count,seed,speed,size,t,texture,period))).decode()


def particle_surface(kind,count,seed,speed,size,t,texture=None,period=0):
    im=Image.new('RGBA',PARTICLE_SIZE);d=ImageDraw.Draw(im);r=random.Random(seed)
    sprite = E.decode(texture).copy() if kind == 'Custom' and texture else None
    if sprite:
        sprite.thumbnail((size * 8, size * 8), Image.Resampling.LANCZOS)
    for _ in range(count):
        x=r.random()*585;y=r.random()*1266;v=r.uniform(.5,1.5);rad=r.uniform(.5,1.5)*size;alpha=r.randint(70,235)
        if period:
            phase = math.tau * (t % period) / period
            amplitude = min(210, speed * v * period / math.tau)
            y = (y + amplitude * math.sin(phase)) % 1266
            x = (x + amplitude * .3 * (1-math.cos(phase))) % 585
        else:
            y=(y+t*speed*v*(1 if kind in ('Snow','Rain') else -1))%1266;x=(x+math.sin(t*2+y*.01)*12)%585
        if kind=='Rain':d.line((x,y,x-5,y+rad*8),fill=(160,200,255,alpha),width=max(1,int(rad/2)))
        elif sprite:
            im.alpha_composite(sprite, (round(x-sprite.width/2), round(y-sprite.height/2)))
        elif kind == 'Bubbles':
            d.ellipse((x-rad*2,y-rad*2,x+rad*2,y+rad*2),outline=(139,219,255,alpha),width=max(1,int(rad/3)))
        elif kind == 'Confetti':
            d.polygon([(x,y-rad),(x+rad*2,y),(x,y+rad),(x-rad*2,y)],fill=(255,int(x)%200+40,190,alpha))
        elif kind == 'Petals':
            d.ellipse((x-rad*2,y-rad,x+rad*2,y+rad),fill=(255,151,202,alpha))
        elif kind == 'Sparkles':
            d.polygon([(x,y-rad*3),(x+rad/2,y-rad/2),(x+rad*2,y),(x+rad/2,y+rad/2),
                       (x,y+rad*3),(x-rad/2,y+rad/2),(x-rad*2,y),(x-rad/2,y-rad/2)],fill=(222,246,255,alpha))
        else:
            color=(255,255,255,alpha) if kind=='Snow' else (218,190,255,alpha) if kind=='Stars' else (255,165,85,alpha)
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=color)
    return im

def particle_image(l,t=0):
    f=l['particles']
    period = f.get('period', 2) if particle_mode(l) == 'loop' else 0
    return particles(f['kind'],f['count'],f['seed'],f['speed'],f['size'],
                     round(t,6) if particle_mode(l) != 'static' else round(t,1),
                     f.get('texture'),period)


def particle_frame(layer, index):
    count = len(particle_frames(layer))
    if particle_mode(layer) == 'gesture':
        time = index * layer['particles'].get('period', 2) / max(1, count-1)
    else:
        time = index / PARTICLE_FPS
    return particle_image(layer, time)


def particle_at(layer, elapsed, progress):
    if particle_mode(layer) == 'static':
        return particle_image(layer, elapsed)
    return particle_frame(layer, particle_index(layer, elapsed, progress))

def baked_project(p, *, checkpoint=no_cancel):
    p=copy.deepcopy(p)
    for l in p['layers']:
        checkpoint()
        l['image']=layer_image(l,particle_image(l) if l.get('particles') else None)
    return p
