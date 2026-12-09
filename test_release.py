import unittest
from pathlib import Path
from PIL import Image
import localization as L
import zipfile
class ReleaseTests(unittest.TestCase):
 def test_icon_sizes(self):
  with Image.open('icon.ico') as im:
   self.assertTrue({(16,16),(32,32),(48,48),(256,256)}.issubset(im.ico.sizes()))
 def test_language(self):
  old=L.LANGUAGE
  try:
   L.LANGUAGE='en';self.assertEqual(L.tr('Сохранить'),'Save');self.assertEqual(L.tr('Начало | 0'),'Start | 0')
   L.LANGUAGE='ru';self.assertEqual(L.tr('Сохранить'),'Сохранить')
  finally:L.LANGUAGE=old
 def test_build_configuration(self):
  for name in ('build-exe.cmd','build-installer.cmd'):
   s=Path(name).read_text();self.assertIn('--icon icon.ico',s);self.assertIn('--collect-all imageio_ffmpeg',s);self.assertIn('collect_notices.py',s)
  s=Path('setup.iss').read_text();self.assertIn('AppPublisher=XSIBN',s);self.assertIn('SetupIconFile=icon.ico',s)
 def test_template_placeholder(self):
  import io
  with zipfile.ZipFile('template.tendies') as z:
   for n in z.namelist():
    if '/assets/' in n and n.endswith('.png'):
     self.assertEqual(Image.open(io.BytesIO(z.read(n))).size,(1,1))
