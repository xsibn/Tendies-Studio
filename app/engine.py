from motion_curve import ease as bezier_ease
from PIL import Image
import devices as D
import wake
import zipfile, plistlib, io, json, base64, uuid, copy, math, time, subprocess, shutil
from pathlib import Path
import xml.etree.ElementTree as ET
NS='http://www.apple.com/CoreAnimation/1.0'
ET.register_namespace('',NS)
def tag(s): return '{'+NS+'}'+s
from project_paths import ASSETS
from job_control import no_cancel
from image_motion import add_spin_animation, anchor_offset, caml_pose
STATES=['Lock','Locked','Home','Unlock','Sleep']
CLOCK_DEPTH_GROUP='Floating'
GROUPS=['Background',CLOCK_DEPTH_GROUP,'Foreground']
def png(im):
 b=io.BytesIO(); im.save(b,format='PNG'); return b.getvalue()
def make_layer(data,name,screen=(390,844)):
 im=Image.open(io.BytesIO(data)).convert('RGBA'); im.thumbnail((3000,3000)); w,h=im.size; sw,sh=screen; s=max(sw/w,sh/h)
 return dict(id=str(uuid.uuid4()).upper(),name=name,group='Background',image=base64.b64encode(png(im)).decode(),w=w*s,h=h*s,poses={k:[sw/2,sh/2,2 if k in ('Home','Unlock') else 1,1] for k in STATES})
# Use the same identifier fields as the two device-tested packages.
# Persist issued four-digit IDs so restarting the app does not reuse them.
import secrets, sqlite3, os
from contextlib import closing
ID_DB=Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.local/share')/'xsibn-tendies-studio-3'/'wallpaper-ids.sqlite3'
def fresh_wallpaper_id():
 ID_DB.parent.mkdir(parents=True,exist_ok=True)
 with closing(sqlite3.connect(ID_DB,timeout=30)) as db, db:
  db.execute('CREATE TABLE IF NOT EXISTS issued (id INTEGER PRIMARY KEY)')
  db.execute('BEGIN IMMEDIATE')
  used={r[0] for r in db.execute('SELECT id FROM issued')} | {9592,5074,6841,6842,8317}
  choices=list(set(range(1000,10000))-used)
  if not choices:raise ValueError('Wallpaper ID pool exhausted; no safe unused four-digit ID remains')
  n=secrets.choice(choices);db.execute('INSERT INTO issued VALUES (?)',(n,));return n

def renew_wallpaper_identity(files):
 descriptor=next(n for n in files if n.endswith('provider.descriptor.identifier'))
 old=int(files[descriptor]);new=fresh_wallpaper_id()
 def change(v):
  if isinstance(v,str):return str(new) if v==str(old) else v.replace(str(old)+'.',str(new)+'.')
  if type(v) is int and v==old:return new
  if isinstance(v,dict):return {k:change(x) for k,x in v.items()}
  if isinstance(v,list):return [change(x) for x in v]
  return v
 result={}
 for n,b in files.items():
  if n==descriptor:b=str(new).encode('ascii')
  elif n.endswith(('/Wallpaper.plist','suggestionMetadata.plist','contents.userInfo')):
   b=plistlib.dumps(change(plistlib.loads(b)),fmt=plistlib.FMT_BINARY,sort_keys=False)
  result[n.replace(str(old)+'.',str(new)+'.')]=b
 return result

def prune_constant_springs(tree):
 # Preserve all explicit keyframe tracks, including equal-endpoint motion.
 root=tree.find(tag('CALayer'));values={};animated=set()
 for e in root.iter(tag('LKStateSetValue')):
  v=e.find(tag('value'))
  if v is not None:values.setdefault((e.get('targetId'),e.get('keyPath')),set()).add(float(v.get('value')))
 for e in root.iter(tag('LKStateTransitionElement')):
  a=e.find(tag('animation'))
  if a is not None and a.get('type')!='CASpringAnimation':animated.add((e.get('targetId'),e.get('key')))
 constant={k for k,v in values.items() if len(v)==1 and k not in animated}
 # Only prune wildcard spring entries; retain explicit transition semantics.
 for tr in root.find(tag('stateTransitions')):
  if '*' not in (tr.get('fromState'),tr.get('toState')):continue
  elements=tr.find(tag('elements'))
  for e in list(elements):
   if (e.get('targetId'),e.get('key')) in constant:elements.remove(e)
 return tree

