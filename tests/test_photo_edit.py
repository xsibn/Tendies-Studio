import unittest, base64, tempfile, zipfile
from pathlib import Path
from PIL import Image
import engine as E
import photo_edit as P
class PhotoTests(unittest.TestCase):
 def layer(self):return E.make_layer(E.png(Image.new('RGBA',(100,80),(120,80,40,128))),'photo')
 def test_rounding_preserves_alpha_dimensions(self):
  l=self.layer();src=l['image'];poses=l['poses'].copy();P.apply(l,src,dict(P.DEFAULTS,radius=25,brightness=20));im=E.decode(l['image']);self.assertEqual(im.size,(100,80));self.assertEqual(im.getpixel((0,0))[3],0);self.assertEqual(im.getpixel((50,40))[3],128);self.assertEqual(l['poses'],poses);self.assertGreater(im.getpixel((50,40))[0],120)
 def test_reopen_and_reset(self):
  l=self.layer();src=l['image'];s=dict(P.DEFAULTS,temperature=20);P.apply(l,src,s);once=l['image'];src2,s2=P.source_for(l);self.assertEqual(src2,src);P.apply(l,src2,s2);self.assertEqual(l['image'],once);P.apply(l,src2,P.DEFAULTS);self.assertEqual(l['image'],src);self.assertNotIn('photo_source',l)
 def test_external_change_not_overwritten(self):
  l=self.layer();P.apply(l,l['image'],dict(P.DEFAULTS,radius=25));l['image']=base64.b64encode(E.png(Image.new('RGBA',(100,80),'blue'))).decode();self.assertEqual(P.source_for(l),(l['image'],P.DEFAULTS))
 def test_export_rounded_texture(self):
  l=self.layer();P.apply(l,l['image'],dict(P.DEFAULTS,radius=25));p=dict(name='photo',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l]);
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'photo.tendies';E.export_v2(p,f)
   with zipfile.ZipFile(f) as z:self.assertTrue(any(z.read(n)==base64.b64decode(l['image']) for n in z.namelist() if n.endswith('.png')))
