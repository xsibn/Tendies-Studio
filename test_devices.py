import unittest,tempfile,zipfile,plistlib
from pathlib import Path
import engine as E
import devices as D
class DeviceTests(unittest.TestCase):
 def test_all_presets(self):
  for name,(w,h,pw,ph,scale) in D.PRESETS.items():
   with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
    l=E.make_layer(E.png(E.Image.new('RGBA',(100,200),'purple')),'test',(w,h))
    p=dict(name='test',device=name,bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l]);out=Path(d)/'a.tendies';E.export_v2(p,out)
    with zipfile.ZipFile(out) as z:
     self.assertIsNone(z.testzip());n=next(n for n in z.namelist() if n.endswith('Wallpaper.plist'));info=plistlib.loads(z.read(n));self.assertEqual(info['logicalScreenClass'],f'{w}w-{h}h@{scale}x~iphone')
     for n in z.namelist():
      if n.endswith('/main.caml'):self.assertEqual(E.ET.fromstring(z.read(n)).find(E.tag('CALayer')).get('bounds'),f'0 0 {w} {h}')
    self.assertEqual(D.size({'device':E.import_device(out)}),(w,h));self.assertEqual(l['poses']['Lock'][:2],[w/2,h/2])
 def test_resize(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(100,200),'purple')),'test');l['keys']={'Lock>Home':{'0.5':[195,422,1,1]}};p={'layers':[l]};name='iPhone 16 Pro Max / 17 Pro Max';D.change(p,name);self.assertEqual(l['keys']['Lock>Home']['0.5'][:2],[220,478]);self.assertEqual(l['poses']['Lock'][:2],[220,478])