def export(project,path,template=ASSETS/'template.tendies',prune=True,native=False, *, checkpoint=no_cancel,nested_rotation=False):
 with zipfile.ZipFile(template) as z: files={n:z.read(n) for n in z.namelist()}
 sw,sh,pw,ph,scale=D.spec(project)
 for group in GROUPS:
  main=next(n for n in files if group+'-' in n and n.endswith('/main.caml')); prefix=main.rsplit('/',1)[0]+'/'
  tree=ET.fromstring(files[main]); root=tree.find(tag('CALayer')); subs=root.find(tag('sublayers')); subs.clear()
  if (sw,sh)!=(390,844):
   root.set('bounds',f'0 0 {sw} {sh}');root.set('position',f'{sw/2} {sh/2}')
  for n in list(files):
   if n.startswith(prefix+'assets/'): del files[n]
  if group==CLOCK_DEPTH_GROUP: ET.SubElement(subs,tag('CALayer'),dict(id=str(uuid.uuid4()),name='DepthAnchor',bounds='0 0 4 4',position=f'{sw/2:g} {sh*664/844:g}',opacity='0.01',backgroundColor='0 0 0 0.01'))
  if group=='Background':
   rgb=[int(project['bg'][i:i+2],16)/255 for i in (1,3,5)]; root.set('backgroundColor',' '.join(map(str,rgb+[1])))
  for st in root.find(tag('states')): st.find(tag('elements')).clear()
  for tr in root.find(tag('stateTransitions')): tr.find(tag('elements')).clear()
  for l in project['layers']:
   checkpoint()
   if l['group']!=group or l.get('is_null'): continue
   ident=l['id']; asset='assets/img_'+ident+'.png'; files[prefix+asset]=base64.b64decode(l['image']); x,y,s,o=caml_pose(l,pose5(l,l['poses']['Home' if native else 'Lock']))[:4]
   layer=ET.SubElement(subs,tag('CALayer'),dict(id=ident,name=l['name'],bounds=f'0 0 {l["w"]*s:.5f} {l["h"]*s:.5f}',position=f'{x} {y}',opacity=str(o),contentsGravity='resize',masksToBounds='1',cornerRadius='0'))
   ET.SubElement(ET.SubElement(layer,tag('contents')),tag('CGImage'),src=asset)
   if 'anchor' in l:
    u,v=l['anchor'];layer.set('anchorPoint',f'{u} {1-v}')
   add_spin_animation(layer,l,tag)
   if native and caml_rotation(l):
    angle=math.radians(pose5(l,l['poses']['Home'])[4]); c,q=math.cos(angle),math.sin(angle)
    layer.set('transform',f'{c} {q} 0 0 {-q} {c} 0 0 0 0 1 0 0 0 0 1')
   for st in root.find(tag('states')):
    x,y,s,o=caml_pose(l,pose5(l,l['poses'][st.get('name')]))[:4]
    props=[('bounds.size.width',l['w']*s),('bounds.size.height',l['h']*s),('position.x',x),('position.y',y)]
    if not native or len({v[3] for v in l['poses'].values()})>1:props.append(('opacity',o))
    if native and caml_rotation(l):props.append(('transform.rotation.z',math.radians(pose5(l,l['poses'][st.get('name')])[4])))
    for key,v in props:
     e=ET.SubElement(st.find(tag('elements')),tag('LKStateSetValue'),targetId=ident,keyPath=key); ET.SubElement(e,tag('value'),type='real',value=str(v))
   if native:continue
   for tr in root.find(tag('stateTransitions')):
    for key in ['bounds.size.width','bounds.size.height','position.x','position.y','opacity']:
     e=ET.SubElement(tr.find(tag('elements')),tag('LKStateTransitionElement'),targetId=ident,key=key)
     ET.SubElement(e,tag('animation'),type='CASpringAnimation',damping=str(project['damping']),mass='2',stiffness=str(project['stiffness']),velocity='0',duration=str(project['duration']),fillMode='backwards',keyPath=key,mica_autorecalculatesDuration='1')
  if native:
   for st in list(root.find(tag("states"))):
    if st.get("name") not in ("Locked","Unlock","Sleep"):root.find(tag("states")).remove(st)
   for tr in list(root.find(tag("stateTransitions"))):
    if tr.get("fromState") in ("Lock","Home") or tr.get("toState") in ("Lock","Home"):root.find(tag("stateTransitions")).remove(tr)
   if nested_rotation:_nest_swipe_layers(root,{l['id']:l for l in project['layers']})
  elif prune:prune_constant_springs(tree)
  files[main]=ET.tostring(tree,encoding='utf-8',xml_declaration=True)
 has_clock_depth=any(l['group']==CLOCK_DEPTH_GROUP and not l.get('hidden') and not l.get('is_null') for l in project['layers'])
 for n in list(files):
  if n.endswith('/Wallpaper.plist'):
   p=plistlib.loads(files[n])
   p['name']=project['name']
   metadata=p['assets']['lockAndHome']['default']
   metadata['name']=project['name']
   if has_clock_depth:
    # Depth samples register all three compositions, even with an empty Foreground.
    folder=n.rsplit('/',1)[0]+'/'
    foreground=next(asset for asset in files if asset.startswith(folder) and '_Foreground-' in asset and asset.endswith('/main.caml'))
    metadata['foregroundAnimationFileName']=foreground[len(folder):].split('/')[0]
   files[n]=plistlib.dumps(p,fmt=plistlib.FMT_BINARY)
 if (sw,sh,scale)!=(390,844,3):
  oldclass='390w-844h@3x~iphone';newclass=f'{sw}w-{sh}h@{scale}x~iphone'
  def rename(v):
   if isinstance(v,str):return v.replace(oldclass,newclass)
   if isinstance(v,dict):return {rename(k):rename(x) for k,x in v.items()}
   if isinstance(v,list):return [rename(x) for x in v]
   return v
  for n in list(files):
   if n.endswith('/Wallpaper.plist'):
    files[n]=plistlib.dumps(rename(plistlib.loads(files[n])),fmt=plistlib.FMT_BINARY)
   elif n.endswith('/index.xml'):
    index=plistlib.loads(files[n]);
    if 'documentWidth' in index:index['documentWidth']=float(sw);index['documentHeight']=float(sh);files[n]=plistlib.dumps(index)
  files={n.replace(oldclass,newclass):v for n,v in files.items()}
 files=renew_wallpaper_identity(files)
 old=next(iter(files)).split('/')[1]; new=str(uuid.uuid4()).upper()
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in files.items():
   checkpoint()
   z.writestr(n.replace(old,new),b)
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  for n in z.namelist():
   if n.endswith('/main.caml'):
    for e in ET.fromstring(z.read(n)).iter(tag('CGImage')): assert n.rsplit('/',1)[0]+'/'+e.get('src') in z.namelist()

