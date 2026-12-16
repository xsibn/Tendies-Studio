import unittest,tempfile,zipfile,copy
from pathlib import Path
import engine as E
class NativeTests(unittest.TestCase):
 def test_native_structure_and_roundtrip(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(40,80),'red')),'test'); E.normalize_rotation(l)
  l['poses']['Lock']=[100,200,.5,1,0];l['poses']['Home']=[-200,400,1.7,.8,90];l['keys']={'Lock>Home':{'0.5':[0,0,1,1,45]}};l['curves']={'x':[0,0,1,1]}
  p=dict(name='test',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l],manual_ios_states=True);original=copy.deepcopy(p)
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'a.tendies';E.export_v2(p,f)
   with zipfile.ZipFile(f) as z:
    for n in z.namelist():
     if not n.endswith('main.caml'):continue
     r=E.ET.fromstring(z.read(n)).find(E.tag('CALayer'));self.assertEqual([x.get('name') for x in r.find(E.tag('states'))],['Locked','Unlock','Sleep']);self.assertEqual(len(r.find(E.tag('stateTransitions'))),6);self.assertFalse(any(r.iter(E.tag('animation'))))
     if 'Background-' in n:
      wrapper=r.find(E.tag('sublayers'))[0]
      self.assertEqual(wrapper.get('position'),'195 422')
      self.assertEqual(wrapper.find(E.tag('sublayers'))[0].get('position'),'-200 400')
   q=E.import_layers(f)[0];self.assertEqual(q['poses']['Lock'][:2],[100,200]);self.assertEqual(q['poses']['Home'][:2],[-200,400]);self.assertAlmostEqual(q['poses']['Home'][4],90)
  self.assertEqual(p,original)

 def test_clock_depth_references_all_compositions_and_keeps_video_timing(self):
  layer=E.make_layer(E.png(E.Image.new('RGBA',(16,16),(255,0,0,128))),'Cover')
  layer.update(group=E.CLOCK_DEPTH_GROUP,frames=[layer['image']]*2,video_fps=24)
  project=dict(name='depth',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[layer])
  with tempfile.TemporaryDirectory() as d:
   for video in (False,True):
    with self.subTest(video=video):
     path=Path(d)/'depth.tendies'
     if video:E.export_video(project,path,state_driven=True)
     else:E.export_v2(project,path)
     with zipfile.ZipFile(path) as z:
      plist=next(n for n in z.namelist() if n.endswith('/Wallpaper.plist'))
      metadata=E.plistlib.loads(z.read(plist))['assets']['lockAndHome']['default']
      root=plist.rsplit('/',1)[0]
      for key in ('backgroundAnimationFileName','floatingAnimationFileNameKey','foregroundAnimationFileName'):
       self.assertIn(f'{root}/{metadata[key]}/main.caml',z.namelist())
      caml=E.ET.fromstring(z.read(f"{root}/{metadata['floatingAnimationFileNameKey']}/main.caml"))
      cover=next(n for n in caml.iter(E.tag('CALayer')) if n.get('id')==layer['id'])
      self.assertEqual('timeOffset' in cover.attrib,video)
