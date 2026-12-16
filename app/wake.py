"""Sleep-to-lock transforms, shared by preview and Advanced CAML."""
import copy
import math
import xml.etree.ElementTree as ET
import devices as D
from image_motion import caml_pose,spin_rpm

KINDS=('bottom','top','left','right','fade','zoom','bounce','custom')


def active(project):
    return any(l.get('wake',{}).get('kind') in KINDS and not l.get('hidden') and not l.get('is_null')
               for l in project['layers'])


def start(layer,screen):
    import engine as E
    lock=E.pose5(layer,layer['poses']['Lock'])
    x,y,z,o,r=lock
    cfg=layer['wake']
    if cfg['kind']=='custom':
        return [x+cfg.get('dx',0),y+cfg.get('dy',0),z*cfg.get('scale',1),
                cfg.get('opacity',o),r+cfg.get('angle',0)]
    w,h=screen
    c,s=abs(math.cos(math.radians(r))),abs(math.sin(math.radians(r)))
    rx=(c*layer['w']+s*layer['h'])*z/2
    ry=(s*layer['w']+c*layer['h'])*z/2
    if spin_rpm(layer):
        u,v=layer.get('anchor',(.5,.5))
        radius=math.hypot(max(u,1-u)*layer['w'],max(v,1-v)*layer['h'])*z
        px,py=caml_pose(layer,lock)[:2]
        rx,ry=radius+abs(px-x),radius+abs(py-y)
    kind=layer['wake']['kind']
    if kind in ('bottom','bounce'):y=-ry
    elif kind=='top':y=h+ry
    elif kind=='left':x=-rx
    elif kind=='right':x=w+rx
    elif kind=='fade':o=0
    elif kind=='zoom':z*=.55;o=0
    return [x,y,z,o,r]


def prepare(project):
    # Work on an export copy, after synchronization and group transforms.
    for layer in project['layers']:
        if layer.get('wake',{}).get('kind') in KINDS:
            layer['poses']['Sleep']=start(layer,D.size(project))
    return project


def timing(layer):
    cfg=layer.get('wake',{})
    return max(0.,min(60.,cfg.get('delay',0))),max(.1,min(5.,cfg.get('duration',.8)))


def progress(layer,seconds):
    delay,duration=timing(layer)
    if seconds<=delay:return 0.
    if seconds>=delay+duration:return 1.
    cfg=layer.get('wake',{})
    u=(seconds-delay)/duration
    curve=cfg.get('curve','spring')
    if curve=='linear':return u
    if curve=='smooth':return u*u*(3-2*u)
    if curve=='in':return u**3
    if curve=='out':return 1-(1-u)**3
    # Unit step response of the exported spring (mass 2, stiffness 300).
    t=u*.8
    a=damping(cfg)/4
    if a*a>150:
        b=math.sqrt(a*a-150)
        return 1-((a+b)*math.exp((b-a)*t)-(a-b)*math.exp((-a-b)*t))/(2*b)
    if a*a==150:return 1-(1+a*t)*math.exp(-a*t)
    b=math.sqrt(150-a*a)
    return 1-math.exp(-a*t)*(math.cos(b*t)+a/b*math.sin(b*t))


def damping(cfg):
    return cfg.get('damping',20 if cfg.get('kind')=='bounce' else 50)


def manual(layer,screen):
    import engine as E
    cfg=layer['wake']
    if cfg['kind']=='custom':return dict(cfg)
    a=start(layer,screen)
    b=E.pose5(layer,layer['poses']['Lock'])
    return dict(cfg,kind='custom',dx=a[0]-b[0],dy=a[1]-b[1],
                scale=a[2]/b[2] if b[2] else 1,opacity=a[3],angle=a[4]-b[4],
                damping=damping(cfg))


def pose(layer,seconds,state='Lock'):
    import engine as E
    a=E.pose5(layer,layer['poses']['Sleep'])
    b=E.pose5(layer,layer['poses'][state])
    t=progress(layer,seconds)
    result=[x+(y-x)*t for x,y in zip(a,b)]
    cfg=layer.get('wake',{})
    if cfg.get('kind')=='custom':
        bend=4*t*(1-t) if 0<t<1 else 0
        result[0]+=bend*cfg.get('bend_x',0)
        result[1]+=bend*cfg.get('bend_y',0)
        result[2]=max(0,result[2])
        result[3]=min(1,max(0,result[3]))
    return result


def transitions(root,layers):
    """Preserve unrelated CAML tracks. Sample custom paths and delayed transitions."""
    import engine as E
    tag=E.tag
    configs={l['id']:l for l in layers if l.get('wake',{}).get('kind') in KINDS}
    if not configs:return
    container=root.find(tag('stateTransitions'))
    wildcard=next((tr for tr in container if tr.get('fromState')=='Sleep' and tr.get('toState')=='*'),None)
    if wildcard is None:return
    for target in ('Lock','Locked'):
        tr=next((v for v in container if v.get('fromState')=='Sleep' and v.get('toState')==target),None)
        if tr is None:
            tr=copy.deepcopy(wildcard)
            tr.set('toState',target)
            container.insert(0,tr)
    for tr in container:
        target=tr.get('toState')
        if tr.get('fromState')!='Sleep' or target not in ('Lock','Locked','*'):continue
        for element in tr.find(tag('elements')):
            layer=configs.get(element.get('targetId'))
            if not layer:continue
            key=element.get('key')
            prop={'position.x':(0,1),'position.y':(1,1),'bounds.size.width':(2,layer['w']),
                  'bounds.size.height':(2,layer['h']),'opacity':(3,1),'transform.rotation.z':(4,math.pi/180)}.get(key)
            if prop is None:continue
            delay,duration=timing(layer)
            animation=element.find(tag('animation'))
            if animation is None:continue
            animation.clear()
            animation.attrib.update(keyPath=key,fillMode='backwards')
            if target=='*' or (not delay and layer['wake']['kind']!='custom'):
                speed=.8/duration
                friction=damping(layer['wake'])
                animation.attrib.update(type='CASpringAnimation',mass='2',velocity='0',duration=str(duration),
                                        stiffness=str(300*speed**2),damping=str(friction*speed))
                if delay:animation.set('beginTime',str(delay))
                continue
            # Hold the Sleep value for the delay, without duplicating PNGs.
            total=delay+duration
            animation.attrib.update(type='CAKeyframeAnimation',duration=str(total),calculationMode='linear')
            values=ET.SubElement(animation,tag('values'))
            times=ET.SubElement(animation,tag('keyTimes'))
            idx,mul=prop
            count=math.ceil(duration*60)
            for seconds in ([0] if delay else [])+[delay+duration*i/count for i in range(count)]+[total]:
                v=caml_pose(layer,pose(layer,seconds,target))[idx]*mul
                ET.SubElement(values,tag('real'),value=str(v))
                ET.SubElement(times,tag('real'),value=str(seconds/total))