import bisect, functools, tempfile, threading, queue
from PIL import ImageDraw, ImageFont

# Bound both the encoded keys and decoded surfaces, including large 4K sources.
_DECODE_LIMIT=12*1024**2
_decoded={}
_decode_lock=threading.Lock()
_decode_cost=0

def decode(data):
 global _decode_cost
 with _decode_lock:
  if data in _decoded:
   entry=_decoded.pop(data)
   _decoded[data]=entry
   return entry[0]
 with Image.open(io.BytesIO(base64.b64decode(data))) as source:
  image=source.convert('RGBA')
 cost=image.width*image.height*4+len(data)
 if cost<=_DECODE_LIMIT:
  with _decode_lock:
   if data in _decoded:return _decoded[data][0]
   while _decoded and (_decode_cost+cost>_DECODE_LIMIT or len(_decoded)>=8):
    _decode_cost-=_decoded.pop(next(iter(_decoded)))[1]
   _decoded[data]=(image,cost)
   _decode_cost+=cost
 return image

def normalize_rotation(layer):
 angle=layer.pop('rotation',0)
 for v in list(layer['poses'].values())+[v for keys in layer.get('keys',{}).values() for v in keys.values()]:
  if len(v)==4:v.append(angle)
 return layer

def pose5(layer,v):
 return list(v) if len(v)==5 else list(v)+[layer.get('rotation',0)]

def dynamic_rotation(layer):
 return len({pose5(layer,v)[4] for v in list(layer['poses'].values())+[v for keys in layer.get('keys',{}).values() for v in keys.values()]})>1

def pose_at(layer,a,b,t):
 frames={0.0:layer['poses'][a],1.0:layer['poses'][b]}
 frames.update({float(k):v for k,v in layer.get('keys',{}).get(a+'>'+b,{}).items()})
 if any(len(v)==5 for v in frames.values()):frames={k:pose5(layer,v) for k,v in frames.items()}
 times=sorted(frames); i=max(0,min(len(times)-2,bisect.bisect_right(times,t)-1)); x,y=times[i:i+2]; u=max(0,min(1,(t-x)/(y-x)))
 mode=layer.get('ease','smooth')
 if mode=='bezier':u=bezier_ease(u,layer.get('bezier',[.42,0,.58,1]))
 elif mode=='smooth':u=u*u*(3-2*u)
 elif mode=='in':u=u*u
 elif mode=='out':u=1-(1-u)**2
 return [p+(q-p)*(bezier_ease(max(0,min(1,(t-x)/(y-x))),layer["curves"][name]) if name in layer.get("curves",{}) else u) for name,p,q in zip(("x","y","scale","opacity","rotation"),frames[x],frames[y])]

def caml_rotation(layer):
 return dynamic_rotation(layer) or ('anchor' in layer and pose5(layer,layer['poses']['Lock'])[4] != 0)


def stable_project(p):
 p=copy.deepcopy(p)
 for l in p['layers']:
  if l.get('hidden') or l.get('is_null'): continue
  if caml_rotation(l):normalize_rotation(l);continue
  angle=pose5(l,l['poses']['Lock'])[4]
  if angle:
   im=decode(l['image']).rotate(angle,Image.Resampling.BICUBIC,expand=True); original=decode(l['image']); l['w']*=im.width/original.width; l['h']*=im.height/original.height;l['image']=base64.b64encode(png(im)).decode()
  l.pop('rotation',None)
  for v in list(l['poses'].values())+[v for keys in l.get('keys',{}).values() for v in keys.values()]:
   if len(v)==5:v[4]=0
 p['layers']=[l for l in p['layers'] if not l.get('hidden') and not l.get('is_null')]
 return p

