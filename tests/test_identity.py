import tempfile, unittest, zipfile, plistlib
from pathlib import Path
from unittest.mock import patch
import engine as E

class IdentityTests(unittest.TestCase):
 def test_export_identity_and_paths(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(20,40),'red')),'test')
  p=dict(name='test',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l])
  ids=[];uuids=[]
  with tempfile.TemporaryDirectory() as d,patch.object(E,'ID_DB',Path(d)/'ids.sqlite3'):
   for i in range(2):
    out=Path(d)/f'{i}.tendies';E.export_v2(p,out)
    with zipfile.ZipFile(out) as z:
     names=z.namelist();get=lambda suffix:next(n for n in names if n.endswith(suffix))
     desc=get('provider.descriptor.identifier');n=int(z.read(desc));ids.append(n);uuids.append(desc.split('/')[1]);self.assertNotEqual(n,9592)
     wall=get('/Wallpaper.plist');w=plistlib.loads(z.read(wall));self.assertEqual(w['identifier'],n);a=w['assets']['lockAndHome']['default'];self.assertEqual(a['identifier'],n)
     for k in ('backgroundAnimationFileName','floatingAnimationFileNameKey'):self.assertIn(wall.rsplit('/',1)[0]+'/'+a[k]+'/main.caml',names)
     user=plistlib.loads(z.read(get('contents.userInfo')));self.assertEqual(user['wallpaperRepresentingIdentifier'],str(n));self.assertEqual(user['wallpaperRepresentingFileName'],wall.split('/')[-2]);self.assertIn(str(n)+'.DYNAMIC',plistlib.loads(z.read(get('suggestionMetadata.plist')))['$objects'])
     root=E.ET.fromstring(z.read(next(n for n in names if 'Background-' in n and n.endswith('/main.caml'))));keys={e.get('key') for e in root.iter(E.tag('LKStateTransitionElement'))};self.assertEqual(keys,set())
   self.assertNotEqual(*ids);self.assertNotEqual(*uuids)
 def test_persistent_allocation(self):
  with tempfile.TemporaryDirectory() as d,patch.object(E,'ID_DB',Path(d)/'ids.sqlite3'):
   self.assertEqual(len({E.fresh_wallpaper_id() for _ in range(20)}),20)
