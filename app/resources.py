"""Project-local media library. Original image bytes and video proxy frames are embedded."""
import base64, hashlib, tempfile
from job_control import no_cancel, run_ffmpeg
from pathlib import Path
import engine as E
IMAGES={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}
VIDEOS={'.mp4','.mov','.mkv','.webm','.gif','.avi','.m4v'}
def collect(paths):
    out=[]; seen=set()
    for path in paths:
        p=Path(path)
        candidates=sorted(p.iterdir()) if p.is_dir() else [p]
        for f in candidates:
            if f.is_file() and f.suffix.lower() in IMAGES|VIDEOS and f.resolve() not in seen:
                seen.add(f.resolve());out.append(f)
    return out

def extract_video(path,ffmpeg,fps=30,box=(720,1560),duration=3, *, checkpoint=no_cancel):
    if fps not in (12,24,30,60) or not .1<=duration<=10 or any(not 1<=v<=3000 for v in box):raise ValueError('Invalid video quality settings')
    if not ffmpeg:raise ValueError('FFmpeg not found')
    w,h=box
    with tempfile.TemporaryDirectory() as d:
        # Never enlarge the input, preserve aspect ratio and alpha-capable PNG output.
        vf=f"fps={fps},scale='min(iw,{w})':'min(ih,{h})':force_original_aspect_ratio=decrease:flags=lanczos,format=rgba"
        run_ffmpeg([ffmpeg,'-nostdin','-v','error','-i',str(path),'-t',str(duration),'-an','-vf',vf,'-frames:v',str(min(E.VIDEO_MAX_LAYER_FRAMES,round(duration*fps))),'-threads','1',str(Path(d)/'frame%05d.png')],timeout=600,checkpoint=checkpoint)
        frames=[];encoded=rgba=0
        for f in sorted(Path(d).glob('*.png')):
            checkpoint()
            frame=base64.b64encode(f.read_bytes()).decode();a,b=E.texture_cost(frame);encoded+=a;rgba+=b
            if encoded>E.VIDEO_MAX_PNG_BYTES or rgba>E.VIDEO_MAX_RGBA_BYTES:raise ValueError('Video too large. Lower resolution/FPS or shorten clip.')
            frames.append(frame)
    if not frames:raise ValueError('No video frames')
    return frames

def load(path,ffmpeg=None,fps=30,box=(720,1560),duration=3, *, checkpoint=no_cancel):
    checkpoint()
    p=Path(path)
    if p.suffix.lower() in IMAGES:
        raw=p.read_bytes();ident=hashlib.sha256(raw).hexdigest();E.make_layer(raw,p.stem)
        return dict(id=ident,name=p.name,kind='image',image=base64.b64encode(raw).decode())
    digest=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            checkpoint()
            digest.update(chunk)
    digest.update(repr((fps,box,duration)).encode());ident=digest.hexdigest()
    frames=extract_video(p,ffmpeg,fps,box,duration,checkpoint=checkpoint)
    return dict(id=ident,name=p.name,kind='video',image=frames[0],frames=frames,video_fps=fps)

def instantiate(asset,screen):
    l=E.make_layer(base64.b64decode(asset['image']),Path(asset['name']).stem,screen)
    l['asset_id']=asset['id']
    if asset['kind']=='video':l.update(frames=list(asset['frames']),video_fps=asset['video_fps'])
    E.normalize_rotation(l)
    return l
