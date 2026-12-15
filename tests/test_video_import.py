import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import tempfile
import unittest
import subprocess
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
import studio
import resources as R
import engine as E
from video_import import VideoImport


@unittest.skipUnless(studio.ffmpeg_path(),'FFmpeg unavailable')
class ClipImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.ff=studio.ffmpeg_path()
        cls.folder=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.video=Path(cls.folder.name)/'two colors.mkv'
        subprocess.run([cls.ff,'-v','error','-f','lavfi','-i','color=red:s=64x48:r=24:d=12',
                        '-f','lavfi','-i','color=blue:s=64x48:r=24:d=2',
                        '-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0','-c:v','ffv1',str(cls.video)],check=True)

    def test_seek_past_ten_seconds(self):
        early,late=[R.load(self.video,self.ff,12,(64,48),.5,start=t) for t in (0,12.5)]
        self.assertNotEqual(early['id'],late['id'])
        self.assertEqual(len(late['frames']),6)
        self.assertGreater(E.decode(early['image']).getpixel((0,0))[0],240)
        self.assertGreater(E.decode(late['image']).getpixel((0,0))[2],240)
        with self.assertRaises(ValueError):
            R.extract_video(self.video,self.ff,start=-1)

    def test_preview_and_marks(self):
        dialog=VideoImport(None,self.video,self.ff,(1170,2532))
        self.addCleanup(dialog.reject)
        for _ in range(100):
            QTest.qWait(50)
            if dialog.sample:
                break
        self.assertEqual(dialog.sample[:2],(64,48))
        dialog.seek.setValue(12500)
        dialog.mark(True)
        dialog.seek.setValue(13750)
        dialog.mark(False)
        original=dialog.options()
        dialog.lossless.setChecked(False)
        self.assertEqual(dialog.options(),dict(original,lossless=False))
        dialog.lossless.setChecked(True)
        self.assertEqual(dialog.options(),dict(start=12.5,duration=1.25,box=(720,1560),fps=24,lossless=True))
        self.assertTrue(dialog.ok.isEnabled())

    def test_lossless(self):
        for mode in ('RGB','RGBA'):
            image=E.Image.new(mode,(120,85),'red')
            image.putpixel((1,1),(55,12,45,0) if mode=='RGBA' else (55,12,45))
            raw=E.png(image)
            result=R.compact_png(raw)
            self.assertLessEqual(len(result),len(raw))
            with R.Image.open(R.io.BytesIO(result)) as saved:
                self.assertEqual(saved.convert('RGBA').tobytes(),image.convert('RGBA').tobytes())

    def test_move_resize_crop(self):
        from PyQt6.QtCore import Qt,QPoint
        from video_crop import CropCanvas
        canvas=CropCanvas((1170,2532))
        canvas.resize(640,360)
        canvas.source=(1920,1080)
        canvas.enable(True)
        self.assertEqual(canvas.crop(),(710,0,499,1080))
        start=canvas.selection().center().toPoint()
        QTest.mousePress(canvas,Qt.MouseButton.LeftButton,pos=start)
        QTest.mouseMove(canvas,start+QPoint(100,0))
        QTest.mouseRelease(canvas,Qt.MouseButton.LeftButton,pos=start+QPoint(100,0))
        moved=canvas.crop()
        self.assertGreater(moved[0],710)
        corner=canvas.selection().bottomRight().toPoint()
        QTest.mousePress(canvas,Qt.MouseButton.LeftButton,pos=corner)
        QTest.mouseMove(canvas,corner-QPoint(40,100))
        QTest.mouseRelease(canvas,Qt.MouseButton.LeftButton,pos=corner-QPoint(40,100))
        x,y,w,h=canvas.crop()
        self.assertLess(h,1080)
        self.assertAlmostEqual(w/h,1170/2532,delta=.003)
        canvas.reset()
        self.assertEqual(canvas.crop(),(710,0,499,1080))
        canvas.enable(False)
        self.assertIsNone(canvas.crop())

    def test_crop_pixels(self):
        from PIL import Image
        f=Path(self.folder.name)/'grid.png'
        image=Image.new('RGBA',(120,80))
        image.putdata([(x,y,100,x+y) for y in range(80) for x in range(120)])
        image.save(f)
        movie=f.with_suffix('.mov')
        subprocess.run([self.ff,'-v','error','-loop','1','-i',str(f),'-t','0.3','-c:v','qtrle','-threads','1',str(movie)],check=True)
        frames=R.extract_video(movie,self.ff,12,(120,80),.1,crop=(13,5,31,67))
        self.assertEqual(E.decode(frames[0]).tobytes(),image.crop((13,5,44,72)).tobytes())
