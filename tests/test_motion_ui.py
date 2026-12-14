import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import copy
import unittest
from PyQt6.QtWidgets import QApplication,QMenu
from PyQt6.QtCore import QPointF
import studio as S
import motion_ui as U
from tests.test_motion import scene


class MotionUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = S.Studio()
        for i in range(3):
            self.w.append(scene()['layers'][0])
        for item in self.w.layers.items.values():
            item.setSelected(True)

    def tearDown(self):
        self.w.hide()
        self.w.deleteLater()
        self.app.processEvents()

    def test_cancel_commit_and_undo(self):
        w = self.w
        original = copy.deepcopy(w.p)
        dialog = U.MotionDialog(w)
        dialog.timer.stop()
        dialog.rows['carousel'][2].setChecked(True)
        dialog.stagger.setValue(60)
        dialog.tick()
        dialog.reject()
        self.assertEqual(original,w.p)
        dialog = U.MotionDialog(w)
        dialog.timer.stop()
        dialog.rows['carousel'][2].setChecked(True)
        dialog.stagger.setValue(60)
        dialog.commit()
        self.assertEqual([l['motion']['delay'] for l in w.p['layers']],[0,.3,.6])
        self.assertEqual(len({l['motion']['phase'] for l in w.p['layers']}),3)
        self.assertEqual(S.ExportDialog(w,w.export_project()).options(),('motion',12,.5))
        w.undo()
        self.assertEqual(w.p,original)

    def test_draw_copy_paste_and_color(self):
        w = self.w
        menu = QMenu()
        U.tools(w,menu)
        menu.actions()[2].trigger()
        w.canvas.s = 1
        w.canvas.stroke = [QPointF(0,0),QPointF(39,-42.2)]
        U.end_path(w.canvas,True)
        path = w.layer()['motion']['path']
        self.assertAlmostEqual(path[-1][0],.1)
        menu.actions()[4].trigger()
        for item in w.layers.items.values():
            item.setSelected(True)
        menu = QMenu()
        U.tools(w,menu)
        menu.actions()[5].trigger()
        menu.actions()[-2].menu().actions()[0].trigger()
        for layer in w.p['layers']:
            self.assertEqual(layer['motion']['path'],path)
            self.assertEqual(layer['label_color'],'#c5a6ff')
        menu.actions()[1].trigger()
        self.assertTrue(w.p['camera_shake'])

