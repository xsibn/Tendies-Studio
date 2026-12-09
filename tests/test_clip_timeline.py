import unittest
from video_edit import ClipTimeline
class ClipTimelineTests(unittest.TestCase):
 def test_split_delete(self):
  m=ClipTimeline(10);m.split(0,3);m.split(1,4);m.delete(1);self.assertEqual(m.indices(),[0,1,2,7,8,9]);self.assertEqual(m.locate(3),(1,0))
 def test_trim_reorder_history(self):
  m=ClipTimeline(8);m.split(0,4);m.trim(0,1,3);m.move(0,1);self.assertEqual(m.indices(),[4,5,6,7,1,2]);m.undo();self.assertEqual(m.indices(),[1,2,4,5,6,7]);m.redo();self.assertEqual(m.indices(),[4,5,6,7,1,2])
 def test_invalid_and_empty(self):
  m=ClipTimeline(1);m.delete(0);m.split(0,0);self.assertEqual(m.indices(),[0]);self.assertRaises(ValueError,m.trim,0,0,2)
 def test_export_edited_order(self):
  import engine as E, base64, tempfile, zipfile
  from pathlib import Path
  frames=[base64.b64encode(E.png(E.Image.new('RGBA',(8,8),(i*25,0,0,128)))).decode() for i in range(8)]
  m=ClipTimeline(8);m.split(0,3);m.delete(0);ids=m.indices()[::-1];f=[frames[i] for i in ids];l=E.make_layer(base64.b64decode(f[0]),'Edited');l.update(frames=f,video_fps=30)
  p=dict(name='Edited',bg='#12101a',duration=len(f)/30,damping=50,stiffness=300,layers=[l])
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'edit.tendies';E.export_video(p,path,state_driven=True)
   with zipfile.ZipFile(path) as z:
    n=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'));r=E.ET.fromstring(z.read(n));a=next(a for a in r.iter(E.tag('animation')) if a.get('keyPath')=='contents');refs=[x.get('src') for x in a.find(E.tag('values'))];self.assertEqual(len(refs),5);self.assertEqual([E.decode(base64.b64encode(z.read(n.rsplit('/',1)[0]+'/'+x)).decode()).getpixel((0,0))[0] for x in refs],[i*25 for i in ids]);self.assertAlmostEqual(float(a.get('duration')),5/30)
