import base64, tempfile, subprocess, shutil, unittest, zipfile
from pathlib import Path
import engine as E, resources as R

class VideoQualityTests(unittest.TestCase):
 @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg unavailable')
 def test_actual_ffmpeg_sampling(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'source.mkv';ff=shutil.which('ffmpeg')
   subprocess.run([ff,'-v','error','-f','lavfi','-i','testsrc2=size=128x72:rate=60','-t','1','-c:v','ffv1',str(f)],check=True)
   for fps in (12,24,30,60):
    frames=R.extract_video(f,ff,fps,(100,100),1)
    self.assertEqual(len(frames),fps)
    self.assertEqual(E.decode(frames[0]).size,(100,56))
   frames=R.extract_video(f,ff,60,(720,1560),1)
   self.assertEqual(E.decode(frames[0]).size,(128,72))
   self.assertGreater(len(set(frames)),30)
 @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg unavailable')
 def test_alpha_extraction(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'transparent.mov';ff=shutil.which('ffmpeg')
   subprocess.run([ff,'-v','error','-f','lavfi','-i','color=red@0.5:size=32x32:rate=30,format=rgba','-t','0.2','-c:v','qtrle','-threads','1',str(f)],check=True)
   frames=R.extract_video(f,ff,30,(64,64),.2)
   self.assertEqual(len(frames),6);self.assertAlmostEqual(E.decode(frames[0]).getpixel((0,0))[3],127,delta=2)
 def test_budget_and_high_fps_export(self):
  frame=base64.b64encode(E.png(E.Image.new('RGBA',(8,8),'red'))).decode()
  self.assertEqual(E.video_budget([{'frames':[frame]*180}])[0],180)
  with self.assertRaises(ValueError):E.video_budget([{'frames':[frame]*601}])
  with self.assertRaises(ValueError):E.video_budget([{'frames':[frame]*500},{'frames':[frame]*401}])
  l=E.make_layer(base64.b64decode(frame),'video');l['frames']=[frame]*180;l['video_fps']=60
  p=dict(name='HQ test',bg='#12101a',duration=3,damping=50,stiffness=300,layers=[l])
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'test.tendies';E.export_video(p,f,state_driven=True)
   with zipfile.ZipFile(f) as z:
    self.assertIsNone(z.testzip());n=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'));r=E.ET.fromstring(z.read(n));a=next(a for a in r.iter(E.tag('animation')) if a.get('keyPath')=='contents');self.assertEqual(len(a.find(E.tag('values'))),180);self.assertEqual(float(a.get('duration')),3)
