import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import copy,json,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image,ImageDraw
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QPoint
import studio, puppet as P, puppet_ui, motion as M
from tests.test_motion import scene


class PuppetTests(unittest.TestCase):
    def test_move_anchor_and_static_pixels(self):
        image=Image.new('RGBA',(200,200))
        draw=ImageDraw.Draw(image)
        draw.ellipse((75,95,85,105),fill='red')
        draw.ellipse((123,95,133,105),fill='green')
        move=P.new_pin('move',.4,.5)
        move.update(radius=52,keys={'100':[10,0,0]})
        pins=[move,P.new_pin('anchor',.64,.5)]
        self.assertIs(P.deform(image,pins,0),image)
        result=P.deform(image,pins,1)
        self.assertEqual(result.getpixel((100,100)),(255,0,0,255))
        self.assertEqual(result.getpixel((128,100)),image.getpixel((128,100)))
        self.assertEqual(result.getpixel((80,100))[3],0)
        self.assertEqual(result.crop((0,0,15,15)).tobytes(),image.crop((0,0,15,15)).tobytes())

    def test_rotate_and_loop(self):
        im=Image.new('RGBA',(200,200))
        ImageDraw.Draw(im).ellipse((115,95,125,105),fill='white')
        pin=P.new_pin('rotate',.5,.5)
        pin.update(amplitude=90,cycles=1,radius=70,stiffness=100)
        self.assertEqual(P.deform(im,[pin],.25).getpixel((100,120))[3],255)
        self.assertEqual(P.deform(im,[pin],0).tobytes(),P.deform(im,[pin],1).tobytes())
        pin.update(amplitude=0,keys={'50':[0,0,60]})
        self.assertEqual(P.value(pin,.25)[2],30)
        self.assertEqual(P.value(pin,.5)[2],60)

    def test_export(self):
        p=scene()
        layer=p['layers'][0]
        layer['poses']['Home']=layer['poses']['Lock'][:]
        pin=P.new_pin('move',.4,.35)
        pin.update(amplitude=6)
        layer['motion']={'puppet':[pin]}
        restored=json.loads(json.dumps(p))
        self.assertTrue(M.active(restored))
        def frame(t):
            return M.render(restored,t,'Lock','Home',(125,270)).tobytes()
        self.assertNotEqual(frame(0),frame(.25))
        self.assertEqual(frame(0),frame(1))
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'puppet.tendies'
            M.export_motion(restored,target,12,.25,lambda:None,lambda *a:None)
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                self.assertTrue(any(b'timeOffset' in z.read(n) for n in z.namelist() if n.endswith('main.caml')))
        self.assertEqual(p,restored)

    def test_editor(self):
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        w.restore(scene())
        w.layers.set_layer(0)
        before=copy.deepcopy(w.p)
        d=puppet_ui.PuppetDialog(w)
        d.show()
        app.processEvents()
        pt=d.canvas.rect().center()
        QTest.mouseClick(d.canvas,Qt.MouseButton.LeftButton,pos=pt)
        d.reject()
        self.assertEqual(before,w.p)
        d=puppet_ui.PuppetDialog(w)
        d.show()
        app.processEvents()
        d.mesh.setChecked(True)
        d.seek.setValue(50)
        QTest.mousePress(d.canvas,Qt.MouseButton.LeftButton,pos=pt)
        QTest.mouseMove(d.canvas,pt+QPoint(28,-10))
        QTest.mouseRelease(d.canvas,Qt.MouseButton.LeftButton,pos=pt+QPoint(28,-10))
        self.assertGreater(d.pins[0]['keys']['50'][0],0)
        d.clear.click()
        self.assertFalse(d.pins[0]['keys'])
        d.inputs['amplitude'].setValue(5)
        d.kind.setCurrentIndex(1)
        QTest.mouseClick(d.canvas,Qt.MouseButton.LeftButton,pos=pt+QPoint(0,60))
        self.assertEqual(d.pins[1]['kind'],'anchor')
        d.toggle()
        QTest.qWait(90)
        d.accept()
        d.commit()
        self.assertEqual(len(w.layer()['motion']['puppet']),2)
        w.undo()
        self.assertEqual(before,w.p)
        w.deleteLater()
        app.processEvents()