import base64
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
import engine as E
import motion as M
import effects as F
import texture_png
from tests.test_motion import scene


class LosslessExportTests(unittest.TestCase):
    def test_texture_encoding(self):
        for color in ('#876fa9',(77,99,66,0),(0,0,0,0),(40,22,10,110)):
            image=Image.new('RGBA',(193,169),color)
            ImageDraw.Draw(image).ellipse((39,38,96,98),fill=(191,78,33,255))
            for encoded in (texture_png.encode(image),texture_png._unfiltered(image)):
                with Image.open(io.BytesIO(encoded)) as decoded:
                    self.assertEqual(image.tobytes(),decoded.convert('RGBA').tobytes())

    def test_full_frame_streams(self):
        p=scene()
        with tempfile.TemporaryDirectory() as folder, patch.object(M,'bake',side_effect=AssertionError):
            target=Path(folder)/'full.tendies'
            M.export_motion(p,target,8,.25,lambda:None,lambda *a:None,compact=False)
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                self.assertTrue(any('/assets/video_' in n for n in z.namelist()))

    def test_effect_track_roundtrip(self):
        p=scene()
        layer=p['layers'][0]
        layer.update(effects={'brightness':.75},frames=[layer['image']]*8,video_fps=20)
        expected=E.decode(F.layer_image(layer)).tobytes()
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'clip.tendies'
            E.export_video(p,target,state_driven=True)
            with zipfile.ZipFile(target) as z:
                names=[n for n in z.namelist() if '/assets/video_' in n]
                self.assertEqual(len(names),1)
                self.assertEqual(Image.open(io.BytesIO(z.read(names[0]))).convert('RGBA').tobytes(),expected)

    def test_bounded_decode(self):
        for i in range(10):
            data=base64.b64encode(E.png(Image.new('RGBA',(720,900),(i,44,55,255))))
            self.assertEqual(E.decode(data).getpixel((0,0))[0],i)
            self.assertLessEqual(E._decode_cost,E._DECODE_LIMIT)
        self.assertLessEqual(len(E._decoded),4)
