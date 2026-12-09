"""Photo adjustments in source pixels; preserve alpha and layer dimensions."""
from PIL import Image, ImageEnhance, ImageChops, ImageDraw, ImageFilter, ImageOps
import hashlib, base64, io
DEFAULTS=dict(brightness=0,contrast=0,saturation=0,temperature=0,tint=0,sharpness=0,blur=0,radius=0)
def digest(data): return hashlib.sha256(data.encode('ascii')).hexdigest()
def source_for(layer):
    if layer.get('photo_source') and layer.get('photo_result')==digest(layer['image']):
        return layer['photo_source'],dict(DEFAULTS,**layer.get('photo_settings',{}))
    return layer['image'],dict(DEFAULTS)
def adjust(im,settings):
    im=im.convert('RGBA'); s=dict(DEFAULTS,**settings); alpha=im.getchannel('A'); rgb=im.convert('RGB')
    for key,cls in [('brightness',ImageEnhance.Brightness),('contrast',ImageEnhance.Contrast),('saturation',ImageEnhance.Color),('sharpness',ImageEnhance.Sharpness)]:
        if s[key]: rgb=cls(rgb).enhance(max(0,1+s[key]/100))
    if s['temperature'] or s['tint']:
        t=s['temperature']*.6; g=s['tint']*.5
        rgb=Image.merge('RGB',tuple(ch.point([max(0,min(255,round(i+d))) for i in range(256)]) for ch,d in zip(rgb.split(),(t+g/2,-g,-t+g/2))))
    im=rgb.convert('RGBA'); im.putalpha(alpha)
    if s['blur']: im=im.filter(ImageFilter.GaussianBlur(s['blur']))
    if s['radius']:
        w,h=im.size; r=min(w,h)*max(0,min(50,s['radius']))/100
        # Supersample only the mask, preserving original resolution.
        scale=2 if w*h<10_000_000 else 1
        m=Image.new('L',(w*scale,h*scale)); ImageDraw.Draw(m).rounded_rectangle((0,0,w*scale-1,h*scale-1),radius=r*scale,fill=255)
        if scale!=1:m=m.resize((w,h),Image.Resampling.LANCZOS)
        im.putalpha(ImageChops.multiply(im.getchannel('A'),m))
    return im
def apply(layer,source,settings):
    im=Image.open(io.BytesIO(base64.b64decode(source)))
    if all(settings.get(k,0)==0 for k in DEFAULTS):
        layer['image']=source
        for k in ('photo_source','photo_result','photo_settings'):layer.pop(k,None)
        return
    out=io.BytesIO();adjust(im,settings).save(out,format='PNG'); data=base64.b64encode(out.getvalue()).decode('ascii')
    layer.update(image=data,photo_source=source,photo_result=digest(data),photo_settings=dict(settings))
