"""Motion settings live beside the original poses. All sampling is deterministic."""
import math
import random
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps
import numpy as np
import engine as E
import virtual_camera as VC
import puppet
import texture_png
import devices as D
import layer_groups as LG
from image_motion import retain_anchor, spun_pose

TAU = math.tau


def active(p):
    return VC.active(p) or bool(p.get('camera_shake')) or any(l.get('motion') and not l.get('hidden') for l in p['layers'])


def timing(layer, t):
    m = layer.get('motion', {})
    delay = min(.95, max(0, m.get('delay', 0)))
    u = min(1., max(0., (t-delay)/(1-delay)))
    if m.get('pingpong'):
        u = 1-abs(2*u-1)
    return u, u*m.get('cycles', 1)+m.get('phase', 0)


def parent_of(p, l):
    ident = l.get('motion', {}).get('parent')
    if ident:
        return next((v for v in p['layers'] if v['id'] == ident and
                     v.get('folder_id') == l.get('folder_id')), None)


def can_link(p, l, candidate):
    seen = {l['id']}
    while candidate:
        if candidate['id'] in seen:
            return False
        seen.add(candidate['id'])
        candidate = parent_of(p, candidate)
    return True


def local_pose(p, l, a, b, t):
    u, phase = timing(l, t)
    v = E.pose5(l, E.pose_at(l, a, b, u))
    m = l.get('motion', {})
    if not m:
        return v
    w, h = D.size(p)
    angle = TAU*phase
    s, c = math.sin(angle), math.cos(angle)
    path = m.get('path')
    if path and len(path) >= 2:
        f = u*(len(path)-1)
        i = min(int(f), len(path)-2)
        for k, size in enumerate((w, h)):
            d = path[i][k]+(path[i+1][k]-path[i][k])*(f-i)
            v[k] = l['poses'][a][k]+size*d
    before = v.copy()
    v[2] *= 1+.08*s*m.get('breath', 0)
    v[4] += 26*s*m.get('pendulum', 0)
    orbit = m.get('orbit', 0)
    parent = parent_of(p,l) if orbit else None
    if parent:
        for i in (0,1):
            v[i] += parent['poses']['Lock'][i]-l['poses']['Lock'][i]
    v[0] += w*.25*orbit*c
    v[1] += h*.09*orbit*s
    carousel = m.get('carousel', 0)
    if carousel:
        v[0] += w*.35*s*carousel
        v[1] -= h*.055*c*carousel
        v[2] *= max(.1, .72+.28*c)
        v[3] *= .8+.2*c
    v[1] += h*(.045*s*m.get('float', 0)+.21*abs(math.sin(angle*2))*math.exp(-4*u)*m.get('bounce', 0))
    for k in (0, 1):
        v[k] += w*.035*m.get('wiggle', 0)*math.sin(angle*(3+k)+k)*math.cos(angle*2)
        v[k] += w*.023*m.get('shake', 0)*math.sin(angle*(13+k*4)+k)*math.cos(angle*3)
    if m.get('reveal'):
        v[1] += (h*.85-v[1])*(1-u)**2
        v[3] *= min(1, u*5)
    if m.get('fade'):
        v[3] *= u*u*(3-2*u)
    return retain_anchor(l, before, v)


CHANNELS = ('position','scale','rotation','opacity')


def new_null(project):
    width,height = D.size(project)
    number = 1
    names = {layer['name'] for layer in project['layers']}
    while f'Null {number}' in names:
        number += 1
    layer = E.make_layer(E.png(Image.new('RGBA',(1,1))), f'Null {number}', (width,height))
    layer.update(is_null=True, w=56, h=56, label_color='#f29b77',
                 poses={k:[width/2,height/2,1.,1.,0.] for k in E.STATES})
    return layer


def link_transform(parent, current, motion):
    # Older projects used Lock as a pivot and inherited absolute opacity.
    binding = motion.get('binding')
    if not binding:
        ref = E.pose5(parent,parent['poses']['Lock'])
        return ref[:2], [*current[:2],current[2]/max(.001,ref[2]),current[3],current[4]-ref[4]]
    ref = binding['reference']
    flags = binding['channels']
    xy = current[:2] if 'position' in flags else ref[:2]
    scale = current[2]/max(.001,ref[2]) if 'scale' in flags else 1
    angle = current[4]-ref[4] if 'rotation' in flags else 0
    # A fully transparent parent cannot be a divisor. Keep the bind frame visible.
    opacity = current[3]/ref[3] if 'opacity' in flags and ref[3] else 1
    return ref[:2], [*xy,scale,opacity,angle]


