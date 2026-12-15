import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess
import numpy as np
from PIL import Image
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
import studio
import resources
import automask
from video_mask_ui import VideoMaskDialog
from video_import import VideoImport
from video_tracking import follow


class TrackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_mask(self):
        frame=Image.new('RGBA',(60,40),(20,30,50,180))
        data=automask.encode_frame(frame)
        mask=Image.new('L',frame.size,0)
        mask.paste(255,(30,0,60,40))
        with patch.object(automask,'video_mask',return_value=(mask,None)):
            for strength,alpha in [(0,180),(50,89),(100,0)]:
                before,after=automask.mask_photo_frame(data,strength,0)
                self.assertEqual(before.tobytes(),frame.tobytes())
                self.assertAlmostEqual(after.getpixel((1,1))[3],alpha,delta=1)
                self.assertEqual(after.getpixel((45,1))[3],180)
            dlg=VideoMaskDialog(None,[data],dict(strength=100,feather=3),photo=True)
            self.addCleanup(dlg.reject)
            self.assertTrue(dlg.seek.isHidden())
            self.assertEqual(dlg.settings(),dict(strength=100,feather=3))
            for _ in range(60):
                QTest.qWait(20)
                if dlg.apply_button.isEnabled():break
            self.assertTrue(dlg.apply_button.isEnabled())
            self.assertGreater(dlg.preview[1].getpixel((29,1))[3],0)

    def test_plain_patch(self):
        with self.assertRaises(ValueError):
            follow(np.zeros((10,80,120)),(120,80),(30,0,40,80),(50,25),0)

    @unittest.skipUnless(studio.ffmpeg_path(),'FFmpeg unavailable')
    def test_track_import(self):
        ff=studio.ffmpeg_path()
        with tempfile.TemporaryDirectory() as folder:
            movie=Path(folder)/'move.mkv'
            frames=np.zeros((25,160,320),dtype=np.uint8)
            for i,frame in enumerate(frames):
                x=100+5*i
                frame[70:91,x-10:x+11]=255
            subprocess.run([ff,'-v','error','-f','rawvideo','-pix_fmt','gray','-s','320x160',
                            '-r','50','-i','-','-c:v','ffv1',str(movie)],input=frames.tobytes(),check=True)
            dlg=VideoImport(None,movie,ff,(1170,2532))
            self.addCleanup(dlg.reject)
            dlg.crop_toggle.setChecked(True)
            dlg.seek.setValue(0)
            for _ in range(100):
                QTest.qWait(30)
                if dlg.sample:break
            dlg.seek.setValue(240)
            for _ in range(100):
                QTest.qWait(30)
                if dlg.sample:break
            self.assertTrue(dlg.follow.isEnabled())
            dlg.follow.click()
            QTest.mouseClick(dlg.picture,Qt.MouseButton.LeftButton,pos=dlg.picture.selection().center().toPoint())
            opts=dlg.options()
            self.assertEqual(len(opts['track']),25)
            self.assertAlmostEqual(opts['track'][0][0],63,delta=4)
            self.assertAlmostEqual(opts['track'][-1][0],183,delta=4)
            dlg.seek.setValue(400)
            self.assertEqual(dlg.picture.crop()[:2],opts['track'][20])
            result=resources.load(movie,ff,**opts)
            self.assertEqual(len(result['frames']),25)
            for data in result['frames']:
                im=automask.decode_frame(data)
                self.assertAlmostEqual(np.where(np.asarray(im)[:,:,0]>150)[1].mean(),37,delta=4)
            dlg.fps.setCurrentText('12')
            self.assertNotIn('track',dlg.options())
            dlg.reject()
