import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from job_control import JobCancelled, JobControl, run_ffmpeg


class JobControlTests(unittest.TestCase):
    def test_cancelled_export_preserves_destination_and_cleans_staging(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'wallpaper.tendies'
            target.write_bytes(b'old wallpaper')
            control = JobControl()

            def write(staging):
                staging.write_bytes(b'incomplete wallpaper')
                staging.with_suffix('.tmp').write_bytes(b'intermediate data')
                self.assertTrue(control.cancel())

            with self.assertRaises(JobCancelled):
                control.export(target, write)
            self.assertEqual(target.read_bytes(), b'old wallpaper')
            self.assertEqual(list(root.iterdir()), [target])

    def test_completed_export_cannot_be_cancelled(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'clip.mp4'
            control = JobControl()
            control.export(target, lambda staging: staging.write_bytes(b'completed'))
            self.assertFalse(control.cancel())
            self.assertEqual(target.read_bytes(), b'completed')
            self.assertEqual(list(root.iterdir()), [target])

    def test_subprocess_cancellation_stops_writer_before_cleanup(self):
        with TemporaryDirectory() as directory:
            partial = Path(directory) / 'frame.png'
            control = JobControl()
            program = (
                "from pathlib import Path; import sys, time; "
                "p = Path(sys.argv[1]); p.write_bytes(b'partial'); "
                "time.sleep(30); p.write_bytes(b'complete')"
            )

            def checkpoint():
                if partial.exists():
                    control.cancel()
                control.check()

            with self.assertRaises(JobCancelled):
                run_ffmpeg([sys.executable, '-c', program, str(partial)],
                           checkpoint=checkpoint, timeout=8, capture_output=True)
            self.assertEqual(partial.read_bytes(), b'partial')
            # On Windows this also catches a child left holding the file open.
            partial.unlink()
