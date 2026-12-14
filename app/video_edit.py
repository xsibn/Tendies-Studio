import base64, tempfile
from job_control import no_cancel, run_ffmpeg
from pathlib import Path

def clip_frames(frames,start,end,reverse=False):
    if not 0<=start<end<=len(frames): raise ValueError('Некорректный диапазон кадров')
    result=frames[start:end]
    return result[::-1] if reverse else result

def write_mp4(ffmpeg,frames,fps,path, *, checkpoint=no_cancel):
    if not frames or not 1<=fps<=60: raise ValueError('Нет кадров или неверный FPS')
    with tempfile.TemporaryDirectory() as d:
        for i,frame in enumerate(frames):
            checkpoint()
            (Path(d)/f'{i:05d}.png').write_bytes(base64.b64decode(frame))
        run_ffmpeg([ffmpeg,'-y','-v','error','-framerate',str(fps),'-i',str(Path(d)/'%05d.png'),'-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-pix_fmt','yuv420p',str(path)],timeout=180,checkpoint=checkpoint)

class ClipTimeline:
    """Non-destructive edit session; segments are half-open source frame ranges."""
    def __init__(self,n):
        if n<1: raise ValueError('Empty clip')
        self.n=n; self.segments=[(0,n)]; self.history=[]; self.future=[]
    def _commit(self,segments):
        if not segments or any(not 0<=a<b<=self.n for a,b in segments): raise ValueError('Invalid clip range')
        if segments!=self.segments:
            self.history.append(self.segments[:]); self.future.clear(); self.segments=segments
    def trim(self,i,a,b):
        s=self.segments[:]; s[i]=(a,b); self._commit(s)
    def split(self,i,offset):
        a,b=self.segments[i]; p=a+offset
        if a<p<b:self._commit(self.segments[:i]+[(a,p),(p,b)]+self.segments[i+1:])
    def delete(self,i):
        if len(self.segments)>1:self._commit(self.segments[:i]+self.segments[i+1:])
    def move(self,i,delta):
        j=i+delta
        if 0<=j<len(self.segments):
            s=self.segments[:];s[i],s[j]=s[j],s[i];self._commit(s)
    def undo(self):
        if self.history:self.future.append(self.segments[:]);self.segments=self.history.pop()
    def redo(self):
        if self.future:self.history.append(self.segments[:]);self.segments=self.future.pop()
    def indices(self):return [i for a,b in self.segments for i in range(a,b)]
    def locate(self,frame):
        for i,(a,b) in enumerate(self.segments):
            if frame<b-a:return i,frame
            frame-=b-a
        return len(self.segments)-1,self.segments[-1][1]-self.segments[-1][0]-1
