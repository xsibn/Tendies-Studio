import unittest
from PIL import Image
from automask import apply_mask,valid
from pathlib import Path
class AutoMaskTests(unittest.TestCase):
 def test_alpha_and_size(self):
  im=Image.new('RGBA',(3,2),(20,30,40,128))
  out=apply_mask(im,Image.new('L',(1,1),128))
  self.assertEqual(out.size,im.size)
  self.assertEqual(out.getpixel((0,0)),(20,30,40,64))
 def test_missing_model(self):
  self.assertFalse(valid(Path('nonexistent-test-model.onnx')))
 def test_packaging(self):
  for name in ('build-exe.cmd','build-installer.cmd'):
   s=Path(name).read_text();self.assertIn('automask.py',s);self.assertIn('--add-data "models;models"',s)
  self.assertIn('automask.py',Path('install.sh').read_text())
