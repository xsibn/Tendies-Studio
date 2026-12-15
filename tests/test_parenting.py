import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import json
import tempfile
import zipfile
import unittest
from pathlib import Path
from PyQt6.QtWidgets import QApplication,QCheckBox,QDialog
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt,QTimer
import engine as E
import studio
import motion as M
import parent_ui
from tests.test_motion import scene

START=('Lock','Home',0)
END=('Lock','Home',1)


class ParentingTests(unittest.TestCase):
    def setUp(self):
        self.p=p=scene()
        self.child=p['layers'][0]
        self.ctrl=M.new_null(p)
        p['layers'].append(self.ctrl)
        self.ctrl['poses']['Lock']=[170,410,1,1,0]
        self.ctrl['poses']['Home']=[250,430,2,.4,90]

    def test_channels(self):
        for flags,expected in [(M.CHANNELS,[250,630,2,.4,90]),
                               (['position'],[350,430,1,1,0]),
                               (['scale'],[370,410,2,1,0]),
                               (['rotation'],[170,510,1,1,90]),
                               (['opacity'],[270,410,1,.4,0]),
                               ([],[270,410,1,1,0])]:
            M.bind(self.p,self.child,self.ctrl,START,flags)
            for x,y in zip(M.pose(self.p,self.child,*END),expected):
                self.assertAlmostEqual(x,y)

    def test_chain_and_rebind(self):
        p=self.p
        root=M.new_null(p)
        p['layers'].append(root)
        M.bind(p,self.ctrl,root,START)
        M.bind(p,self.child,self.ctrl,START)
        root['poses']['Home'][0]+=10
        with self.assertRaises(ValueError):
            M.bind(p,root,self.child,START)
        time=('Lock','Home',.6)
        before=M.pose(p,self.child,*time)
        for parent in (root,None,self.ctrl):
            M.bind(p,self.child,parent,time)
            for x,y in zip(M.pose(p,self.child,*time),before):
                self.assertAlmostEqual(x,y)
        restored=json.loads(json.dumps(p))
        self.assertEqual(M.pose(restored,restored['layers'][0],*END),M.pose(p,self.child,*END))
        root['folder_id']='other'
        with self.assertRaises(ValueError):
            M.bind(p,self.child,root,START)

    def test_export(self):
        p=self.p
        self.ctrl['group']=E.CLOCK_DEPTH_GROUP
        M.bind(p,self.child,self.ctrl,START)
        self.assertEqual(M.plan(p,8,.25)[1],['Background'])
        self.assertEqual(len(E.stable_project(p)['layers']),1)
        self.assertFalse(M.render(p,.5,'Lock','Home',(100,216),[E.CLOCK_DEPTH_GROUP],False).getbbox())
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'parent.tendies'
            M.export_motion(p,target,8,.25,lambda:None,lambda *args:None)
            with zipfile.ZipFile(target) as z:
                self.assertIsNone(z.testzip())
                caml=b''.join(z.read(n) for n in z.namelist() if n.endswith('main.caml'))
                self.assertIn(b'timeOffset',caml)
                self.assertNotIn(self.ctrl['id'].encode(),caml)

    def test_pick_whip(self):
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        try:
            w.resize(1120,700)
            w.show()
            w.append(self.child)
            w.null_button.click()
            ctrl=w.layer()
            self.assertTrue(ctrl['is_null'])
            w.layers.set_layer(0)
            app.processEvents()
            pos=w.layers.visualItemRect(w.layers.items[1]).center()
            end=w.whip.mapFromGlobal(w.layers.viewport().mapToGlobal(pos))
            QTest.mousePress(w.whip,Qt.MouseButton.LeftButton)
            QTest.mouseMove(w.whip,end)
            QTest.mouseRelease(w.whip,Qt.MouseButton.LeftButton,pos=end)
            self.assertIs(M.parent_of(w.p,self.child),ctrl)
            def edit():
                dialog=app.activeModalWidget()
                dialog.findChildren(QCheckBox)[-1].click()
                dialog.accept()
            QTimer.singleShot(20,edit)
            w.parent_button.click()
            self.assertNotIn('opacity',self.child['motion']['binding']['channels'])
            w.layers.set_layer(1)
            ctrl['poses']['Lock'][0]+=35
            before=w.display_pose(self.child)
            w.delete()
            self.assertIsNone(M.parent_of(w.p,self.child))
            self.assertEqual(before,w.display_pose(self.child))
            w.undo()
            self.assertTrue(M.parent_of(w.p,w.p['layers'][0])['is_null'])
        finally:
            w.hide()
            w.deleteLater()
            app.processEvents()
