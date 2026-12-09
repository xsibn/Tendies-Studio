import unittest, tempfile, zipfile, copy
from pathlib import Path
import engine as E
class IOSStates(unittest.TestCase):
 def setUp(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(20,40),'red')),'test');E.normalize_rotation(l)
  l['poses']['Lock']=[100,200,.5,1,0];l['poses']['Home']=[-200,400,1.7,.8,0]
  self.p=dict(name='test',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l])
 def test_export_state_families(self):
  original=copy.deepcopy(self.p)
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'a.tendies';E.export_v2(self.p,out);l=E.import_layers(out)[0]
   for a,b in E.IOS_POSE_ALIAS.items():self.assertEqual(l['poses'][a],l['poses'][b])
   self.assertEqual(l['poses']['Home'][:2],[-200,400]);self.assertEqual(l['poses']['Lock'][:2],[100,200])
  self.assertEqual(original,self.p)
 def test_alias_keys(self):
  self.p['layers'][0]['keys']={'Lock>Home':{'0.5':[0,0,1,1,0]}}
  l=E.synchronize_ios_states(self.p)['layers'][0]
  self.assertEqual(l['keys']['Locked>Unlock'],l['keys']['Lock>Home']);self.assertNotIn('Lock>Locked',l['keys'])
 def test_manual(self):
  self.p['manual_ios_states']=True;self.assertEqual(E.synchronize_ios_states(self.p),self.p)