# The original Tendies Maker sample uses two consistent pose families.
IOS_POSE_ALIAS={'Lock':'Lock','Locked':'Lock','Sleep':'Lock','Home':'Home','Unlock':'Home'}
def synchronize_ios_states(p):
 p=copy.deepcopy(p)
 return sync_ios_inplace(p)

def sync_ios_inplace(p):
 if p.get('manual_ios_states',False):return p
 for layer in p['layers']:
  for state,source in IOS_POSE_ALIAS.items():
   if state!=source:layer['poses'][state]=list(layer['poses'][source])
  original=layer.get('keys')
  if not original:continue
  # Only the two authored tracks can change in unified mode. Keep matching
  # derived tracks, without aliasing editable pose lists between states.
  keys={}
  for a,b,source in IOS_TRACKS:
   seq=original.get(source)
   if not seq:continue
   name=a+'>'+b
   previous=original.get(name)
   if name==source:keys[name]=seq
   elif previous is not seq and previous==seq:keys[name]=previous
   else:keys[name]={k:list(v) for k,v in seq.items()}
  layer['keys']=keys
 return p


IOS_TRACKS=[(a,b,IOS_POSE_ALIAS[a]+'>'+IOS_POSE_ALIAS[b])
            for a in STATES for b in STATES if IOS_POSE_ALIAS[a]!=IOS_POSE_ALIAS[b]]


def history_snapshot(project):
 """Derived gesture tracks are regenerated by Studio.restore, not stored 25 times."""
 if project.get('manual_ios_states'):return copy.deepcopy(project)
 def compact(layer):
  if not layer.get('keys'):return layer
  keys={key:seq for key,seq in layer['keys'].items() if key in ('Lock>Home','Home>Lock')}
  return dict(layer,keys=keys)
 snapshot=dict(project,layers=[compact(l) for l in project['layers']])
 return copy.deepcopy(snapshot)


def export_v2(p,path,experimental=False, *, checkpoint=no_cancel,nested_rotation=True):
 if not experimental:
  p=copy.deepcopy(p);p['manual_ios_states']=False
  p=stable_project(synchronize_ios_states(p))
  nested=nested_rotation and has_swipe_rotation(p)
  if nested:wake.prepare(p)
  export(p,path,native=True,checkpoint=checkpoint,nested_rotation=nested)
  return
 p=wake.prepare(stable_project(synchronize_ios_states(p))); export(p,path,prune=False,checkpoint=checkpoint)
 rotating={l['id'] for l in p['layers'] if caml_rotation(l)}
 if not experimental and not rotating:return
 with zipfile.ZipFile(path) as z: files={n:z.read(n) for n in z.namelist()}
 byid={l['id']:l for l in p['layers']}
 for n in list(files):
  if not n.endswith('/main.caml'):continue
  tree=ET.fromstring(files[n]); root=tree.find(tag('CALayer'))
  local=[l for l in p['layers'] if any(e.get('id')==l['id'] for e in root.find(tag('sublayers')))]
  for l in local:
   if l['id'] not in rotating:continue
   ident=l['id']; angle=math.radians(pose5(l,l['poses']['Lock'])[4]); c=math.cos(angle); q=math.sin(angle)
   el=next(e for e in root.find(tag('sublayers')) if e.get('id')==ident)
   el.set('transform',f'{c} {q} 0 0 {-q} {c} 0 0 0 0 1 0 0 0 0 1')
   for st in root.find(tag('states')):
    e=ET.SubElement(st.find(tag('elements')),tag('LKStateSetValue'),targetId=ident,keyPath='transform.rotation.z')
    ET.SubElement(e,tag('value'),type='real',value=str(math.radians(pose5(l,l['poses'][st.get('name')])[4])))
   for tr in root.find(tag('stateTransitions')):
    e=ET.SubElement(tr.find(tag('elements')),tag('LKStateTransitionElement'),targetId=ident,key='transform.rotation.z')
    ET.SubElement(e,tag('animation'),type='CASpringAnimation',damping=str(p['damping']),mass='2',stiffness=str(p['stiffness']),velocity='0',duration=str(p['duration']),fillMode='backwards',keyPath='transform.rotation.z')
  # Explicit source/target transitions precede wildcard transitions.
  transitions=root.find(tag('stateTransitions'))
  for a in STATES:
   for b in STATES:
    if a==b:continue
    layers=[l for l in local if (experimental and (l.get('keys',{}).get(a+'>'+b) or l.get('ease')=='bezier' or l.get('curves'))) or l['id'] in rotating]
    if not layers:continue
    tr=ET.Element(tag('LKStateTransition'),fromState=a,toState=b); elems=ET.SubElement(tr,tag('elements'))
    for l in p['layers']:
     if not any(e.get('id')==l['id'] for e in root.find(tag('sublayers'))):continue
     props=[('position.x',0,1),('position.y',1,1),('bounds.size.width',2,l['w']),('bounds.size.height',2,l['h']),('opacity',3,1)]
     if l['id'] in rotating:props.append(('transform.rotation.z',4,math.pi/180))
     for key,idx,mul in props:
      e=ET.SubElement(elems,tag('LKStateTransitionElement'),targetId=l['id'],key=key)
      if not experimental and idx!=4:
       ET.SubElement(e,tag('animation'),type='CASpringAnimation',damping=str(p['damping']),mass='2',stiffness=str(p['stiffness']),velocity='0',duration=str(p['duration']),fillMode='backwards',keyPath=key);continue
      anim=ET.SubElement(e,tag('animation'),type='CAKeyframeAnimation',keyPath=key,duration=str(p['duration']),fillMode='backwards',calculationMode='discrete' if l.get('discrete_frame') and idx==3 else 'linear')
      vals=ET.SubElement(anim,tag('values')); times=ET.SubElement(anim,tag('keyTimes'))
      for t in sorted({i/60 for i in range(61)} | {float(k) for k in l.get('keys',{}).get(a+'>'+b,{})}):
       ET.SubElement(vals,tag('real'),value=str((round(pose_at(l,a,b,t)[idx]) if l.get('discrete_frame') and idx==3 else caml_pose(l,pose5(l,pose_at(l,a,b,t)))[idx])*mul)); ET.SubElement(times,tag('real'),value=str(t))
    transitions.insert(0,tr)
  wake.transitions(root,local)
  if nested_rotation and any(caml_rotation(l) for l in local):
   _nest_swipe_layers(root,byid,advanced=True)
  files[n]=ET.tostring(tree,encoding='utf-8',xml_declaration=True)
 tmp=str(path)+'.tmp'
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in files.items():
   checkpoint()
   z.writestr(n,b)
 with zipfile.ZipFile(tmp) as z:
  if z.testzip():raise ValueError('ZIP повреждён')
 Path(tmp).replace(path)


