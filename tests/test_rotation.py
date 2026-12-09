import unittest, tempfile, zipfile, math
from pathlib import Path
import engine as E
class RotationTests(unittest.TestCase):
 def setUp(self):
  self.l=E.make_layer(E.png(E.Image.new('RGBA',(100,200),'purple')),'rotation')
  self.p=dict(name='rotation',bg='#12101a',duration=1,damping=50,stiffness=300,layers=[self.l])
 def test_migration(self):
  self.l['rotation']=32;self.l['keys']={'Lock>Home':{'0.5':[1,2,1,1]}}
  E.normalize_rotation(self.l);self.assertEqual(E.pose_at(self.l,'Lock','Home',.5)[4],32);self.assertFalse(E.dynamic_rotation(self.l))
 def test_multi_turn(self):
  E.normalize_rotation(self.l);self.l['poses']['Home'][4]=720;self.l['ease']='linear';self.assertEqual(E.pose_at(self.l,'Lock','Home',.5)[4],360)
 def test_export(self):
  E.normalize_rotation(self.l);self.l['poses']['Home'][4]=360;self.l['keys']={'Lock>Home':{'0.3':[195,422,1,1,270]}}
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'rotation.tendies';E.export_v2(self.p,out,True)
   with zipfile.ZipFile(out) as z:
    self.assertIsNone(z.testzip());n=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'));root=E.ET.fromstring(z.read(n));tr=next(x for x in root.iter(E.tag('LKStateTransition')) if x.get('fromState')=='Lock' and x.get('toState')=='Home');a=next(x for x in tr.iter(E.tag('animation')) if x.get('keyPath')=='transform.rotation.z');v=[float(x.get('value')) for x in a.find(E.tag('values'))];t=[float(x.get('value')) for x in a.find(E.tag('keyTimes'))];self.assertAlmostEqual(v[t.index(.3)],math.radians(270));self.assertAlmostEqual(v[-1],2*math.pi);self.assertEqual(a.get('duration'),'1')
   self.assertAlmostEqual(E.import_layers(out)[0]['poses']['Home'][4],360)
