import math
import tempfile
import unittest
import zipfile
from pathlib import Path
import engine as E
import layer_groups as LG
from export_options import prepare_video


class SwipeRotationTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out=Path(folder.name)/'test.tendies'
        self.l=E.make_layer(E.png(E.Image.new('RGBA',(24,36),'red')),'card')
        E.normalize_rotation(self.l)
        self.l['poses']['Home'][4]=63
        self.p=dict(name='Swipe',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[self.l])

    def plane(self):
        with zipfile.ZipFile(self.out) as z:
            self.assertIsNone(z.testzip())
            name=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'))
            root=E.ET.fromstring(z.read(name)).find(E.tag('CALayer'))
        self.assertEqual(root.get('id'),'__capRootLayer__')
        ids={e.get('id') for e in root.iter(E.tag('CALayer'))}
        for e in root.iter():
            if e.get('targetId'):self.assertIn(e.get('targetId'),ids)
        return root

    def test_native_video_and_time_offset(self):
        self.l.update(frames=[self.l['image']]*3,video_fps=12,anchor=[.25,.4])
        for state,reverse in [(True,False),(False,False),(False,True)]:
            E.export_video(self.p,self.out,state_driven=state,autoreverse=reverse)
            root=self.plane()
            texture=next(x for x in root.iter(E.tag('animation')) if x.get('keyPath')=='contents')
            self.assertEqual(len(texture.find(E.tag('values'))),4 if reverse else 3)
            tracks=[x for x in root.iter(E.tag('LKStateTransitionElement')) if x.get('key')=='timeOffset']
            self.assertEqual(len(tracks),2 if state else 0)
            layer=E.import_layers(self.out)[0]
            self.assertAlmostEqual(layer['poses']['Home'][4],63)
            self.assertAlmostEqual(layer['poses']['Home'][0],self.l['poses']['Home'][0])

    def test_group_and_advanced(self):
        self.l['poses']['Home'][4]=0
        self.l['folder_id']='g'
        group={}
        LG.initialize(group,[self.l])
        group['poses']['Home'][4]=-22
        self.p['layer_folders']={'g':group}
        for advanced in [False,True]:
            E.export_v2(LG.bake(self.p,endpoints_only=not advanced),self.out,advanced)
            self.plane()
            self.assertAlmostEqual(E.import_layers(self.out)[0]['poses']['Home'][4],-22)

    def test_particles(self):
        for playback in ('loop','gesture'):
            self.l['particles']=dict(kind='Snow',count=4,seed=7,speed=120,size=3,playback=playback,period=1)
            E.export_video(prepare_video(E.copy.deepcopy(self.p),8,.25),self.out)
            root=self.plane()
            self.assertEqual(any(e.get('keyPath')=='timeOffset' for e in root.iter(E.tag('LKStateSetValue'))),playback=='gesture')

    def test_opt_out(self):
        E.export_v2(self.p,self.out,nested_rotation=False)
        with zipfile.ZipFile(self.out) as z:
            name=next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'))
            root=E.ET.fromstring(z.read(name)).find(E.tag('CALayer'))
            self.assertEqual(root.find(E.tag('sublayers'))[0].get('id'),self.l['id'])
