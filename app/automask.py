"""Local foreground segmentation. Model provisioned at install/build time."""
from pathlib import Path
import hashlib, urllib.request, os, tempfile, base64
from PIL import Image, ImageChops, ImageFilter, ImageStat
from functools import lru_cache
from threading import Lock
import io
from project_paths import ASSETS
from job_control import no_cancel

MODEL = ASSETS / 'models' / 'u2netp.onnx'
URL='https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx'
MD5='8e83ca70e441ab06c318d82300c84806'
_session=None
_session_lock = Lock()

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

def decode_frame(data):
    with Image.open(io.BytesIO(base64.b64decode(data))) as source:
        return source.convert('RGBA')


def infer_mask(image):
    import numpy as np
    import onnxruntime as ort
    global _session
    with _session_lock:
        if _session is None:
            if not valid(MODEL):
                raise RuntimeError('Auto Mask model missing or corrupt. Reinstall Tendies Studio.')
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = min(4, os.cpu_count() or 1)
            _session = ort.InferenceSession(str(MODEL), sess_options=opts, providers=['CPUExecutionProvider'])
    rgb = np.asarray(image.convert('RGB').resize((320, 320), Image.Resampling.LANCZOS), dtype=np.float32)
    rgb /= max(float(rgb.max()), 1.0)
    rgb = (rgb - np.array([.485,.456,.406], dtype=np.float32)) / np.array([.229,.224,.225], dtype=np.float32)
    pred = _session.run(None, {_session.get_inputs()[0].name: rgb.transpose(2,0,1)[None]})[0][0,0]
    if not np.isfinite(pred).all() or float(pred.max() - pred.min()) < 1e-6:
        raise RuntimeError('Auto Mask could not identify a foreground.')
    return Image.fromarray(((pred - pred.min()) / (pred.max() - pred.min()) * 255).astype('uint8'))


def encode_frame(image):
    out = io.BytesIO()
    image.save(out, format='PNG')
    return base64.b64encode(out.getvalue()).decode('ascii')


def remove_background(data):
    image = decode_frame(data)
    return encode_frame(apply_mask(image, infer_mask(image)))


@lru_cache(maxsize=16)
def video_mask(data):
    frame = decode_frame(data)
    signature = frame.convert('RGB').resize((48, 48), Image.Resampling.BOX)
    return infer_mask(frame), signature


def mask_photo_frame(data, strength, feather):
    frame = decode_frame(data)
    if strength == 0:
        return frame, frame.copy()
    mask = video_mask(data)[0].resize(frame.size, Image.Resampling.LANCZOS)
    if feather:
        mask = mask.filter(ImageFilter.GaussianBlur(feather))
    if strength < 100:
        mask = Image.blend(Image.new('L', frame.size, 255), mask, strength / 100)
    return frame, apply_mask(frame, mask)


def mask_video_frame(frames, index, smoothing, feather):
    frame = decode_frame(frames[index])
    mask, signature = video_mask(frames[index])
    if smoothing:
        neighbors = []
        for other in (index - 1, index + 1):
            if 0 <= other < len(frames):
                neighbor, neighbor_signature = video_mask(frames[other])
                difference = ImageStat.Stat(ImageChops.difference(signature, neighbor_signature)).mean
                if sum(difference) / 3 < 35:
                    neighbors.append(neighbor)
        if neighbors:
            nearby = Image.blend(neighbors[0], neighbors[-1], .5)
            mask = Image.blend(mask, nearby, smoothing / 100)
    mask = mask.resize(frame.size, Image.Resampling.LANCZOS)
    if feather:
        mask = mask.filter(ImageFilter.GaussianBlur(feather))
    return frame, apply_mask(frame, mask)


def remove_video_background(frames, progress, smoothing=0, feather=0, *, checkpoint=no_cancel):
    output = []
    for index in range(len(frames)):
        checkpoint()
        try:
            _, result = mask_video_frame(frames, index, smoothing, feather)
            output.append(encode_frame(result))
        except (ValueError, OSError, RuntimeError) as exc:
            raise RuntimeError(f'Frame {index+1}/{len(frames)}: {exc}') from exc
        progress(index + 1, len(frames))
    return output


if __name__=='__main__':
    import sys
    path=provision(Path(sys.argv[1]) if len(sys.argv)>1 else MODEL)
    import onnxruntime as ort
    ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
    print('Auto Mask ready.')