def import_layers(f, *, checkpoint=no_cancel):
 layers=[]
 with zipfile.ZipFile(f) as z:
  for group in GROUPS:
   for n in z.namelist():
    if group+'-' not in n or not n.endswith('/main.caml'):continue
    root=ET.fromstring(z.read(n)).find(tag('CALayer')); prefix=n.rsplit('/',1)[0]+'/'
    for e in root.iter(tag('CALayer')):
     checkpoint()
     img=e.find(tag('contents'))
     if img is None:continue
     if not img.get('src'):img=img.find('.//'+tag('CGImage'))
     if img is None or not img.get('src'):continue
     l=make_layer(z.read(prefix+img.get('src')),e.get('name','Image'));l['group']=group; bounds=list(map(float,e.get('bounds').split()));x,y=map(float,e.get('position').split());l['w'],l['h']=bounds[2:];l['poses']={k:[x,y,1,float(e.get('opacity','1'))] for k in STATES}
     for st in root.findall(f"{tag('states')}/{tag('LKState')}"):
      k=st.get('name');p=l['poses'].get(k)
      if p is None:continue
      for v in st.iter(tag('LKStateSetValue')):
       if v.get('targetId')!=e.get('id'):continue
       val=float(v.find(tag('value')).get('value'));key=v.get('keyPath')
       if key=='position.x':p[0]=val
       elif key=='position.y':p[1]=val
       elif key=='bounds.size.width':p[2]=val/l['w']
       elif key=='transform.scale.xy':p[2]=val
       elif key=='opacity':p[3]=val
       elif key=='transform.rotation.z':
        if len(p)==4:p.append(0)
        p[4]=math.degrees(val)
     if e.get('anchorPoint') and e.get('anchorPoint') != '0.5 0.5':
      u,v=map(float,e.get('anchorPoint').split())
      l['anchor']=[u,1-v]
      for pose in l['poses'].values():
       dx,dy=anchor_offset(l,pose5(l,pose))
       pose[0]-=dx;pose[1]-=dy
     names={st.get("name") for st in root.findall(f"{tag('states')}/{tag('LKState')}")}
     if names=={"Locked","Unlock","Sleep"}:
      l["poses"]["Lock"]=copy.deepcopy(l["poses"]["Locked"]);l["poses"]["Home"]=copy.deepcopy(l["poses"]["Unlock"])
     layers.append(l)
 if not layers:raise ValueError('Нет поддерживаемых PNG-слоёв')
 return layers


def import_device(f):
 with zipfile.ZipFile(f) as z:
  for n in z.namelist():
   if n.endswith('/Wallpaper.plist'):
    cls=plistlib.loads(z.read(n)).get('logicalScreenClass','')
    for key,(w,h,pw,ph,scale) in D.PRESETS.items():
     if cls==f'{w}w-{h}h@{scale}x~iphone':return key
 return D.DEFAULT


