"""Local foreground segmentation. Model provisioned at install/build time."""
from pathlib import Path
import hashlib, urllib.request, os, tempfile, base64
from PIL import Image, ImageChops
import io
from project_paths import ASSETS

MODEL = ASSETS / 'models' / 'u2netp.onnx'
URL='https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx'
MD5='8e83ca70e441ab06c318d82300c84806'
_session=None

def valid(path):
    return path.is_file() and hashlib.md5(path.read_bytes()).hexdigest()==MD5

def provision(path=MODEL):
    if valid(path): return path
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent);os.close(fd)
    try:
        print('Downloading Auto Mask model...',flush=True)
        with urllib.request.urlopen(URL,timeout=60) as src, open(tmp,'wb') as dst:
            import shutil
            shutil.copyfileobj(src,dst)
        if not valid(Path(tmp)): raise RuntimeError('Auto Mask model checksum mismatch')
        os.replace(tmp,path)
    finally: Path(tmp).unlink(missing_ok=True)
    return path

def apply_mask(image, mask):
    image=image.convert('RGBA');mask=mask.convert('L').resize(image.size,Image.Resampling.LANCZOS)
    image.putalpha(ImageChops.multiply(image.getchannel('A'),mask))
    return image

def remove_background(data):
    import numpy as np
    import onnxruntime as ort
    global _session
    if _session is None:
        if not valid(MODEL): raise RuntimeError('Auto Mask model missing or corrupt. Reinstall Tendies Studio.')
        opts=ort.SessionOptions();opts.intra_op_num_threads=min(4,os.cpu_count() or 1)
        _session=ort.InferenceSession(str(MODEL),sess_options=opts,providers=['CPUExecutionProvider'])
    with Image.open(io.BytesIO(base64.b64decode(data))) as source: image=source.convert('RGBA')
    rgb=np.asarray(image.convert('RGB').resize((320,320),Image.Resampling.LANCZOS),dtype=np.float32)
    rgb/=max(float(rgb.max()),1.0)
    rgb=(rgb-np.array([.485,.456,.406],dtype=np.float32))/np.array([.229,.224,.225],dtype=np.float32)
    pred=_session.run(None,{_session.get_inputs()[0].name:rgb.transpose(2,0,1)[None]})[0][0,0]
    if not np.isfinite(pred).all() or float(pred.max()-pred.min())<1e-6: raise RuntimeError('Auto Mask could not identify a foreground.')
    mask=Image.fromarray(((pred-pred.min())/(pred.max()-pred.min())*255).astype('uint8'))
    out=io.BytesIO();apply_mask(image,mask).save(out,format='PNG');return base64.b64encode(out.getvalue()).decode()

if __name__=='__main__':
    import sys
    path=provision(Path(sys.argv[1]) if len(sys.argv)>1 else MODEL)
    import onnxruntime as ort
    ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
    print('Auto Mask ready.')
