import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from PyQt6.QtWidgets import QApplication
import studio
import engine as E
import effects as F
import professional as P
import motion as M
from canvas_fx import CanvasTextures,Surfaces
from tests.test_motion import scene


class CanvasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        im=Image.new('RGBA',(768,512))
        ImageDraw.Draw(im).ellipse((20,4,698,489),fill=(160,55,98,220))
        self.layer=E.make_layer(E.png(im),'test')
        self.layer.update(effects={'brightness':1.3,'contrast':.85,'glow':4,'feather':2},
                          effect_keys={'blur':{'1.0':5}},
                          mask=[[0.,0.],[.6,0.],[.9,1.],[.1,1.]])
        self.fx=CanvasTextures()
        self.addCleanup(self.fx.close)

    def test_idle_matches_full_resolution(self):
        l=self.layer
        before=copy.deepcopy(l)
        expected=E.decode(P.frame_image(l,.6,1))
        with patch.object(E,'png',side_effect=AssertionError('PNG encoding in paint')):
            self.fx.interactive=True
            proxy=self.fx.image(l,.6,1,800)
            self.assertEqual(proxy.size,(384,256))
            self.fx.interactive=False
            result=self.fx.image(l,.6,1,800)
        self.assertEqual(result.tobytes(),expected.tobytes())
        self.assertEqual(l,before)

    def test_cache_invalidates_each_input(self):
        l=self.layer
        cache=Surfaces(2*1024**2)
        def paint():
            pix=self.fx.image(l,.8,1,256,cache=cache)
            self.assertLessEqual(cache.cost,cache.budget)
            return pix.cacheKey()
        key=paint()
        self.assertEqual(key,paint())
        for change in (lambda:l['mask'].pop(),lambda:l['effects'].update(glow=8),
                       lambda:l.pop('effect_keys'),lambda:l['effects'].update(invert=True)):
            change()
            following=paint()
            self.assertNotEqual(key,following)
            key=following
        for i in range(18):
            l['effects']['blur']=i
            paint()
        self.assertLess(len(cache),18)
        cache.clear()
        self.assertEqual(cache.cost,0)

    def test_motion_and_particles_without_png(self):
        l=self.layer
        p=scene()
        p['layers']=[l]
        l.update(motion={'pulse':.1},particles=dict(kind='Snow',count=15,seed=7,speed=120,size=3,playback='loop',period=1))
        with patch.object(E,'png',side_effect=AssertionError('PNG encoding in paint')):
            self.assertTrue(list(M.sprites(p,l,'Lock','Home',.3,.5,preview=self.fx)))

    def test_video_prefetch_and_reset(self):
        frames=[E.make_layer(E.png(Image.new('RGBA',(32,32),(i,3,7,255))),'frame')['image'] for i in range(10)]
        l=dict(self.layer,frames=frames,effects={},effect_keys={},mask=[])
        cache=Surfaces(1024**2)
        for i in range(10):
            pix=self.fx.image(l,i/10,1,128,data=frames[i],cache=cache,ahead=(i,1))
            self.assertEqual(pix.toImage().pixelColor(0,0).red(),i)
            self.assertLessEqual(len(self.fx.pending),4)
        self.fx.reset()
        self.assertFalse(self.fx.pending)
        self.assertEqual(self.fx.sources.cost,0)

    def test_cancel_effect_dialog_and_background_save(self):
        w=studio.Studio()
        w.auto.stop()
        w.restore(scene())
        w.layers.set_layer(0)
        before=copy.deepcopy(w.p)
        def cancel(dialog):
            dialog.values['blur'].setValue(8)
            self.assertEqual(w.canvas.effect_preview[1]['blur'],8)
            w.canvas.grab()
            return 0
        with patch.object(studio.EffectDialog,'exec',cancel):
            w.edit_effects()
        self.assertIsNone(w.canvas.effect_preview)
        self.assertEqual(w.p,before)
        with tempfile.TemporaryDirectory() as tmp, patch.object(studio,'data_dir',return_value=Path(tmp)):
            w.schedule_autosave()
            original=w.p['layers'][0]['name']
            w.p['layers'][0]['name']='changed'
            w._saving.result(timeout=5)
            w.check_autosave()
            self.assertEqual(studio.read_project(Path(tmp)/'autosave.xsibn')['layers'][0]['name'],original)
        w._save_pool.shutdown()
        w.deleteLater()
        self.app.processEvents()
