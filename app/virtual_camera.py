"""Layered camera. Distances and blur are measured in logical screen points."""
import math
from PIL import ImageFilter,ImageOps
import devices as D


def active(project):
    camera=project.get('camera',{})
    return bool(camera.get('enabled',True) and any(camera.get(k) for k in
                ('x','y','zoom','roll','aperture','keys')))


def sample(camera,t):
    t=min(1.,max(0.,t))
    start=dict(x=0,y=0,zoom=0,roll=0,focus=camera.get('focus_start',0))
    end={k:camera.get(k,0) for k in start}
    points={0.:start,1.:end}
    for key,values in camera.get('keys',{}).items():
        if 0<float(key)<1:
            points[float(key)]=values
    times=sorted(points)
    for left,right in zip(times,times[1:]):
        if t<=right:
            u=(t-left)/(right-left)
            if camera.get('smooth'):
                u=u*u*(3-2*u)
            return {k:(1-u)*points[left].get(k,0)+u*points[right].get(k,0) for k in start}


def project_pose(p,layer,pose,t):
    c=p.get('camera',{})
    if not active(p) or layer.get('camera_fixed'):
        return pose
    view=sample(c,t)
    w,h=D.size(p)
    x,y,z,o,r=pose
    factor=max(.05,1+layer.get('depth',0)*c.get('parallax',1))
    zoom=max(.05,1+view['zoom']*factor)
    dx=(x-w/2)*zoom-view['x']*factor
    dy=(y-h/2)*zoom-view['y']*factor
    angle=math.radians(-view['roll'])
    cs,sn=math.cos(angle),math.sin(angle)
    return [w/2+cs*dx-sn*dy,h/2+sn*dx+cs*dy,z*zoom,o,r-view['roll']]


def defocus(project,layer,t,image,width,height):
    c=project.get('camera',{})
    if not c.get('enabled',True) or not c.get('aperture') or layer.get('camera_fixed'):
        return image,width,height
    distance=abs(layer.get('depth',0)-sample(c,t)['focus'])
    blur=min(36,c['aperture']*max(0,distance-c.get('band',0)))
    if blur<=0 or min(width,height)<=0:
        return image,width,height
    sx,sy=image.width/width,image.height/height
    # Limit work for tiny artwork sampled from large source images.
    rx,ry=min(80,blur*sx),min(80,blur*sy)
    px,py=math.ceil(3*rx),math.ceil(3*ry)
    padded=ImageOps.expand(image.convert('RGBa'),(px,py),fill=0)
    blurred=padded.filter(ImageFilter.GaussianBlur((rx,ry)))
    del padded
    result=blurred.convert('RGBA')
    return result,result.width/sx,result.height/sy
