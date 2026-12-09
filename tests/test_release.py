import unittest
from pathlib import Path
from PIL import Image
import localization as L
import zipfile
from project_paths import ASSETS, ROOT
class ReleaseTests(unittest.TestCase):
 def test_icon_sizes(self):
  with Image.open(ASSETS/'icon.ico') as im:
   self.assertTrue({(16,16),(32,32),(48,48),(256,256)}.issubset(im.ico.sizes()))
 def test_language(self):
  old=L.LANGUAGE
  try:
   L.LANGUAGE='en';self.assertEqual(L.tr('Сохранить'),'Save');self.assertEqual(L.tr('Начало | 0'),'Start | 0')
   L.LANGUAGE='ru';self.assertEqual(L.tr('Сохранить'),'Сохранить')
  finally:L.LANGUAGE=old
 def test_build_configuration(self):
  for name in ('build-exe.cmd','build-installer.cmd'):
   s=(ROOT/'scripts'/name).read_text();self.assertIn('Tendies-Studio.spec',s);self.assertIn('collect_notices.py',s)
  spec=(ROOT/'scripts'/'Tendies-Studio.spec').read_text()
  self.assertIn('assets/icon.ico', spec);self.assertIn("collect_all('imageio_ffmpeg')", spec)
  s=(ROOT/'scripts'/'setup.iss').read_text();self.assertIn('AppPublisher=XSIBN',s);self.assertIn(r'SetupIconFile=..\assets\icon.ico',s)
 def test_template_placeholder(self):
  import io
  with zipfile.ZipFile(ASSETS/'template.tendies') as z:
   for n in z.namelist():
    if '/assets/' in n and n.endswith('.png'):
     self.assertEqual(Image.open(io.BytesIO(z.read(n))).size,(1,1))