# High quality textures are expensive even when PNG files compress well.
VIDEO_MAX_LAYER_FRAMES=600
VIDEO_MAX_TOTAL_FRAMES=900
VIDEO_MAX_PNG_BYTES=384*1024**2
VIDEO_MAX_RGBA_BYTES=3*1024**3

def texture_cost(frame):
 import struct
 head=base64.b64decode(frame[:32])
 if head[:8]==b'\x89PNG\r\n\x1a\n' and head[12:16]==b'IHDR':
  w,h=struct.unpack('>II',head[16:24])
 else:
  with Image.open(io.BytesIO(base64.b64decode(frame))) as im:w,h=im.size
 return len(frame)*3//4,w*h*4

def video_budget(layers):
 count=encoded=rgba=0
 for l in layers:
  if l.get('hidden') or l.get('is_null'):continue
  frames=l.get('frames') or []
  if len(frames)>VIDEO_MAX_LAYER_FRAMES:raise ValueError('Video limit: 600 frames per layer. Trim or lower FPS.')
  count+=len(frames)
  for frame in frames:
   a,b=texture_cost(frame);encoded+=a;rgba+=b
  if count>VIDEO_MAX_TOTAL_FRAMES or encoded>VIDEO_MAX_PNG_BYTES or rgba>VIDEO_MAX_RGBA_BYTES:
   raise ValueError('Video texture budget exceeded (900 frames / 384 MiB PNG / 3 GiB decoded RGBA). Trim or lower resolution/FPS.')
 return count,encoded,rgba

def cache_pixmap(cache,key,pix,budget=96*1024**2):
 cache[key]=pix
 while len(cache)>1 and (len(cache)>512 or sum(v.width()*v.height()*4 for v in cache.values())>budget):
  cache.pop(next(iter(cache)))

def has_swipe_rotation(project):
 return any(not l.get('hidden') and not l.get('is_null') and
            (caml_rotation(l) or l.get('wake',{}).get('angle',0))
            for l in project['layers'])


def _orientation(node):
 node.attrib.update(zPosition='0',geometryFlipped='0',cornerRadius='0',allowsEdgeAntialiasing='1',
                    allowsGroupOpacity='1',contentsFormat='RGBA8',cornerCurve='circular')
 node.attrib.pop('transform',None)
 for axis in 'zxy':node.set('transform.rotation.'+axis,'0')
 node.set('transform','rotate(0deg) rotate(0deg, 0, 1, 0) rotate(0deg, 1, 0, 0)')


def _nest_swipe_layers(root,models,advanced=False):
 """Group layers under the state owner, retaining texture and gesture timelines."""
 subs=root.find(tag('sublayers'))
 if not len(subs):return
 root.attrib.update(id='__capRootLayer__',opacity='1')
 _orientation(root)
 group=ET.Element(tag('CALayer'),id='100001',name='Root Layer',bounds=root.get('bounds'),
                  position=root.get('position'),opacity='1')
 _orientation(group)
 group.append(subs)
 outer=ET.Element(tag('sublayers'))
 outer.append(group)
 states=root.find(tag('states'))
 root[:]=[outer,ET.Element(tag('modules')),states,root.find(tag('stateTransitions'))]
 ids={}
 for i,el in enumerate(subs):
  model=models.get(el.get('id'))
  if model is None:continue
  x,y,z,o,_=caml_pose(model,pose5(model,model['poses']['Lock' if advanced else 'Home']))
  el.attrib.update(bounds=f"0 0 {model['w']*z} {model['h']*z}",position=f'{x} {y}',
                   opacity=str(o),masksToBounds='0')
  _orientation(el)
  if advanced:continue
  ids[el.get('id')]='card'+str(i)
  el.set('id',ids[el.get('id')])
 if advanced:return  # Preserve explicit keyframes, state names and authored track IDs.
 for entry in root.iter():
  if entry.get('targetId') in ids:entry.set('targetId',ids[entry.get('targetId')])
 # Match the tested C layout: explicit opacity for each card, then its rotation tracks.
 for state in states:
  elements=state.find(tag('elements'))
  props={(e.get('targetId'),e.get('keyPath')):e for e in elements}
  ordered=[]
  rotations=[]
  for old,new in ids.items():
   for key in ('bounds.size.width','bounds.size.height','position.x','position.y'):
    ordered.append(props[new,key])
   opacity=props.get((new,'opacity'))
   if opacity is None:
    opacity=ET.Element(tag('LKStateSetValue'),targetId=new,keyPath='opacity')
    ET.SubElement(opacity,tag('value'),type='real',value=str(models[old]['poses'][state.get('name')][3]))
   ordered.append(opacity)
   if (new,'transform.rotation.z') in props:rotations.append(props[new,'transform.rotation.z'])
  known=set(ordered+rotations)
  elements[:]=ordered+rotations+[e for e in elements if e not in known]
 for val in states.iter(tag('value')):
  number=float(val.get('value'))
  if number.is_integer():val.attrib.update(type='integer',value=str(int(number)))
 # Empty gesture transitions use iOS timing. Preserve any particle timeOffset tracks.
 transitions=root.find(tag('stateTransitions'))
 order=[pair for name in ('Locked','Unlock','Sleep') for pair in (('*',name),(name,'*'))]
 transitions[:]=sorted(transitions,key=lambda tr:order.index((tr.get('fromState'),tr.get('toState'))))


