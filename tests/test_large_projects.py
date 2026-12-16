import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import studio
from tests.test_motion import scene


class ProjectTests(unittest.TestCase):
    def test_file_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"test.xsibn"
            p={"name":"Работа"}
            f.write_bytes(json.dumps(p,ensure_ascii=False).encode("cp1251"))
            self.assertEqual(studio.read_project(f),p)
            p["name"]="夜 ⭐"
            studio.write_project(f,p)
            self.assertEqual(studio.read_project(f),p)
            with self.assertRaises(TypeError):
                studio.write_project(f,{"broken":object()})
            self.assertEqual(studio.read_project(f),p)
            self.assertEqual(list(f.parent.iterdir()),[f])

    def test_many_layers(self):
        app=studio.QApplication.instance() or studio.QApplication([])
        w=studio.Studio()
        w.auto.stop()
        p=scene()
        p["layers"]=[dict(p["layers"][0],id=str(i),name="слой ⭐ "+str(i)) for i in range(100)]
        w.restore(p)
        w.show()
        app.processEvents()
        w.layers.set_layer(40)
        w.duplicate()
        self.assertEqual(len(w.p["layers"]),101)
        w.undo()
        w.canvas.grab()
        self.assertEqual(len(w.p["layers"]),100)
        with tempfile.TemporaryDirectory() as folder, patch.object(studio,"data_dir",return_value=Path(folder)):
            w.autosave()
            f=Path(folder)/"autosave.xsibn"
            self.assertEqual(len(studio.read_project(f)["layers"]),100)
            with patch.object(studio,"write_project",side_effect=MemoryError()):
                w.autosave()
            self.assertTrue((Path(folder)/"last-error.log").exists())
            self.assertEqual(len(studio.read_project(f)["layers"]),100)
        w.deleteLater()
        app.processEvents()
