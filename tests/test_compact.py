"""Recompose exported CAML layers at texture resolution to catch crop and Y errors."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import io
import tempfile
import zipfile

from PIL import Image
import engine as E
import motion as M
import devices as D
from job_control import JobControl, JobCancelled
from tests.test_motion import scene


def frames(path, group, size, screen, count):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        name = next(n for n in z.namelist() if group+'-' in n and n.endswith('/main.caml'))
        prefix = name.rsplit('/',1)[0]+'/'
        tree = E.ET.fromstring(z.read(name))
        layers = tree.find(E.tag('CALayer')).find(E.tag('sublayers'))
        for i in range(count):
            out = Image.new('RGBA',size)
            for layer in layers:
                contents = layer.find(E.tag('contents'))
                if contents is None:
                    continue
                animation = layer.find('.//'+E.tag('values'))
                if animation is None:
                    src = contents.find(E.tag('CGImage')).get('src')
                else:
                    assert len(animation) == count
                    src = animation[i].get('src')
                im = Image.open(io.BytesIO(z.read(prefix+src))).convert('RGBA')
                x,y = map(float,layer.get('position').split())
                w,h = map(float,layer.get('bounds').split()[-2:])
                assert abs(w*size[0]/screen[0]-im.width)<.001
                assert abs(h*size[1]/screen[1]-im.height)<.001
                left = x*size[0]/screen[0]-im.width/2
                top = (1-y/screen[1])*size[1]-im.height/2
                out.alpha_composite(im,(round(left),round(top)))
            yield out


class CompactTests(TestCase):
    def test_pixel_match(self):
        p = scene()
        base = E.make_layer(E.png(Image.new('RGBA',(60,120),'#332157')),'base')
        base.update(w=420,h=900,poses={s:[195,422,1,1,0] for s in E.STATES})
        p['layers'].insert(0,base)
        l = scene()['layers'][0]
        l.update(group='Floating',motion=dict(float=.5,pulse=.6),w=76,h=88)
        for v in l['poses'].values():
            v[1] = 738
        p['layers'].append(l)
        with tempfile.TemporaryDirectory() as d:
            for loop in (False,True):
                files = [Path(d)/f'{v}.tendies' for v in (0,1)]
                for compact,path in enumerate(files):
                    M.export_motion(p,path,8,.25,lambda:None,lambda *a:None,loop,compact)
                size,groups,count,_,_ = M.plan(p,8,.25)
                for group in groups:
                    pair = [frames(f,group,size,D.size(p),count-int(loop)) for f in files]
                    for old,new in zip(*pair,strict=True):
                        self.assertTrue(old.tobytes() == new.tobytes())

    def test_static_and_repeated_frames(self):
        p = scene()
        l = p['layers'][0]
        l['poses']['Home'] = l['poses']['Lock'][:]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'a.tendies'
            M.export_motion(p,f,8,.25,lambda:None,lambda *a:None)
            with zipfile.ZipFile(f) as z:
                self.assertFalse(any('video_' in n for n in z.namelist()))
            l['frames'] = [l['image']]*8
            E.export_video(p,f,state_driven=True)
            with zipfile.ZipFile(f) as z:
                self.assertEqual(len([n for n in z.namelist() if '/assets/video_' in n]),1)
                name = next(n for n in z.namelist() if 'Background-' in n and n.endswith('/main.caml'))
                tree = E.ET.fromstring(z.read(name))
                self.assertEqual(len(tree.find('.//'+E.tag('values'))),8)

    def test_cancel_cleanup(self):
        p = scene()
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)/'wall.tendies'
            dest.write_bytes(b'previous')
            control = JobControl()
            with patch('tempfile.tempdir',directory):
                with self.assertRaises(JobCancelled):
                    control.export(dest,lambda f:M.export_motion(p,f,8,.25,control.check,
                        lambda *args:control.cancel()))
            self.assertEqual(list(Path(directory).iterdir()),[dest])
            self.assertEqual(dest.read_bytes(),b'previous')

