import base64, subprocess, tempfile, os
from pathlib import Path

def clip_frames(frames,start,end,reverse=False):
    if not 0<=start<end<=len(frames): raise ValueError('Некорректный диапазон кадров')
    result=frames[start:end]
    return result[::-1] if reverse else result

def write_mp4(ffmpeg,frames,fps,path):
    if not frames or not 1<=fps<=60: raise ValueError('Нет кадров или неверный FPS')
    with tempfile.TemporaryDirectory() as d:
        for i,frame in enumerate(frames): (Path(d)/f'{i:05d}.png').write_bytes(base64.b64decode(frame))
        subprocess.run([ffmpeg,'-y','-v','error','-framerate',str(fps),'-i',str(Path(d)/'%05d.png'),'-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
