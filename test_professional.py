import unittest,tempfile,shutil,zipfile
from pathlib import Path
from PIL import Image
import engine as E
import professional as P
class ProTests(unittest.TestCase):
 def setUp(self):
  self.l=E.make_layer(E.png(Image.new('RGBA',(40,80),'red')),'test');E.normalize_rotation(self.l);self.p=dict(name='test',bg='#12101a',duration=.1,damping=50,stiffness=300,layers=[self.l]);self.l['poses']['Home'][0]=300
 def test_curves(self):
  self.l['curves']={'x':[.42,0,1,1],'scale':[0,0,.58,1]};x,y,z,o,r=E.pose_at(self.l,'Lock','Home',.5);self.assertLess(x,247.5);self.assertGreater(z,1.5)
 def test_effects(self):
  self.l['effect_keys']={'brightness':{'0.5':2}};self.assertEqual(P.effects_at(self.l,.25)['brightness'],1.5)
 def test_frame(self):
  self.assertEqual(P.render_frame(self.p,0,resolution=(78,168)).getpixel((39,84)),(255,0,0))
 def test_camera(self):
  self.p['camera']={'x':20};self.assertEqual(P.camera_pose(self.p,self.l,[195,422,1,1,0],1)[0],175)
 def test_sequence(self):
  p=P.frame_project(self.p);self.assertEqual(len(p['layers']),2)
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'a.tendies';E.export_v2(p,f,True)
   with zipfile.ZipFile(f) as z:self.assertIsNone(z.testzip())
 @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg unavailable')
 def test_mp4(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'a.mp4';P.export_mp4(self.p,f,shutil.which('ffmpeg'),fps=12,half=True);self.assertGreater(f.stat().st_size,100)