def export_video(p,path,autoreverse=False,state_driven=False, *, checkpoint=no_cancel, texture_files=None,nested_rotation=True):
 """Independent continuous texture animation, experimental on PosterKit.
 Native endpoint geometry is preserved; state mode animates timeOffset.
 """
 with tempfile.TemporaryDirectory(prefix='tendies-video-') as tmp:
  _write_video(p,path,autoreverse,state_driven,checkpoint,texture_files,Path(tmp),nested_rotation)


def _write_video(p,path,autoreverse,state_driven,checkpoint,texture_files,spool,nested_rotation):
 import effects as F
 import hashlib
 p=copy.deepcopy(p);p['manual_ios_states']=False
 sync_ios_inplace(p);tracks={};video_budget(p['layers'])
 texture_files = dict(texture_files or {})
 # These paths are created by the exporter, never read from a project.
 if texture_files:
  if any(l.get('frames') for l in p['layers']):
   raise ValueError('Mixed texture sources')
  total=encoded=rgba=0
  for paths in texture_files.values():
   if not paths or len(paths)>VIDEO_MAX_LAYER_FRAMES:
    raise ValueError('Invalid Motion track length')
   total+=len(paths)
   for file in paths:
    checkpoint()
    encoded+=file.stat().st_size
    with Image.open(file) as im:rgba+=im.width*im.height*4
    if total>VIDEO_MAX_TOTAL_FRAMES or encoded>VIDEO_MAX_PNG_BYTES or rgba>VIDEO_MAX_RGBA_BYTES:
     raise ValueError('Motion: lower resolution or FPS')
 encoded=rgba=0
 for l in p['layers']:
  checkpoint()
  if l.get('hidden') or l.get('is_null'):continue
  if l['id'] in texture_files:
   tracks[l['id']]=(texture_files[l['id']],l['video_fps'],'state' if state_driven else 'loop')
   continue
  frames=l.get('frames')
  if not frames:
   l['image']=F.layer_image(l,F.particle_image(l) if l.get('particles') else None);continue
  fps=float(l.get('video_fps',12))
  if not math.isfinite(fps) or fps<=0:raise ValueError('Invalid video FPS')
  # Static rotation is baked consistently into every texture by matching the
  # geometry adjustment performed by stable_project on the first frame.
  angle=pose5(l,l['poses']['Lock'])[4] if not caml_rotation(l) else 0
  rendered=[]
  for i,frame in enumerate(frames):
   checkpoint()
   processed=F.layer_image(l,frame,cache=False)
   if not i:l['image']=processed
   if angle:
    processed=base64.b64encode(png(decode(processed).rotate(angle,Image.Resampling.BICUBIC,expand=True))).decode()
   cost,pixels=texture_cost(processed)
   encoded+=cost
   rgba+=pixels
   if encoded>VIDEO_MAX_PNG_BYTES or rgba>VIDEO_MAX_RGBA_BYTES:
    raise ValueError('Video texture budget exceeded. Trim or lower resolution/FPS.')
   # Keep original frames by reference. Spool derived textures instead of
   # retaining a second encoded sequence until the ZIP is complete.
   if processed is frame:
    rendered.append(frame)
   else:
    file=spool/f'{len(tracks)}-{i}.png'
    file.write_bytes(base64.b64decode(processed))
    rendered.append(file)
  mode=l.get('texture_playback') or ('state' if state_driven else 'pingpong' if autoreverse else 'loop')
  tracks[l['id']]=(rendered,fps,mode)
 with tempfile.TemporaryDirectory() as d:
  f=Path(d)/'base.tendies'
  # Looping textures can run independently of explicit gesture and Wake tracks.
  # Keep the verified native timeOffset state machine for state-driven textures.
  explicit=not state_driven and not texture_files and (
      wake.active(p) or any(caml_rotation(l) for l in p['layers'] if not l.get('hidden')))
  nested=nested_rotation and not texture_files and has_swipe_rotation(p)
  if nested:
   staged=wake.prepare(stable_project(p))
   models={l['id']:l for l in staged['layers']}
   export(staged,f,native=True,checkpoint=checkpoint)
  elif explicit:
   export_v2(p,f,True,checkpoint=checkpoint,nested_rotation=False)
  else:
   export(stable_project(p),f,native=True,checkpoint=checkpoint)
  with zipfile.ZipFile(f) as z:files={n:z.read(n) for n in z.namelist()}
  for n in list(files):
   checkpoint()
   if not n.endswith('/main.caml'):continue
   tree=ET.fromstring(files[n]);root=tree.find(tag('CALayer'));prefix=n.rsplit('/',1)[0]+'/'
   for layer in root.find(tag('sublayers')):
    ident=layer.get('id')
    if ident not in tracks:continue
    frames,fps,mode=tracks[ident];paths=[];seen={}
    for i,frame in enumerate(frames):
     checkpoint()
     # Keep repeated samples in the CAML timeline, store their PNG only once.
     disk=isinstance(frame,Path)
     if disk:
      with frame.open('rb') as handle:
       digest=hashlib.file_digest(handle,'sha256').digest() if hasattr(hashlib,'file_digest') else hashlib.sha256(handle.read()).digest()
     else:
      digest=hashlib.sha256(frame.encode('ascii') if isinstance(frame,str) else frame).digest()
     if digest not in seen:
      asset=f'assets/video_{ident}_{i:04d}.png'
      seen[digest]=asset
      files[prefix+asset]=(disk,frame)
     paths.append(seen[digest])
    contents=layer.find(tag('contents'))
    for old in contents.iter(tag('CGImage')):files.pop(prefix+old.get('src'),None)
    contents.clear();contents.set('type','CGImage');contents.set('src',paths[0]);layer.set('contentsFormat','RGBA8')
    if mode=='state' and len(paths)>1:
     # Reproduce the TimeOffset test verified on a real iPhone.
     duration=len(paths)/fps;end=duration*(len(paths)-.5)/len(paths)
     layer.set('speed','0');layer.set('timeOffset',str(end))
     anim=ET.SubElement(ET.SubElement(layer,tag('animations')),tag('animation'),type='CAKeyframeAnimation',keyPath='contents',calculationMode='discrete',beginTime='1e-100',duration=str(duration),removedOnCompletion='0',repeatCount='0',repeatDuration='0',speed='1',timeOffset='0',autoreverses='0',fillMode='both')
     values=ET.SubElement(anim,tag('values'))
     for asset in paths:ET.SubElement(values,tag('CGImage'),src=asset)
     for st in root.find(tag('states')):
      e=ET.SubElement(st.find(tag('elements')),tag('LKStateSetValue'),targetId=ident,keyPath='timeOffset')
      ET.SubElement(e,tag('value'),type='real',value=str(end if st.get('name')=='Unlock' else 0))
     for tr in root.find(tag('stateTransitions')):
      a,b=tr.get('fromState'),tr.get('toState')
      if (a=='Unlock')==(b=='Unlock'):continue
      e=ET.SubElement(tr.find(tag('elements')),tag('LKStateTransitionElement'),targetId=ident,key='timeOffset')
      ET.SubElement(e,tag('animation'),type='CABasicAnimation',keyPath='timeOffset',duration=str(p['duration']),fillMode='backwards',removedOnCompletion='1')
    elif len(paths)>1:
     # Explicit reverse leg: no duplicated turnaround or loop-boundary frames.
     playback=paths+paths[-2:0:-1] if mode=='pingpong' else paths
     anim=ET.SubElement(ET.SubElement(layer,tag('animations')),tag('animation'),type='CAKeyframeAnimation',keyPath='contents',calculationMode='discrete',beginTime='1e-100',duration=str(len(playback)/fps),removedOnCompletion='0',repeatCount='inf',repeatDuration='0',speed='1',timeOffset='0',autoreverses='0')
     values=ET.SubElement(anim,tag('values'))
     for asset in playback:ET.SubElement(values,tag('CGImage'),src=asset)
   if nested:_nest_swipe_layers(root,models)
   files[n]=ET.tostring(tree,encoding='utf-8',xml_declaration=True)
  out=Path(d)/'final.tendies'
  with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
   for n,b in files.items():
    checkpoint()
    if isinstance(b,tuple):
     disk,source=b
     if disk:z.write(source,n)
     else:z.writestr(n,base64.b64decode(source))
    else:z.writestr(n,b)
  with zipfile.ZipFile(out) as z:
   if z.testzip():raise ValueError('Invalid archive')
   members=set(z.namelist())
   for n in members:
    checkpoint()
    if not n.endswith('/main.caml'):continue
    for e in ET.fromstring(z.read(n)).iter():
     if e.get('src') and e.tag in (tag('CGImage'),tag('contents'),tag('value')):
      if n.rsplit('/',1)[0]+'/'+e.get('src') not in members:raise ValueError('Missing texture')
  checkpoint()
  shutil.copyfile(out,path)


def video_frame_index(count,progress):
 return min(max(0,count-1),int(max(0,min(1,progress))*max(0,count-.5)))


def playback_frame_index(count,progress,mode='State-driven',elapsed=0,fps=12):
 if count<=1 or mode=='Still':return 0
 if mode=='Loop':return int(max(0,elapsed)*fps)%count
 if mode=='Ping-pong':
  i=int(max(0,elapsed)*fps)%(2*count-2)
  return min(i,2*count-2-i)
 return video_frame_index(count,progress)
