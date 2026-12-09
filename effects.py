"""Non-destructive raster effects and deterministic particle simulation."""
import math, random, functools, copy, base64, io
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
import engine as E

@functools.lru_cache(maxsize=24)
def render(data, blur=0, brightness=1, contrast=1, saturation=1, glow=0, mask=(), feather=0, invert=False):
    im=E.decode(data).copy(); alpha=im.getchannel('A'); rgb=im.convert('RGB')
    for cls,v in [(ImageEnhance.Brightness,brightness),(ImageEnhance.Contrast,contrast),(ImageEnhance.Color,saturation)]:
        if v!=1:rgb=cls(rgb).enhance(v)
    im=rgb.convert('RGBA');im.putalpha(alpha)
    if mask:
        m=Image.new('L',im.size);ImageDraw.Draw(m).polygon([(x*im.width,y*im.height) for x,y in mask],fill=255)
        if feather:m=m.filter(ImageFilter.GaussianBlur(feather))
        if invert:m=ImageChops.invert(m)
        im.putalpha(ImageChops.multiply(alpha,m))
    if blur:im=im.filter(ImageFilter.GaussianBlur(blur))
    if glow:
        halo=Image.new('RGBA',im.size,(190,166,255,0));halo.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(glow)));im=Image.alpha_composite(halo,im)
    return base64.b64encode(E.png(im)).decode()

def layer_image(l,data=None):
    data=data or l['image'];f=l.get('effects',{});m=l.get('mask',[])
    if not f and not m:return data
    return render(data, f.get('blur',0),f.get('brightness',1),f.get('contrast',1),f.get('saturation',1),f.get('glow',0),tuple(tuple(p) for p in m),f.get('feather',0),f.get('invert',False))

@functools.lru_cache(maxsize=24)
def particles(kind,count,seed,speed,size,t):
    im=Image.new('RGBA',(585,1266));d=ImageDraw.Draw(im);r=random.Random(seed)
    for _ in range(count):
        x=r.random()*585;y=r.random()*1266;v=r.uniform(.5,1.5);rad=r.uniform(.5,1.5)*size;alpha=r.randint(70,235)
        y=(y+t*speed*v*(1 if kind in ('Snow','Rain') else -1))%1266;x=(x+math.sin(t*2+y*.01)*12)%585
        if kind=='Rain':d.line((x,y,x-5,y+rad*8),fill=(160,200,255,alpha),width=max(1,int(rad/2)))
        else:
            color=(255,255,255,alpha) if kind=='Snow' else (218,190,255,alpha) if kind=='Stars' else (255,165,85,alpha)
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=color)
    return base64.b64encode(E.png(im)).decode()

def particle_image(l,t=0):
    f=l['particles'];return particles(f['kind'],f['count'],f['seed'],f['speed'],f['size'],round(t,1))

def baked_project(p):
    p=copy.deepcopy(p)
    for l in p['layers']:
        l['image']=layer_image(l,particle_image(l) if l.get('particles') else None)
    return p