def bind(project, child, parent, time, channels=CHANNELS, elapsed=None):
    if parent is not None and (child.get('folder_id') != parent.get('folder_id')
            or not can_link(project,child,parent)):
        raise ValueError('Parent must be in the same composition and cannot form a cycle')
    before = pose(project,child,*time,False,elapsed)
    m = dict(child.get('motion',{}))
    for key in ('parent','binding','bind_offset'):
        m.pop(key,None)
    if parent is not None:
        reference = pose(project,parent,*time,False,elapsed)
        reference = spun_pose(parent,reference,elapsed if elapsed is not None else time[2]*project['duration'])
        m.update(parent=parent['id'],binding=dict(reference=reference,channels=list(channels)))
    # Keep authored keys intact. Rebase against the new hierarchy at the playhead.
    after = pose(project,dict(child,motion=m),*time,False,elapsed)
    delta = [v-u for v,u in zip(before,after)]
    if any(abs(x)>1e-8 for x in delta):
        m['bind_offset'] = delta
    if m:
        child['motion'] = m
    else:
        child.pop('motion',None)


def pose(p, l, a, b, t, grouped=True, elapsed=None):
    chain = [l]
    seen = {l['id']}
    while (parent := parent_of(p, chain[-1])) and parent['id'] not in seen:
        chain.append(parent)
        seen.add(parent['id'])
    parent = None
    for node in reversed(chain):
        m = node.get('motion',{})
        v = local_pose(p, node, a, b, t)
        if 'bind_offset' in m:
            v = [x+d for x,d in zip(v,m['bind_offset'])]
        if parent is not None:
            pivot,transform = link_transform(parent,current,m)
            v = LG.combine(pivot,transform,v)
        v[2] = max(.001,v[2])
        v[3] = min(1,max(0,v[3]))
        parent,current = node,v
        if node is not l and l.get('motion',{}).get('binding'):
            current = spun_pose(node,v,elapsed if elapsed is not None else t*p.get('duration',1))
    group = LG.parent(p, l) if grouped else None
    if group:
        v = LG.combine(group['pivot'], E.pose_at(group, a, b, t), v)
    if p.get('camera_shake') and grouped:
        w,_ = D.size(p)
        for k in (0,1):
            v[k] += w*.023*math.sin(TAU*t*(13+k*4)+k)*math.sin(t*math.pi)
    return v


def ordered(p, group, t, editor=False):
    rows = [(i,l) for i,l in enumerate(p['layers']) if l['group']==group and not l.get('hidden') and (editor or not l.get('is_null'))]
    slots = [i for i,(_,l) in enumerate(rows) if l.get('motion',{}).get('carousel')]
    cards = sorted((rows[i] for i in slots), key=lambda pair: math.cos(TAU*timing(pair[1],t)[1]))
    for i, card in zip(slots,cards):
        rows[i] = card
    return rows


def samples(l, t):
    m = l.get('motion', {})
    for key, n, gap, opacity in [('echo', 4, .085, .54), ('trail', 7, .016, .26)]:
        strength = m.get(key, 0)
        if strength:
            for i in range(n, 0, -1):
                if t > gap*i:
                    yield t-gap*i, min(1, opacity*strength*(1-i/(n+1)))
    yield t, 1


def perspective(im, degrees):
    # Inverse homography of a flat card rotated around its vertical axis.
    w,h = im.size
    c = math.cos(math.radians(degrees))
    if abs(c)<.005:
        return Image.new('RGBA', im.size)
    k = math.sin(math.radians(degrees))*.48/w
    d = c+k*w/2
    if abs(d)<1e-5:
        d = 1e-5
    coeff = (1-k*w/2, 0, (d-1)*w/2, -k*h/2, c, k*w*h/4, -k, 0)
    return im.transform(im.size, Image.Transform.PERSPECTIVE, tuple(x/d for x in coeff),
                        Image.Resampling.BILINEAR)


