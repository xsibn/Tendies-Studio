"""Cooperative cancellation, subprocess shutdown and atomic export publication."""
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Lock
from time import monotonic


class JobCancelled(Exception):
    pass


def no_cancel():
    """Default checkpoint for callers running an operation synchronously."""


class JobControl:
    def __init__(self):
        self._event = Event()
        self._lock = Lock()
        self._published = False

    @property
    def cancelled(self):
        return self._event.is_set()

    def cancel(self):
        with self._lock:
            if self._published:
                return False
            self._event.set()
            return True

    def check(self):
        if self.cancelled:
            raise JobCancelled()

    def export(self, destination, write):
        self.check()
        path = Path(destination)
        with TemporaryDirectory(prefix='.tendies-', dir=path.parent) as folder:
            staging = Path(folder) / ('output' + path.suffix)
            write(staging)
            with self._lock:
                self.check()
                os.replace(staging, path)
                self._published = True
        return str(path)


def run_ffmpeg(args, *, checkpoint=no_cancel, timeout, check=True, capture_output=False):
    checkpoint()
    pipes = subprocess.PIPE if capture_output else None
    deadline = monotonic() + timeout
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=pipes, stderr=pipes,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
        try:
            while True:
                checkpoint()
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(args, timeout)
                try:
                    stdout, stderr = process.communicate(timeout=min(.1, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
    checkpoint()
    result = subprocess.CompletedProcess(args, process.returncode, stdout, stderr)
    if check:
        result.check_returncode()
    return result
