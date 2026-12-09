import unittest,tempfile,zipfile,base64,copy,io
from pathlib import Path
import engine as E
class VideoExportTest(unittest.TestCase):
 def test_texture_loop(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(40,80),'red')),'video');l['frames']=[base64.b64encode(E.png(E.Image.new('RGBA',(40,80),c))).decode() for c in ('red','blue',(0,255,0,90))];l['video_fps']=4
  static=E.make_layer(E.png(E.Image.new('RGBA',(40,80),'white')),'static');p=dict(name='test',bg='#12101a',duration=.25,damping=50,stiffness=300,layers=[static,l]);original=copy.deepcopy(p)
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'v.tendies'
   for reverse in (False,True):
    E.export_video(p,f,reverse)
    with zipfile.ZipFile(f) as z:
     self.assertIsNone(z.testzip());n=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'));r=E.ET.fromstring(z.read(n)).find(E.tag('CALayer'));self.assertEqual(len(r.find(E.tag('sublayers'))),2)
     a=r.find('.//'+E.tag('animation'));self.assertEqual(a.get('keyPath'),'contents');self.assertEqual(a.get('repeatCount'),'inf');self.assertEqual(a.get('autoreverses'),'0');self.assertEqual(float(a.get('duration')),1.0 if reverse else .75);v=[e.get('src') for e in a.find(E.tag('values'))];self.assertEqual(len(v),4 if reverse else 3);self.assertEqual(v,v[:3]+[v[1]] if reverse else v[:3]);self.assertEqual(len(set(v)),3)
     self.assertEqual(len(list(r.iter(E.tag('animation')))),1);self.assertEqual(len(r.find(E.tag('stateTransitions'))),6);self.assertFalse(any(t.find(E.tag('elements'))[:] for t in r.find(E.tag('stateTransitions'))))
     for i in a.find(E.tag('values')):self.assertIn(n.rsplit('/',1)[0]+'/'+i.get('src'),z.namelist())
     im=E.Image.open(io.BytesIO(z.read(n.rsplit('/',1)[0]+'/'+a.find(E.tag('values'))[2].get('src'))));self.assertEqual(im.getpixel((0,0))[3],90)
    self.assertEqual(len(E.import_layers(f)),2)
  self.assertEqual(p,original)
 def test_state_driven(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(40,80),'red')),'video');l['frames']=[base64.b64encode(E.png(E.Image.new('RGBA',(40,80),c))).decode() for c in ('red','blue','green')]
  p=dict(name='state',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l])
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'v.tendies';E.export_video(p,f,state_driven=True)
   with zipfile.ZipFile(f) as z:
    n=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'));r=E.ET.fromstring(z.read(n)).find(E.tag('CALayer'))
    layer=r.find(E.tag('sublayers'))[0];self.assertEqual(layer.get('speed'),'0')
    anim=layer.find(E.tag('animations'))[0];self.assertEqual(anim.get('keyPath'),'contents');self.assertEqual(anim.get('repeatCount'),'0');self.assertEqual(anim.get('fillMode'),'both')
    states={st.get('name'):float(next(e.find(E.tag('value')).get('value') for e in st.iter(E.tag('LKStateSetValue')) if e.get('keyPath')=='timeOffset')) for st in r.find(E.tag('states'))}
    self.assertEqual(states['Locked'],0);self.assertEqual(states['Sleep'],0);self.assertAlmostEqual(states['Unlock'],2.5/12);self.assertAlmostEqual(float(layer.get('timeOffset')),states['Unlock'])
    count=0
    for tr in r.find(E.tag('stateTransitions')):
     for a in tr.iter(E.tag('animation')):
      count+=1;self.assertEqual(a.get('keyPath'),'timeOffset');self.assertEqual(a.get('type'),'CABasicAnimation');self.assertEqual(float(a.get('duration')),.8)
    self.assertEqual(count,2)
 def test_frame_sampling(self):
  self.assertEqual([E.video_frame_index(5,t) for t in (0,.25,.5,.75,1,.75,0)],[0,1,2,3,4,3,0])

 def test_playback_modes(self):
  self.assertEqual([E.playback_frame_index(3,0,'Ping-pong',i,1) for i in range(6)],[0,1,2,1,0,1])
  self.assertEqual([E.playback_frame_index(3,0,'Loop',i,1) for i in range(4)],[0,1,2,0])
  self.assertEqual(E.playback_frame_index(3,1,'Still'),0)
 def test_single_frame(self):
  self.assertEqual(E.playback_frame_index(1,1,'Ping-pong'),0)
  self.assertEqual(E.video_frame_index(37,1),36)