def scatter(im, u, amount):
    w,h = im.size
    rng = random.Random(938)
    out = Image.new('RGBA', im.size)
    for j in range(9):
        for i in range(6):
            x,y = i*w//6,j*h//9
            right,bottom = (i+1)*w//6,(j+1)*h//9
            tile = im.crop((x,y,right,bottom))
            if not tile.width or not tile.height:
                continue
            for side in range(2):
                mask = Image.new('L',tile.size)
                ImageDraw.Draw(mask).polygon([(0,0),(tile.width,0),(0,tile.height)],255)
                piece = tile.copy()
                piece.putalpha(ImageChops.multiply(tile.getchannel('A'), ImageOps.invert(mask) if side else mask))
                dist = u*u*amount*rng.uniform(.8,2)
                dx,dy = (i-2.5+rng.uniform(-1,1))*w/5,(j-4+rng.uniform(-1,1))*h/7
                rot = piece.rotate(dist*rng.uniform(-130,130),expand=True)
                out.alpha_composite(rot,(round(x+dx*dist+(tile.width-rot.width)/2),
                                         round(y+dy*dist+(tile.height-rot.height)/2)))
    out.putalpha(out.getchannel('A').point(lambda x: x*(1-u)))
    return out


def light(im, field, color):
    mask = Image.fromarray(np.clip(field*255,0,255).astype('uint8')).resize(im.size)
    tint = Image.new('RGB', im.size, color)
    result = Image.composite(ImageChops.screen(im.convert('RGB'), tint), im.convert('RGB'), mask)
    result.putalpha(im.getchannel('A'))
    return result


