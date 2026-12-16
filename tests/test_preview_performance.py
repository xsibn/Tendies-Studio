import copy
import unittest
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication

import engine as E
import canvas_fx
import phone_preview as phone
from tests.test_motion import scene


class PreviewPerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_compact_history_round_trip(self):
        p = scene()
        layer = p['layers'][0]
        layer['keys'] = {'Lock>Home': {'0.5': [12, 14, 1, 1, 0]}}
        E.sync_ios_inplace(p)
        derived = layer['keys']['Sleep>Home']
        E.sync_ios_inplace(p)
        self.assertIs(layer['keys']['Sleep>Home'], derived)
        snapshot = E.history_snapshot(p)
        self.assertEqual(list(snapshot['layers'][0]['keys']), ['Lock>Home'])
        self.assertEqual(E.sync_ios_inplace(snapshot), p)
        layer['keys']['Lock>Home']['0.5'][0] = 77
        self.assertEqual(derived['0.5'][0], 12)
        E.sync_ios_inplace(p)
        self.assertEqual(layer['keys']['Sleep>Home']['0.5'][0], 77)
        p['manual_ios_states'] = True
        layer['keys']['Sleep>Home'] = derived
        self.assertEqual(E.history_snapshot(p), p)

    def test_phone_opens_without_transcoding_video(self):
        p = scene()
        layer = p['layers'][0]
        layer.update(frames=[layer['image']] * 180, effects={'blur': 4})
        original = copy.deepcopy(p)
        with patch.object(E, 'png', wraps=E.png) as encode, patch.object(
                canvas_fx, 'video_image', wraps=canvas_fx.video_image) as decode:
            view = phone.PhoneCanvas(p, phone.default_profile(p))
            self.addCleanup(view.deleteLater)
            self.addCleanup(view.textures.close)
            view.timer.stop()
            decode.assert_not_called()
            view.grab()
            view.grab()
            self.assertEqual(decode.call_count, 1)
            encode.assert_not_called()
        self.assertEqual(p, original)

    def test_filtered_video_cache_tracks_edits(self):
        layer = scene()['layers'][0]
        layer.update(frames=[layer['image']], effects={'blur': 2})
        cache = canvas_fx.Surfaces(1024**2)
        textures = canvas_fx.CanvasTextures()
        self.addCleanup(textures.close)
        first = textures.image(layer, 0, 1, 256, cache=cache)
        layer['effects']['blur'] = 7
        self.assertIsNot(first, textures.image(layer, 0, 1, 256, cache=cache))
        layer['effects']['blur'] = 2
        self.assertIs(first, textures.image(layer, 0, 1, 256, cache=cache))
