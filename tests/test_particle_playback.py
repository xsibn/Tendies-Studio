import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
import effects as F
import engine as E
from export_options import prepare_video


class ParticlePlaybackTests(unittest.TestCase):
    def layer(self, mode):
        layer = E.make_layer(E.png(Image.new('RGBA',(12,12),'cyan')), mode)
        layer['particles'] = dict(kind='Snow', count=12, seed=7, speed=120,
                                  size=3, playback=mode, period=1)
        return layer

    def test_loop_boundary_and_gesture_endpoints(self):
        loop = self.layer('loop')
        self.assertEqual(F.particle_image(loop,0), F.particle_image(loop,1))
        self.assertNotEqual(F.particle_frame(loop,0), F.particle_frame(loop,3))
        self.assertEqual(F.particle_index(loop,1,1), 0)
        gesture = self.layer('gesture')
        last = len(F.particle_frames(gesture)) - 1
        self.assertEqual(F.particle_index(gesture,100,0), 0)
        self.assertEqual(F.particle_index(gesture,100,1), last)
        self.assertNotEqual(F.particle_frame(gesture,0), F.particle_frame(gesture,last))

    def test_mixed_particle_export_uses_per_layer_playback(self):
        loop = self.layer('loop')
        gesture = self.layer('gesture')
        project = dict(name='Particles',bg='#12101a',duration=.8,damping=50,
                       stiffness=300,layers=[loop,gesture])
        staged = prepare_video(copy.deepcopy(project),8,.25)
        self.assertNotIn('frames', loop)
        self.assertEqual([len(layer['frames']) for layer in staged['layers']], [8,8])
        with TemporaryDirectory() as folder, patch.object(E,'ID_DB',Path(folder)/'ids.sqlite3'):
            path = Path(folder)/'particles.tendies'
            E.export_video(staged,path,autoreverse=True)
            with ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                caml = next(n for n in archive.namelist() if '_Background-' in n and n.endswith('/main.caml'))
                tree = E.ET.fromstring(archive.read(caml))
                layers = {layer.get('id'):layer for layer in tree.iter(E.tag('CALayer'))}
                continuous = layers[loop['id']]
                linked = layers[gesture['id']]
                self.assertNotIn('timeOffset',continuous.attrib)
                animation = next(continuous.iter(E.tag('animation')))
                self.assertEqual(animation.get('repeatCount'),'inf')
                self.assertEqual(len(animation.find(E.tag('values'))),8)
                self.assertEqual(linked.get('speed'),'0')
                self.assertIn('timeOffset',linked.attrib)
