import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from PyQt6.QtWidgets import QApplication,QLineEdit
from PyQt6.QtCore import QTimer,Qt
from PyQt6.QtTest import QTest
import studio
from tests.test_motion import scene


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=w=studio.Studio()
        w.append(scene()['layers'][0])
        w.resize(1024,640)
        w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.hide()
        self.w.deleteLater()
        self.app.processEvents()

    def test_reveal(self):
        w=self.w
        w.transform_properties.toggle.setChecked(False)
        w.inspector_dock.hide()
        QTest.keyClick(w,Qt.Key.Key_S,Qt.KeyboardModifier.AltModifier)
        self.app.processEvents()
        self.assertTrue(w.spins['scale'].isVisible())
        self.assertTrue(w.spins['scale'].hasFocus())
        self.assertLessEqual(w.width(),1024)

    def test_search(self):
        w=self.w
        def choose():
            dialog=self.app.activeModalWidget()
            dialog.findChild(QLineEdit,'query').setText('Alt+R')
            dialog.accept()
        QTimer.singleShot(10,choose)
        w.search_action.trigger()
        self.app.processEvents()
        self.assertTrue(w.spins['rotation'].hasFocus())
