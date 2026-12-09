import unittest,tempfile,json,copy
from pathlib import Path
import resources as R
import engine as E
class Resources(unittest.TestCase):
 def test_batch_and_embed(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.png';p.write_bytes(E.png(E.Image.new('RGBA',(20,40),'red')));(Path(d)/'ignore.txt').write_text('x')
   self.assertEqual(R.collect([d,p]),[p]);a=R.load(p);p.unlink();a=json.loads(json.dumps(a));l=R.instantiate(a,(390,844));m=R.instantiate(a,(390,844));self.assertNotEqual(l['id'],m['id']);self.assertEqual(l['asset_id'],a['id']);self.assertEqual(l['image'],m['image'])
 def test_live_sync(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(20,40),'red')),'a');E.normalize_rotation(l);p={'layers':[l]};l['poses']['Lock'][0]=123;keys={'0.5':[1,2,1,1,45]};l['keys']={'Lock>Home':keys};E.sync_ios_inplace(p);self.assertEqual(l['poses']['Sleep'][0],123);self.assertIs(l['keys']['Lock>Home'],keys);keys['0.6']=keys.pop('0.5');E.sync_ios_inplace(p);self.assertIn('0.6',l['keys']['Locked>Unlock']);self.assertIsNot(l['poses']['Lock'],l['poses']['Sleep'])
 def test_manual(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(20,40),'red')),'a');p={'layers':[l],'manual_ios_states':True};l['poses']['Locked'][0]=14;before=copy.deepcopy(p);E.sync_ios_inplace(p);self.assertEqual(p,before)
