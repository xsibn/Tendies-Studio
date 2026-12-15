"""Bidirectional patch tracking on reduced grayscale frames. Render from source."""
import tempfile
from pathlib import Path
import numpy as np
from job_control import run_ffmpeg, no_cancel


def follow(frames, source, crop, point, index, checkpoint=no_cancel, progress=lambda n:None):
    height,width=frames.shape[1:]
    sx,sy=source[0]/width,source[1]/height
    x,y,w,h=crop
    r=max(3,min(14,round(w/sx*.20),round(h/sy*.18)))
    origin=np.rint([point[0]/sx,point[1]/sy]).astype(int)
    origin=np.clip(origin,r,[width-r-1,height-r-1])
    index=min(len(frames)-1,max(0,index))
    centers=np.tile(origin,(len(frames),1))
    def patch(frame,pos):
        u,v=pos
        return frame[v-r:v+r+1:2,u-r:u+r+1:2].astype('float32')
    original=patch(frames[index],origin)
    if original.std()<4:
        raise ValueError('Выберите контрастную деталь / Select a distinctive detail')
    done=1
    for direction in (1,-1):
        template=original.copy()
        pos=origin.copy()
        for i in range(index+direction,len(frames) if direction>0 else -1,direction):
            checkpoint()
            left,top=np.maximum(pos-13,r)
            right,bottom=np.minimum(pos+13,[width-r-1,height-r-1])
            region=frames[i,top-r:bottom+r+1,left-r:right+r+1]
            patches=np.lib.stride_tricks.sliding_window_view(region,(2*r+1,2*r+1))[:,:,::2,::2]
            distances=np.abs(patches-template).mean(axis=(2,3))
            yy,xx=np.indices(distances.shape)
            cost=distances+.075*((xx+left-pos[0])**2+(yy+top-pos[1])**2)
            v,u=np.unravel_index(cost.argmin(),cost.shape)
            if distances[v,u]<max(20,template.std()*.85):
                pos=np.array([left+u,top+v])
                template=.79*template+.18*patches[v,u]+.03*original
            centers[i]=pos
            done+=1
            progress(done)
    smooth=np.array([np.convolve(np.pad(col,2,mode='edge'),[1,2,3,2,1],'valid')/9
                     for col in centers.T]).T
    positions=np.rint([x,y]+(smooth-smooth[index])*[sx,sy])
    positions=np.clip(positions,0,[source[0]-w,source[1]-h])
    return [(int(a),int(b)) for a,b in positions]


def analyze(ffmpeg,path,options,source,point,index,checkpoint,progress):
    fps=options['fps']
    count=max(1,round(fps*options['duration']))
    ratio=320/max(source)
    width,height=[max(32,round(d*ratio)) for d in source]
    with tempfile.TemporaryDirectory() as folder:
        raw=Path(folder)/'proxy.gray'
        run_ffmpeg([ffmpeg,'-nostdin','-v','error','-ss',str(options['start']),'-i',path,
                    '-t',str(options['duration']),'-vf',f'fps={fps},scale={width}:{height},format=gray',
                    '-an','-frames:v',str(count),'-threads','1','-f','rawvideo',str(raw)],
                   checkpoint=checkpoint,timeout=300)
        frames=np.fromfile(raw,dtype=np.uint8).reshape(-1,height,width)
        if not len(frames):
            raise ValueError('No video frames')
        return follow(frames,source,options['crop'],point,index,checkpoint,progress)


def filter_script(track,crop,fps):
    # Commands land between presentation timestamps, avoiding rounding at fractional FPS.
    if not crop or not track or len(track)>600:
        raise ValueError('Invalid tracking data')
    commands=[]
    for i,(x,y) in enumerate(track):
        if type(x)!=int or type(y)!=int or min(x,y)<0:
            raise ValueError('Invalid tracking coordinate')
        if i and track[i]!=track[i-1]:
            commands.append(f'{(i-.5)/fps:.8f} crop x {x},crop y {y}')
    if not commands:
        return ''
    return "setpts=PTS-STARTPTS,sendcmd=c='"+";".join(commands)+"',"


def run_dialog(parent,point):
    from queue import Queue
    from threading import Thread
    from PyQt6.QtCore import QTimer,Qt
    from PyQt6.QtWidgets import QProgressDialog,QMessageBox
    from job_control import JobControl,JobCancelled
    from motion_ui import tx
    opts=parent.options()
    count=max(1,round(opts['fps']*opts['duration']))
    source=parent.picture.source
    path,ffmpeg=parent.path,parent.ffmpeg
    index=parent.frame_index()
    control=JobControl()
    queue=Queue()
    dialog=QProgressDialog(tx('Отслеживание…','Tracking…'),tx('Отмена','Cancel'),0,count,parent)
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    progress=[0]
    def work():
        try:
            queue.put(analyze(ffmpeg,path,opts,source,point,index,control.check,
                              lambda n:progress.__setitem__(0,n)))
        except Exception as exc:
            queue.put(exc)
    timer=QTimer(dialog)
    def poll():
        if not queue.empty():
            dialog.accept()
        else:
            dialog.setValue(progress[0])
    timer.timeout.connect(poll)
    timer.start(60)
    Thread(target=work,daemon=True).start()
    accepted=dialog.exec()
    timer.stop()
    control.cancel()
    dialog.deleteLater()
    if not accepted or queue.empty():
        return None
    result=queue.get()
    if isinstance(result,Exception):
        if not isinstance(result,JobCancelled):
            QMessageBox.warning(parent,tx('Слежение','Tracking'),str(result))
        return None
    return result
