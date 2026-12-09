import unittest, base64, io
from PIL import Image
import engine as E
import effects as F
class EffectsTest(unittest.TestCase):
 def test_mask(self):
  l=E.make_layer(E.png(Image.new('RGBA',(100,100),'red')),'test');l['mask']=[[0,0],[.5,0],[.5,1],[0,1]];im=E.decode(F.layer_image(l));self.assertEqual(im.getpixel((90,50))[3],0);self.assertEqual(im.getpixel((10,50))[3],255)
 def test_particles(self):
  a=F.particles('Snow',30,42,120,3,0);self.assertEqual(a,F.particles('Snow',30,42,120,3,0));self.assertNotEqual(a,F.particles('Snow',30,42,120,3,1))
 def test_bake(self):
  l=E.make_layer(E.png(Image.new('RGBA',(100,100),'red')),'test');l['effects']={'brightness':.5};p={'layers':[l]};q=F.baked_project(p);self.assertNotEqual(q['layers'][0]['image'],l['image']);self.assertEqual(E.decode(q['layers'][0]['image']).getpixel((0,0)),(127,0,0,255))
