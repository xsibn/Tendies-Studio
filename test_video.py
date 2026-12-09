import unittest,tempfile,shutil,base64,io
from pathlib import Path
from PIL import Image
from video_edit import clip_frames,write_mp4
class VideoTest(unittest.TestCase):
 def test_trim_reverse(self):
  self.assertEqual(clip_frames(['a','b','c','d'],1,4,True),['d','c','b'])
  with self.assertRaises(ValueError):clip_frames(['a'],0,0)
 @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg unavailable')
 def test_mp4(self):
  frames=[]
  for color in ('red','blue'):
   b=io.BytesIO();Image.new('RGB',(33,41),color).save(b,format='PNG');frames.append(base64.b64encode(b.getvalue()).decode())
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'clip.mp4';write_mp4(shutil.which('ffmpeg'),frames,12,p);self.assertGreater(p.stat().st_size,100)
