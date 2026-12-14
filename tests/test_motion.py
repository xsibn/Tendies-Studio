import copy
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw
import engine as E
import motion as M
import professional as P
from motion_ui import CATEGORIES


def scene():
    im = Image.new("RGBA",(110,140))
    draw = ImageDraw.Draw(im)
    draw.ellipse((9,8,90,110),fill="#8653d9")
    draw.rectangle((46,42,99,131),fill="#23cdac")
    l = E.make_layer(E.png(im),"Motion")
    l.update(w=200,h=240,poses={s:[170,410,1,1,0] for s in E.STATES})
    l['poses']['Home'][0] = 270
    return dict(name="Motion test",duration=.4,bg="#111122",layers=[l],damping=50,stiffness=300)


class MotionTests(unittest.TestCase):
    def test_all_effects_visible_and_repeatable(self):
        p = scene()
        l = p['layers'][0]
        def frame():
            return M.render(p,.38,'Lock','Home',(125,270)).tobytes()
        reference = frame()
        for _,fx in CATEGORIES:
            for key,_,_ in fx:
                with self.subTest(key=key):
                    l['motion'] = {key:1}
                    value = frame()
                    self.assertNotEqual(reference,value)
                    self.assertEqual(value,frame())

    def test_roundtrip(self):
        p = scene()
        p['layers'][0]['motion'] = {k:1 for _,fx in CATEGORIES for k,_,_ in fx}
        original = json.dumps(p)
        restored = json.loads(original)
        for t in (0,.125,.25,.5,.75,1):
            self.assertEqual(P.render_frame(restored,t,resolution=(95,202)).size,(95,202))
        self.assertEqual(original,json.dumps(restored))

    def test_path_delay_pingpong(self):
        p = scene()
        l = p['layers'][0]
        l['motion'] = dict(delay=.2,pingpong=1,path=[[0,0],[.1,.5],[.5,0]])
        for t,x,y in [(.2,170,410),(.4,209,832),(.6,365,410),(1,170,410)]:
            v = M.pose(p,l,'Lock','Home',t)
            self.assertAlmostEqual(v[0],x)
            self.assertAlmostEqual(v[1],y)

    def test_parent(self):
        p = scene()
        l = p['layers'][0]
        child = scene()['layers'][0]
        child['motion'] = dict(parent=l['id'])
        p['layers'].append(child)
        child['poses']['Home'] = [190,410,1,1,0]
        l['poses']['Home'] = [200,450,2,.5,90]
        self.assertEqual(M.pose(p,child,'Lock','Home',1),[200,490,2,.5,90])
        self.assertFalse(M.can_link(p,l,child))
        self.assertTrue(M.can_link(p,child,l))
        l['motion'] = dict(parent=child['id'])
        self.assertEqual(len(M.pose(p,l,'Lock','Home',.3)),5)

    def test_carousel_order(self):
        p = scene()
        p['layers'].extend(scene()['layers'])
        for i,l in enumerate(p['layers']):
            l['motion'] = dict(carousel=1,phase=i/2)
        self.assertEqual(M.ordered(p,'Background',0)[-1][0],0)
        self.assertEqual(M.ordered(p,'Background',.5)[-1][0],1)

    def test_timeoffset_depth(self):
        p = scene()
        front = scene()['layers'][0]
        front.update(group='Floating',motion=dict(tilt=1,noise=1))
        p['layers'].append(front)
        before = copy.deepcopy(p)
        log = []
        out = M.bake(p,8,.25,lambda:None,lambda *v:log.append(v))
        self.assertEqual(p,before)
        self.assertEqual(log[-1][1:],(10,10))
        self.assertEqual([l['group'] for l in out['layers']],['Background','Floating'])
        self.assertEqual(E.decode(out['layers'][1]['frames'][0]).getpixel((0,0))[3],0)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/'motion.tendies'
            E.export_video(out,target,state_driven=True)
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                for group in ('Background','Floating'):
                    name = next(n for n in z.namelist() if group+'-' in n and n.endswith('/main.caml'))
                    self.assertIn(b'timeOffset',z.read(name))

    def test_budget_and_cancel(self):
        p = scene()
        def stop():
            raise InterruptedError()
        with self.assertRaises(InterruptedError):
            M.bake(p,12,.5,stop,print)
        p['duration'] = 30
        with self.assertRaises(ValueError):
            M.bake(p,60,1,lambda:None,print)

