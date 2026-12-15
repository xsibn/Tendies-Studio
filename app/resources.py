"""Project-local media library. Original image bytes and video proxy frames are embedded."""
import base64, hashlib, tempfile, math, io
from PIL import Image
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

def crop_filter(crop):
    if crop is None:
        return ''
    x,y,width,height=crop
    if not all(type(v) is int for v in crop) or min(x,y)<0 or min(width,height)<1:
        raise ValueError('Invalid crop rectangle')
    return f'format=rgba,crop={width}:{height}:{x}:{y}:exact=1,'


def scale_filter(box):
    w,h=box
    return f"scale='min(iw,{w})':'min(ih,{h})':force_original_aspect_ratio=decrease:flags=lanczos,format=rgba"


def compact_png(raw):
    """Keep the original unless another lossless PNG representation is smaller."""
    with Image.open(io.BytesIO(raw)) as source:
        rgba=source.convert('RGBA')
    opaque=rgba.getextrema()[3]==(255,255)
    image=rgba.convert('RGB') if opaque else rgba
    candidates=[raw]
    def encode(im):
        buf=io.BytesIO()
        im.save(buf,format='PNG',optimize=True)
        candidates.append(buf.getvalue())
    encode(image)
    if opaque and image.getcolors(256) is not None:
        palette=image.convert('P',palette=Image.Palette.ADAPTIVE,dither=Image.Dither.NONE)
        if palette.convert('RGB').tobytes()==image.tobytes():
            encode(palette)
    return min(candidates,key=len)


def extract_video(path,ffmpeg,fps=30,box=(720,1560),duration=3, *, start=0, lossless=True, crop=None, track=None, checkpoint=no_cancel):
    if not math.isfinite(start) or start<0 or not 1<=fps<=60 or not .1<=duration<=10 or any(not 1<=v<=3000 for v in box):raise ValueError('Invalid video quality settings')
    if not ffmpeg:raise ValueError('FFmpeg not found')
    with tempfile.TemporaryDirectory() as d:
        vf=f"fps={fps},"
        if track:
            from video_tracking import filter_script
            vf+=filter_script(track,crop,fps)
        vf+=crop_filter(crop)+scale_filter(box)
        filters=['-vf',vf]
        if track:
            script=Path(d)/'tracking.txt'
            script.write_text(vf,encoding='ascii')
            # sendcmd can drop frame-rate metadata. Keep every frame from the fps filter.
            filters=['-filter_script:v',str(script),'-fps_mode','passthrough']
        seek=['-ss',str(start)] if start else []
        count=max(1,min(E.VIDEO_MAX_LAYER_FRAMES,round(duration*fps)))
        run_ffmpeg([ffmpeg,'-nostdin','-v','error',*seek,'-i',str(path),'-t',str(duration),
                    '-an',*filters,'-frames:v',str(count),'-threads','1','-compression_level','6',
                    '-pred','mixed',str(Path(d)/'frame%05d.png')],timeout=600,checkpoint=checkpoint)
        frames=[];encoded=rgba=0
        shared={}
        for f in sorted(Path(d).glob('*.png')):
            checkpoint()
            raw=f.read_bytes()
            key=hashlib.sha256(raw).digest()
            frame=shared.get(key)
            if frame is None:
                if lossless:
                    raw=compact_png(raw)
                frame=base64.b64encode(raw).decode()
                shared[key]=frame
            a,b=E.texture_cost(frame)
            encoded+=a
            rgba+=b
            if encoded>E.VIDEO_MAX_PNG_BYTES or rgba>E.VIDEO_MAX_RGBA_BYTES:raise ValueError('Video too large. Lower resolution/FPS or shorten clip.')
            frames.append(frame)
    if not frames:raise ValueError('No video frames')
    return frames

def load(path,ffmpeg=None,fps=30,box=(720,1560),duration=3, *, start=0, lossless=True, crop=None, track=None, checkpoint=no_cancel):
    checkpoint()
    p=Path(path)
    if p.suffix.lower() in IMAGES:
        raw=p.read_bytes();ident=hashlib.sha256(raw).hexdigest();E.make_layer(raw,p.stem)
        return dict(id=ident,name=p.name,kind='image',image=base64.b64encode(raw).decode())
    frames=extract_video(p,ffmpeg,fps,box,duration,start=start,lossless=lossless,crop=crop,track=track,checkpoint=checkpoint)
    # Hash only the selected media, avoiding a full scan of a long source file.
    digest=hashlib.sha256(repr((fps,tuple(box),duration,start)).encode())
    if crop is not None:
        digest.update(repr(crop).encode())
        if track: digest.update(repr(track).encode())
    for frame in frames:
        checkpoint()
        digest.update(frame.encode('ascii'))
    ident=digest.hexdigest()
    return dict(id=ident,name=p.name,kind='video',image=frames[0],frames=frames,video_fps=fps)

def instantiate(asset,screen):
    l=E.make_layer(base64.b64decode(asset['image']),Path(asset['name']).stem,screen)
    l['asset_id']=asset['id']
    if asset['kind']=='video':l.update(frames=list(asset['frames']),video_fps=asset['video_fps'])
    E.normalize_rotation(l)
    return l
