import unittest, tempfile, zipfile
from pathlib import Path
from PIL import Image
import engine as E
from motion_curve import ease
class CurveTests(unittest.TestCase):
 def test_linear(self):
  for t in (0,.1,.25,.5,.75,1):self.assertAlmostEqual(ease(t,[0,0,1,1]),t,places=6)
 def test_ease(self):
  self.assertLess(ease(.5,[.42,0,1,1]),.5);self.assertGreater(ease(.5,[0,0,.58,1]),.5)
 def test_pose_export(self):
  l=E.make_layer(E.png(Image.new('RGBA',(10,10),'red')),'curve');l['ease']='bezier';l['bezier']=[.42,0,1,1];l['poses']['Lock'][0]=0;l['poses']['Home'][0]=100
  self.assertLess(E.pose_at(l,'Lock','Home',.5)[0],50)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.tendies';E.export_v2(dict(name='curve',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l]),p,True)
   with zipfile.ZipFile(p) as z:self.assertTrue(any(b'CAKeyframeAnimation' in z.read(n) for n in z.namelist() if n.endswith('main.caml')))
