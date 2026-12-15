import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import copy,json,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
import studio
import virtual_camera as V
import motion as M
import professional as P
from camera_ui import CameraDialog
from tests.test_motion import scene


class CameraTests(unittest.TestCase):
    def test_depth_and_pinned(self):
        p=scene()
        p['camera']=dict(x=20,y=10,zoom=.2)
        original=[195,422,1,1,0]
        self.assertEqual(P.camera_pose(p,{'depth':1},original,1),[155,402,1.4,1,0])
        self.assertEqual(P.camera_pose(p,{'depth':-.5},original,1),[185,417,1.1,1,0])
        self.assertEqual(P.camera_pose(p,{'camera_fixed':True},original,1),original)
        p['camera']['parallax']=0
        self.assertEqual(P.camera_pose(p,{'depth':1},original,1),[175,412,1.2,1,0])
        p['camera']['enabled']=False
        self.assertFalse(M.active(p))
        self.assertEqual(P.camera_pose(p,{},original,1),original)

    def test_rack_focus(self):
        cam=dict(aperture=8,focus_start=-.5,focus=1,band=.1)
        p=dict(camera=cam)
        im=Image.new('RGBA',(60,60),'red')
        for layer,t in ((dict(depth=-.5),0),(dict(depth=1),1)):
            self.assertIs(V.defocus(p,layer,t,im,60,60)[0],im)
            blurred,w,h=V.defocus(p,layer,1-t,im,60,60)
            self.assertGreater(w,60)
            r,g,b,a=blurred.getpixel((int((w-60)/2),int(h/2)))
            self.assertEqual(r,255)
            self.assertTrue(0<a<255)
        self.assertIs(V.defocus(p,dict(camera_fixed=True),0,im,60,60)[0],im)
        self.assertIs(V.defocus(p,dict(depth=.95),1,im,60,60)[0],im)

    def test_camera_only_motion(self):
        p=scene()
        layer=p['layers'][0]
        layer['poses']['Home']=layer['poses']['Lock'][:]
        layer['depth']=.8
        p['camera']=dict(x=25,zoom=.1,focus=.8,aperture=6,keys={'0.5':dict(x=-20,roll=15,focus=.5)})
        self.assertTrue(M.active(p))
        self.assertEqual(V.sample(p['camera'],.5)['x'],-20)
        restored=json.loads(json.dumps(p))
        sample=M.render(restored,.5,'Lock','Home',(125,270)).convert('RGB')
        self.assertEqual(P.render_frame(p,.5,resolution=(125,270)).tobytes(),sample.tobytes())
        self.assertNotEqual(P.render_frame(p,0,resolution=(125,270)).tobytes(),sample.tobytes())
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'camera.tendies'
            M.export_motion(p,target,8,.25,lambda:None,lambda *args:None)
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                self.assertTrue(any(b'timeOffset' in z.read(n) for n in z.namelist() if n.endswith('main.caml')))

    def test_editor(self):
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        w.restore(scene())
        w.append(M.new_null(w.p))
        before=copy.deepcopy(w.p)
        d=CameraDialog(w)
        d.inputs['x'].setValue(50)
        d.reject()
        self.assertEqual(before,w.p)
        d=CameraDialog(w)
        self.assertEqual(d.layer.count(),1)
        d.inputs['depth'].setValue(.6)
        d.inputs['parallax'].setValue(120)
        d.inputs['zoom'].setValue(25)
        d.seek.setValue(50)
        d.inputs['x'].setValue(15)
        self.assertTrue(d.remove.isEnabled())
        d.remove.click()
        self.assertFalse(d.remove.isEnabled())
        d.focus_button.click()
        self.assertEqual(d.camera['keys']['0.5']['focus'],.6)
        d.seek.setValue(100)
        self.assertEqual(d.inputs['zoom'].value(),25)
        QTest.qWait(300)
        self.assertFalse(d.image.pixmap().isNull())
        d.accept()
        d.commit()
        self.assertEqual(w.p['camera']['parallax'],1.2)
        self.assertEqual(w.p['layers'][0]['depth'],.6)
        w.undo()
        self.assertEqual(w.p,before)
        w.deleteLater()
        app.processEvents()
