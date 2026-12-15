"""Local pin deformation. Coordinates are normalized to the artwork, offsets
and influence radii are percentages of its shorter side."""
import math
import numpy as np
from PIL import Image


def supported(layer):
    return bool(layer and layer.get('image') and not any(
        layer.get(k) for k in ('frames','particles','is_null')))


def new_pin(kind,x,y):
    return dict(kind=kind,x=x,y=y,radius=32,stiffness=35,
                amplitude=0,cycles=1,phase=0,direction=0,keys={})


def value(pin,t,automatic=True):
    if pin['kind']=='anchor':
        return (0.,0.,0.)
    points={0.:(0.,0.,0.),1.:(0.,0.,0.)}
    points.update({float(k)/100:v for k,v in pin['keys'].items()})
    t=max(0,min(1,t))
    times=sorted(points)
    for a,b in zip(times,times[1:]):
        if t<=b:
            u=(t-a)/(b-a)
            u=u*u*(3-2*u)
            x,y,r=[v+(w-v)*u for v,w in zip(points[a],points[b])]
            break
    if automatic and pin['amplitude']:
        wave=pin['amplitude']*math.sin(math.tau*(t*pin['cycles']+pin['phase']/360))
        if pin['kind']=='rotate':
            r+=wave
        else:
            angle=math.radians(pin['direction'])
            x+=wave*math.cos(angle)
            y+=wave*math.sin(angle)
    return x,y,r


def _step(pins,values,size,x,y,start,step):
    """Blend rigid transformations, with compact radial support and fixed pins."""
    width,height=size
    unit=min(size)/100
    dx=np.zeros_like(x,dtype=float)
    dy=np.zeros_like(y,dtype=float)
    total=np.ones_like(dx)
    for pin,(tx,ty,rotation) in zip(pins,values):
        tx*=unit
        ty*=unit
        sign=step
        u=x-pin['x']*width-tx*start
        v=y-pin['y']*height-ty*start
        radius=max(.01,pin['radius']*unit)
        d2=(u*u+v*v)/(radius*radius)
        # A stiff pin carries a wider rigid core. At a pin the weight dominates.
        weight=np.maximum(0,1-d2)**3*(.12+pin['stiffness']*.025)/(d2+.000001)
        angle=math.radians(sign*rotation)
        c,s=math.cos(angle)-1,math.sin(angle)
        dx+=weight*(sign*tx+c*u-s*v)
        dy+=weight*(sign*ty+s*u+c*v)
        total+=weight
    return x+dx/total,y+dy/total


def field(pins,t,size,x,y,inverse=False):
    # Integrate along each handle's path. A single large inverse displacement
    # would leave a duplicate of the object behind at its original location.
    values=[value(pin,t) for pin in pins]
    steps=max([1]+[min(32,math.ceil(max(math.hypot(dx,dy)*5/max(1,pin['radius']),
                                          abs(angle)/12)))
                   for pin,(dx,dy,angle) in zip(pins,values)])
    for i in range(steps):
        x,y=_step(pins,values,size,x,y,1-i/steps if inverse else i/steps,
                  (-1 if inverse else 1)/steps)
    return x,y


def deform(image,pins,t):
    if not pins or not any(abs(v)>1e-8 for pin in pins for v in value(pin,t)):
        return image
    w,h=image.size
    step=max(1,math.ceil(max(w,h)/64))
    xs=np.unique(np.clip(np.arange(0,w+step,step),0,w))
    ys=np.unique(np.clip(np.arange(0,h+step,step),0,h))
    # Add grid lines at pin centers so small control regions survive downscaling.
    for pin in pins:
        dx,dy,_=value(pin,t)
        unit=min(w,h)/100
        xs=np.union1d(xs,[max(0,min(w,round(pin['x']*w+dx*unit)))])
        ys=np.union1d(ys,[max(0,min(h,round(pin['y']*h+dy*unit)))])
    x,y=np.meshgrid(xs,ys)
    u,v=field(pins,t,image.size,x,y,inverse=True)
    changed=(abs(u-x)+abs(v-y))>1e-6
    cells=changed[:-1,:-1]|changed[1:,:-1]|changed[1:,1:]|changed[:-1,1:]
    # Only resample affected cells. Copy unchanged pixels verbatim for compact export.
    mesh=[]
    for j,i in zip(*np.nonzero(cells)):
        box=(int(xs[i]),int(ys[j]),int(xs[i+1]),int(ys[j+1]))
        quad=(u[j,i],v[j,i],u[j+1,i],v[j+1,i],u[j+1,i+1],v[j+1,i+1],u[j,i+1],v[j,i+1])
        mesh.append((box,quad))
    if not mesh:
        return image
    result=image.copy()
    # Pillow's RGBA transform uses premultiplied alpha for interpolation.
    warped=image.transform(image.size,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
    for box,_ in mesh:
        result.paste(warped.crop(box),box)
    return result
