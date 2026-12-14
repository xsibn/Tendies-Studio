from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
import engine as E
from image_motion import spin_angle


class ImageMotionTests(unittest.TestCase):
    def test_signed_rotation_wraps_without_a_timeline(self):
        image = E.make_layer(E.png(Image.new('RGBA',(8,16),'cyan')),'Fan')
        image['spin_rpm'] = 30
        self.assertEqual(spin_angle(image,.5),270)
        self.assertEqual(spin_angle(image,2),0)
        image['spin_rpm'] = -30
        self.assertEqual(spin_angle(image,.5),90)

    def test_native_image_spin_and_state_video_can_coexist(self):
        image = E.make_layer(E.png(Image.new('RGBA',(8,16),'cyan')),'Fan')
        image['spin_rpm'] = 30
        video = E.make_layer(E.png(Image.new('RGBA',(8,8),'red')),'Video')
        video.update(frames=[video['image']]*2,video_fps=12)
        project = dict(name='Motion',bg='#12101a',duration=.8,damping=50,
                       stiffness=300,layers=[image,video])
        with TemporaryDirectory() as folder, patch.object(E,'ID_DB',Path(folder)/'ids.sqlite3'):
            for animated_video in (False,True):
                with self.subTest(animated_video=animated_video):
                    path = Path(folder)/'spin.tendies'
                    if animated_video:
                        E.export_video(project,path,state_driven=True)
                    else:
                        E.export_v2(project,path)
                    with ZipFile(path) as archive:
                        name = next(n for n in archive.namelist() if '_Background-' in n and n.endswith('/main.caml'))
                        root = E.ET.fromstring(archive.read(name))
                        layers = {l.get('name'):l for l in root.iter(E.tag('CALayer'))}
                        rotation = next(layers['Fan'].iter(E.tag('animation')))
                        self.assertEqual(rotation.get('keyPath'),'transform.rotation.z')
                        self.assertEqual(rotation.get('duration'),'2.0')
                        self.assertEqual(rotation.get('repeatCount'),'inf')
                        self.assertEqual(rotation.get('additive'),'1')
                        self.assertNotIn('speed',layers['Fan'].attrib)
                        self.assertEqual('timeOffset' in layers['Video'].attrib,animated_video)
