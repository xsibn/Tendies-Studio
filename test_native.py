import unittest,tempfile,zipfile,copy
from pathlib import Path
import engine as E
class NativeTests(unittest.TestCase):
 def test_native_structure_and_roundtrip(self):
  l=E.make_layer(E.png(E.Image.new('RGBA',(40,80),'red')),'test'); E.normalize_rotation(l)
  l['poses']['Lock']=[100,200,.5,1,0];l['poses']['Home']=[-200,400,1.7,.8,90];l['keys']={'Lock>Home':{'0.5':[0,0,1,1,45]}};l['curves']={'x':[0,0,1,1]}
  p=dict(name='test',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[l],manual_ios_states=True);original=copy.deepcopy(p)
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'a.tendies';E.export_v2(p,f)
   with zipfile.ZipFile(f) as z:
    for n in z.namelist():
     if not n.endswith('main.caml'):continue
     r=E.ET.fromstring(z.read(n)).find(E.tag('CALayer'));self.assertEqual([x.get('name') for x in r.find(E.tag('states'))],['Locked','Unlock','Sleep']);self.assertEqual(len(r.find(E.tag('stateTransitions'))),6);self.assertFalse(any(r.iter(E.tag('animation'))))
     if 'Background-' in n:self.assertEqual(r.find(E.tag('sublayers'))[0].get('position'),'-200 400')
   q=E.import_layers(f)[0];self.assertEqual(q['poses']['Lock'][:2],[100,200]);self.assertEqual(q['poses']['Home'][:2],[-200,400]);self.assertAlmostEqual(q['poses']['Home'][4],90)
  self.assertEqual(p,original)
