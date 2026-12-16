"""Editor-only texture pipeline. Cached PIL images are treated as immutable."""
import math
import base64
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from PIL import Image
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtCore import Qt

import effects as F
import engine as E
import motion_ui as MU
import professional as P


class Surfaces:
    def __init__(self, budget):
        self.items = OrderedDict()
        self.cost = 0
        self.budget = budget

    def clear(self):
        self.items.clear()
        self.cost = 0

    def __len__(self):
        return len(self.items)

    def get(self, key):
        item = self.items.get(key)
        if item is not None:
            self.items.move_to_end(key)
            return item[0]

    def put(self, key, im):
        cost = im.width()*im.height()*4 if isinstance(im,QPixmap) else im.width*im.height*4
        if cost > self.budget:
            return
        if key in self.items:
            self.cost -= self.items.pop(key)[1]
        while self.cost + cost > self.budget or len(self.items) >= 512:
            self.cost -= self.items.popitem(last=False)[1][1]
        self.items[key] = (im, cost)
        self.cost += cost


def resize(im, edge):
    size = max(im.size)
    if size <= edge:
        return im
    dims = tuple(max(1, round(n*edge/size)) for n in im.size)
    return im.resize(dims, Image.Resampling.BILINEAR)


def particle_args(layer, t, elapsed):
    f = layer['particles']
    mode = F.particle_mode(layer)
    period = f.get('period', 2)
    if mode == 'static':
        stamp = round(elapsed, 1)
    else:
        index = F.particle_index(layer, elapsed, t)
        stamp = (index * period / max(1, len(F.particle_frames(layer))-1)
                 if mode == 'gesture' else index/F.PARTICLE_FPS)
    return (f['kind'], f['count'], f['seed'], f['speed'], f['size'],
            round(stamp, 6), f.get('texture'), period if mode == 'loop' else 0)


def video_image(data, edge, filters=None):
    # QImage can decode off the GUI thread. QPixmap is created on the GUI thread only.
    if filters:
        color,blur,glow=filters
        source=E.decode(data)
        im=resize(source,edge)
        scale=max(im.size)/max(source.size)
        im=F.color_mask(im,*color[:4],color[4]*scale,color[5])
        return MU.qimage(F.blur_glow(im,blur*scale,glow*scale))
    image = QImage.fromData(base64.b64decode(data))
    if max(image.width(),image.height()) > edge:
        image = image.scaled(edge,edge,Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image


class CanvasTextures:
    def __init__(self):
        self.sources = Surfaces(32 * 1024**2)
        self.pending = {}
        self.pool = None
        self.interactive = False
        self.fx_limit = 384

    def reset(self):
        for task in self.pending.values():
            task.cancel()
        self.pending.clear()
        self.sources = Surfaces(self.sources.budget)

    def close(self):
        self.reset()
        if self.pool:
            self.pool.shutdown(wait=False, cancel_futures=True)
            self.pool = None

    def prefetch(self, frames, index, stride, edge, cache, filters=None):
        if self.pool is None:
            self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='canvas')
        for k, task in list(self.pending.items()):
            if task.done():
                self.pending.pop(k)
                if not task.cancelled() and not task.exception():
                    cache.put(k,QPixmap.fromImage(task.result()))
        for step in range(1,5):
            i=index+step*stride
            if 0 <= i < len(frames) and len(self.pending) < 4:
                data = frames[i]
                k = ('video',hash(data),edge,filters)
                if k not in self.pending and cache.get(k) is None:
                    self.pending[k] = self.pool.submit(video_image,data,edge,filters)

    def image(self, layer, t, duration, size, *, cache=None, data=None, elapsed=None, ahead=None):
        frames = layer.get('frames')
        if data is None:
            data = frames[E.video_frame_index(len(frames),t)] if frames else layer['image']
        args = None
        if layer.get('particles'):
            args = particle_args(layer,t,elapsed if elapsed is not None else t*duration)
        fx = P.effects_at(layer,t)
        mask = tuple(tuple(pt) for pt in layer.get('mask',()))
        color = (fx.get('brightness',1),fx.get('contrast',1),fx.get('saturation',1),
                 mask,fx.get('feather',0),fx.get('invert',False))
        blur, glow = fx.get('blur',0), fx.get('glow',0)
        animated = bool(frames or layer.get('effect_keys') or args or layer.get('_editing_fx') or layer.get('motion'))
        edge = max(128, 128*math.ceil(size/128))
        if self.interactive and animated:
            edge = min(edge, self.fx_limit if glow or blur or mask or layer.get('motion') else 768)
        filtered = mask or color[:3] != (1,1,1) or glow or blur
        if not args and (frames or not filtered) and cache is not None:
            filters = (color,blur,glow) if filtered else None
            frame_key = ('video',hash(data),edge,filters)
            pix = cache.get(frame_key)
            if pix is None:
                task = self.pending.pop(frame_key,None)
                pix = QPixmap.fromImage(task.result() if task else video_image(data,edge,filters))
                cache.put(frame_key,pix)
            if ahead and not layer.get("effect_keys") and edge<=1536:
                self.prefetch(frames,*ahead,edge,cache,filters)
            return pix
        source = ('particle', hash(args)) if args else ('source',hash(data))
        key = (source,edge,color,blur,glow)
        if cache is not None:
            pix = cache.get(key)
            if pix is not None:
                return pix
        source_key = (source,edge)
        im = self.sources.get(source_key)
        if im is None:
            if args:
                im = F.particle_surface(*args)
            else:
                im = E.decode(data)
            original = max(im.size)
            im = resize(im,edge)
            if original>edge:
                im._canvas_scale=max(im.size)/original
            if not frames:
                self.sources.put(source_key,im)
        scale = getattr(im,'_canvas_scale',1)
        if mask or color[:3] != (1,1,1):
            base_key = (source_key,color)
            base = self.sources.get(base_key)
            if base is None:
                base = F.color_mask(im,*color[:4],color[4]*scale,color[5])
                if not frames and not args:
                    self.sources.put(base_key,base)
            im = base
        result = F.blur_glow(im,blur*scale,glow*scale)
        if cache is None:
            return result
        pix = QPixmap.fromImage(MU.qimage(result))
        cache.put(key,pix)
        return pix
