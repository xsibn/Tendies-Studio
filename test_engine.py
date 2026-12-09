import unittest, tempfile, pathlib, zipfile, copy
import engine as s
class Tests(unittest.TestCase):
 def setUp(self):
  self.layer=s.make_layer(s.png(s.Image.new('RGBA',(100,200),'purple')),'test')
  self.p=dict(name='test',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[self.layer])
 def test_interpolation(self):
  self.layer['keys']={'Lock>Home':{'0.5':[200,400,1.3,.5]}}
  self.assertEqual(s.pose_at(self.layer,'Lock','Home',.5),[200,400,1.3,.5]);self.assertEqual(s.pose_at(self.layer,'Lock','Home',1),self.layer['poses']['Home'])
 def test_stable(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'a.tendies';s.export_v2(self.p,p)
   with zipfile.ZipFile(p) as z:self.assertIsNone(z.testzip());self.assertFalse(any(b'CASpringAnimation' in z.read(n) for n in z.namelist() if n.endswith('main.caml')))
 def test_experimental(self):
  self.layer['keys']={'Lock>Home':{'0.5':[200,400,1.3,.5]}}
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'a.tendies';s.export_v2(self.p,p,True)
   with zipfile.ZipFile(p) as z:self.assertIsNone(z.testzip());self.assertTrue(any(b'CAKeyframeAnimation' in z.read(n) for n in z.namelist() if n.endswith('main.caml')))
 def test_hidden_rotation(self):
  self.layer['rotation']=90; p=s.stable_project(self.p);self.assertAlmostEqual(p['layers'][0]['w'],self.layer['h']);self.layer['hidden']=True;self.assertEqual(s.stable_project(self.p)['layers'],[])
if __name__=='__main__':unittest.main()