def texture(im, m, u, phase):
    w,h = im.size
    a = TAU*phase
    if m.get('day'):
        dark = ImageChops.multiply(im, Image.new('RGBA', im.size,(55,82,145,255)))
        im = Image.blend(dark, im, u)
    if m.get('heat') or m.get('glitch') or m.get('vhs'):
        y = np.arange(h)[:,None]
        dx = np.sin(y*40/h+a*2)*w*.015*m.get('heat',0)
        rng = np.random.default_rng(int(phase*30)%2**32)
        bands = rng.uniform(-1,1,36)
        dx += (bands*(abs(bands)>.76))[36*y//h]*w*.09*m.get('glitch',0)
        dx += w*.008*np.sin(10*a+y*.05)*m.get('vhs',0)
        im = Image.fromarray(np.asarray(im)[y,(np.arange(w)+np.rint(dx).astype(int))%w])
    if m.get('rgb') or m.get('vhs'):
        r,g,b,alpha = im.split()
        offset = max(1,round(w*(.014*m.get('rgb',0)+.005*m.get('vhs',0))))
        im = Image.merge('RGBA',(ImageChops.offset(r,offset),g,ImageChops.offset(b,-offset),alpha))
    if m.get('noise') or m.get('vhs'):
        rng = np.random.default_rng(int(phase*60)%2**32)
        noise = rng.normal(0,22*m.get('noise',0)+9*m.get('vhs',0),(h,w)).astype(np.int16)
        noise[::3] -= round(30*m.get('vhs',0))
        arr = np.array(im)
        arr[:,:,:3] = np.clip(arr[:,:,:3]+noise[:,:,None],0,255)
        im = Image.fromarray(arr)
    if m.get('sweep') or m.get('rays'):
        y,x = np.mgrid[0:1:256j,0:1:256j]
        if m.get('sweep'):
            field = np.exp(-((x+.3*y+.2-1.7*(phase%1))/.085)**2)
            im = light(im, field*m['sweep'], (255,245,232))
        if m.get('rays'):
            angle = np.arctan2(x-.26,y+.08)
            field = (.5+.5*np.cos(32*angle+math.sin(a)))**5
            im = light(im, field*(1-y)*m['rays']*.65,(255,225,164))
    if m.get('pulse') or m.get('neon'):
        level = m.get('pulse',0)*(.55-.45*math.cos(a))
        if m.get('neon'):
            level += m['neon']*(1 if u>.36 or .08<u<.14 or .23<u<.29 else 0)
            im = ImageEnhance.Brightness(im).enhance(.25+level)
        halo = im.filter(ImageFilter.GaussianBlur(max(1,w*.032)))
        halo.putalpha(halo.getchannel('A').point(lambda v:min(255,v*level*2)))
        im = Image.alpha_composite(halo, ImageEnhance.Brightness(im).enhance(1+level*.55))
    if m.get('flip') or m.get('tilt') or m.get('carousel'):
        degrees = 360*phase*m.get('flip',0)+44*m.get('tilt',0)*math.sin(a)+35*m.get('carousel',0)*math.sin(a)
        im = perspective(im,degrees)
    if m.get('extrude'):
        size = max(1,round(min(w,h)*.04*m['extrude']))
        side = ImageEnhance.Brightness(im).enhance(.42)
        out = Image.new('RGBA',im.size)
        for k in range(size,0,-max(1,size//10)):
            out.alpha_composite(side,(k,k))
        out.alpha_composite(im)
        im = out
    if m.get('shatter') and u:
        im = scatter(im,u,m['shatter'])
    if m.get('curtain'):
        cut = round(w*u/2)
        out = Image.new('RGBA', im.size)
        out.alpha_composite(im.crop((0,0,w//2,h)),(-cut,0))
        out.alpha_composite(im.crop((w//2,0,w,h)),(w//2+cut,0))
        im = out
    if m.get('tv') and u<.6:
        tw,th = max(1,int(w*min(1,u*6))), max(1,int(h*max(.007,(u-.16)/.44)))
        out = Image.new('RGBA',im.size)
        out.alpha_composite(ImageEnhance.Brightness(im.resize((tw,th))).enhance(1+max(0,3-7*u)),((w-tw)//2,(h-th)//2))
        im = out
    return im


def sprites(p, l, a, b, t, density, grouped=True, camera=True, elapsed=None, *, preview=None):
    """Yield the same RGBA artwork and logical poses for Qt and offline export."""
    import professional as P
    m = l.get('motion', {})
    if l.get('is_null'):
        return
    for sample, opacity in samples(l,t):
        u, phase = timing(l,sample)
        v = pose(p,l,a,b,sample,grouped,elapsed)
        if camera:
            v = P.camera_pose(p,l,v,sample)
        v = spun_pose(l,v,elapsed if elapsed is not None else u*p['duration'])
        if v[3] <= 0:
            continue
        x,y,z,o,r = v
        width,height = l['w']*z,l['h']*z
        if preview is None:
            src = E.decode(P.frame_image(l,u,p['duration']))
        else:
            src = preview.image(l,u,p['duration'],min(2048,max(width,height)*density))
        ratio = min(1,max(width*density/src.width,height*density/src.height))
        if ratio < .9:
            src = src.resize((max(1,round(src.width*ratio)),max(1,round(src.height*ratio))),Image.Resampling.BILINEAR)
        if m.get('puppet') and puppet.supported(l):
            src=puppet.deform(src,m['puppet'],u)
        im = texture(src,m,u,phase)
        del src
        if camera:
            im,width,height = VC.defocus(p,l,sample,im,width,height)
        if m.get('mirror'):
            mirror = ImageOps.flip(im)
            fade = ImageOps.flip(Image.linear_gradient('L')).resize(im.size)
            mirror.putalpha(ImageChops.multiply(mirror.getchannel('A'),fade))
            yield mirror,(x,y-height*.8,width,height*.6,o*opacity*.45*m['mirror'],-r)
        yield im,(x,y,width,height,o*opacity,r)
        del im
    if m.get('burst'):
        w,h = D.size(p)
        u,_ = timing(l,t)
        dots = Image.new('RGBA',(max(1,round(w*density)),max(1,round(h*density))))
        draw = ImageDraw.Draw(dots)
        rng = random.Random(199)
        for i in range(75):
            theta = rng.random()*TAU
            dist = rng.uniform(.14,.66)*w*u*m['burst']
            x = (w*rng.uniform(.31,.69)+math.cos(theta)*dist)*density
            y = (115+math.sin(theta)*dist+140*u*u)*density
            radius = rng.uniform(.9,4)*density
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),(255,224,175,round(255*(1-u))))
        yield dots,(w/2,h/2,w,h,min(1,u*12),0)


def composite(target, im, geometry, size):
    x,y,width,height,opacity,angle = geometry
    sw,sh = size
    sx,sy = target.width/sw,target.height/sh
    theta = math.radians(angle)
    c,s = math.cos(theta),math.sin(theta)
    u,v = im.width/max(.001,width),im.height/max(.001,height)
    cy = sh-y
    coeff = (c*u/sx,-s*u/sy,im.width/2-u*(c*x-s*cy),
             s*v/sx,c*v/sy,im.height/2-v*(s*x+c*cy))
    # Match Pillow's premultiplied RGBA interpolation. Limit intermediate
    # surfaces to strips, keeping the inverse mapping in canvas coordinates.
    source=im.convert('RGBa')
    a,b,c,d,e,f=coeff
    rows=max(1,131072//target.width)
    lut=[round(k*max(0,opacity)) for k in range(256)] if opacity<1 else None
    for top in range(0,target.height,rows):
        height=min(rows,target.height-top)
        local=(a,b,c+b*top,d,e,f+e*top)
        strip=source.transform((target.width,height),Image.Transform.AFFINE,
                               local,Image.Resampling.BICUBIC).convert('RGBA')
        if lut:
            strip.putalpha(strip.getchannel('A').point(lut))
        target.alpha_composite(strip,(0,top))
        del strip
    return target


def render(p,t,a,b,resolution,groups=None,background=True):
    size = D.size(p)
    out = Image.new('RGBA',resolution,p['bg'] if background else (0,0,0,0))
    for group in groups or E.GROUPS:
        for _,l in ordered(p,group,t):
            for src,geometry in sprites(p,l,a,b,t,resolution[0]/size[0]):
                out=composite(out,src,geometry,size)
                del src
    return out


def plan(p,fps,scale):
    _,_,pw,ph,_ = D.spec(p)
    size = (round(pw*scale),round(ph*scale))
    groups = [g for g in E.GROUPS if ordered(p,g,0)]
    count = max(2,math.ceil(p['duration']*(fps or 12))+1)
    total = count*len(groups)
    cost = total*size[0]*size[1]*4
    valid = (count<=E.VIDEO_MAX_LAYER_FRAMES and total<=E.VIDEO_MAX_TOTAL_FRAMES and
             cost<=E.VIDEO_MAX_RGBA_BYTES and bool(groups))
    return size,groups,count,cost,valid


def bake(p,fps,scale,checkpoint,progress,loop=False):
    import base64
    size,groups,count,_,valid = plan(p,fps,scale)
    if not valid:
        raise ValueError('Motion: lower resolution or FPS')
    w,h = D.size(p)
    out = dict(p,layers=[],layer_folders={},manual_ios_states=False)
    out.pop('camera',None)
    out.pop('camera_shake',None)
    intervals = count-1
    if loop and count>2:
        count -= 1
    encoded = 0
    for j,g in enumerate(groups):
        frames = []
        for i in range(count):
            checkpoint()
            image = render(p,i/intervals,'Lock','Home',size,[g],False)
            raw = E.png(image)
            encoded += len(raw)
            if encoded > E.VIDEO_MAX_PNG_BYTES:
                raise ValueError('Motion: PNG > 384 MiB. Lower resolution or FPS.')
            if not i:
                layer = E.make_layer(raw,'Motion '+g,(w,h))
            frames.append(base64.b64encode(raw).decode())
            progress('Motion · '+g,j*count+i+1,count*len(groups))
        layer.update(group=g,w=w,h=h,frames=frames,video_fps=intervals/p['duration'],
                     poses={state:[w/2,h/2,1,1,0] for state in E.STATES})
        out['layers'].append(layer)
    return out


def _union(a, b):
    if not a or not b:
        return a or b
    return min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])


def _pad(rect, size):
    # Keep a two-pixel filtering border, including on partially transparent art.
    x,y,r,b = rect
    return max(0,x-2), max(0,y-2), min(size[0],r+2), min(size[1],b+2)


def _track(group, rect, size, screen, data):
    import base64
    import uuid
    x,y,r,b = rect
    sx,sy = screen[0]/size[0],screen[1]/size[1]
    cx,cy = (x+r)*sx/2,screen[1]-(y+b)*sy/2
    return dict(id=str(uuid.uuid4()).upper(),name='Motion '+group,group=group,
                w=(r-x)*sx,h=(b-y)*sy,image=base64.b64encode(data).decode(),
                poses={s:[cx,cy,1,1,0] for s in E.STATES})


def _compact_plane(p, group, size, count, intervals, directory, checkpoint, report):
    """Analyze the whole transition before trimming. Never crop individual poses."""
    full = (0,0,*size)
    visible = changed = None
    opaque = True
    paths = []
    first = None
    for i in range(count):
        checkpoint()
        im = render(p,i/intervals,'Lock','Home',size,[group],False)
        if i == 0:
            first = im
        elif changed != full:
            diff = ImageChops.difference(first,im).getbbox(alpha_only=False)
            changed = _union(changed,diff)
        if changed == full:
            first = None
        if visible != full:
            visible = _union(visible,im.getbbox())
        if opaque:
            opaque = im.getextrema()[3][0] == 255
        path = directory/f'{group}-{i}.png'
        im.save(path,compress_level=1)
        paths.append(path)
        del im
        report(i+1)
    screen = D.size(p)
    rect = _pad(visible,size) if visible else (0,0,1,1)
    layers = []
    if not changed:
        # A constant plane needs neither an animation nor duplicate images.
        layers.append(_track(group,rect,size,screen,texture_png.encode(first.crop(rect))))
        return layers,None

    plate = None
    if opaque and first is not None:
        # The unchanged border is kept in one backing layer. Only opaque
        # regions can cover it without changing source-over blending.
        inner = _pad(changed,size)
        if (inner[2]-inner[0])*(inner[3]-inner[1])*count < size[0]*size[1]*(count-1):
            layers.append(_track(group,full,size,screen,texture_png.encode(first)))
            rect = inner
            plate = first.crop(rect)
    del first
    for i,path in enumerate(paths):
        checkpoint()
        with Image.open(path) as source:
            crop = source.crop(rect)
        if plate is not None:
            # Replace identical opaque pixels with transparent runs. The static
            # backing provides these pixels at every timeOffset, including zero.
            delta = ImageChops.difference(plate,crop)
            red,green,blue,_alpha = delta.split()
            mask = ImageChops.lighter(red,ImageChops.lighter(green,blue))
            del delta,red,green,blue,_alpha
            mask = mask.point([0]+[255]*255)
            if mask.histogram()[0] > crop.width*crop.height//8:
                # A guard band avoids seams under bilinear sampling.
                mask = mask.filter(ImageFilter.MaxFilter(3))
                crop.paste((0,0,0,0),mask=ImageOps.invert(mask))
            del mask
        path.write_bytes(texture_png.encode(crop))
        del crop
        report(count+i+1)
    layer = _track(group,rect,size,screen,paths[0].read_bytes())
    layer['video_fps'] = intervals/p['duration']
    layers.append(layer)
    return layers,paths


def export_motion(p, target, fps, scale, checkpoint, progress, loop=False, compact=True):
    """Spool one frame at a time. Only internally created files reach the writer."""
    import tempfile
    from pathlib import Path
    size,groups,count,_,valid = plan(p,fps,scale)
    if not valid:
        raise ValueError('Motion: lower resolution or FPS')
    intervals = count-1
    if loop and count>2:
        count -= 1
    project = dict(p,layers=[],layer_folders={},manual_ios_states=False)
    project.pop('camera',None)
    project.pop('camera_shake',None)
    with tempfile.TemporaryDirectory(prefix='tendies-motion-') as tmp:
        tracks = {}
        for j,g in enumerate(groups):
            def report(i):
                progress('Motion · '+g,j*count*2+i,count*2*len(groups))
            if compact:
                layers,paths = _compact_plane(p,g,size,count,intervals,Path(tmp),checkpoint,report)
            else:
                paths=[]
                for i in range(count):
                    checkpoint()
                    path=Path(tmp)/f'{g}-{i}.png'
                    frame=render(p,i/intervals,'Lock','Home',size,[g],False)
                    frame.save(path)
                    del frame
                    paths.append(path)
                    report(2*(i+1))
                layer=_track(g,(0,0,*size),size,D.size(p),paths[0].read_bytes())
                layer['video_fps']=intervals/p['duration']
                layers=[layer]
            project['layers'].extend(layers)
            if paths:
                tracks[layers[-1]['id']] = paths
            report(count*2)
        checkpoint()
        progress('Сборка .tendies…',0,0)
        E.export_video(project,target,state_driven=not loop,checkpoint=checkpoint,
                       texture_files=tracks)

