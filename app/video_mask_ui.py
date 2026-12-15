"""Compare the original and the stabilized alpha mask before applying it."""
from queue import Empty, Queue
from threading import Thread

from PIL import Image, ImageDraw
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QSizePolicy,
    QSlider, QSpinBox, QVBoxLayout,
)

from automask import mask_video_frame, mask_photo_frame
from localization import tr


class VideoMaskDialog(QDialog):
    def __init__(self, parent, frames, settings, photo=False):
        super().__init__(parent)
        self.frames = frames
        self.photo = photo
        self.setWindowTitle(tr('Автомаска фото' if photo else 'Автомаска видео'))
        self.resize(820, 540)
        self.results = Queue()
        self.pending = None
        self.preview = None

        layout = QVBoxLayout(self)
        panes = QHBoxLayout()
        layout.addLayout(panes, 1)
        self.panels = []
        for title in ('До', 'После'):
            pane = QVBoxLayout()
            panes.addLayout(pane, 1)
            pane.addWidget(QLabel(tr(title)))
            label = QLabel()
            label.setMinimumSize(120, 150)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setProperty('previewSurface', True)
            pane.addWidget(label, 1)
            self.panels.append(label)

        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, len(frames) - 1)
        layout.addWidget(self.seek)
        self.seek.setVisible(not photo)
        form = QFormLayout()
        layout.addLayout(form)
        self.smoothing = QSpinBox()
        self.smoothing.setRange(0, 100 if photo else 80)
        self.smoothing.setSuffix('%')
        self.smoothing.setValue(settings.get('strength', 100) if photo else settings.get('smoothing', 30))
        form.addRow(tr('Сила маски' if photo else 'Сглаживание между кадрами'), self.smoothing)
        self.feather = QSpinBox()
        self.feather.setRange(0, 20)
        self.feather.setSuffix(' px')
        self.feather.setValue(settings.get('feather', 2))
        form.addRow(tr('Мягкость края'), self.feather)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        self.apply_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.apply_button.setText(tr('Применить к фото' if photo else 'Применить к видео'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.debounce = QTimer(self, singleShot=True, interval=120)
        self.debounce.timeout.connect(self.start_preview)
        self.poller = QTimer(self, interval=50)
        self.poller.timeout.connect(self.poll_preview)
        self.poller.start()
        for control in (self.seek, self.smoothing, self.feather):
            control.valueChanged.connect(self.schedule_preview)
        self.schedule_preview()

    def settings(self):
        key = 'strength' if self.photo else 'smoothing'
        return {key: self.smoothing.value(), 'feather': self.feather.value()}

    def request(self):
        return self.seek.value(), self.smoothing.value(), self.feather.value()

    def schedule_preview(self):
        self.apply_button.setEnabled(False)
        self.status.setText(tr('Подготовка предпросмотра…'))
        self.debounce.start()

    def start_preview(self):
        if self.pending is not None:
            return
        self.pending = self.request()
        frames, request, results = self.frames, self.pending, self.results

        photo = self.photo
        def work():
            try:
                pair = (mask_photo_frame(frames[0], *request[1:]) if photo else
                        mask_video_frame(frames, *request))
                for image in pair:
                    image.thumbnail((520, 520), Image.Resampling.LANCZOS)
                results.put((pair, None))
            except Exception as exc:
                results.put((None, str(exc)))

        Thread(target=work, daemon=True).start()

    def poll_preview(self):
        try:
            pair, error = self.results.get_nowait()
        except Empty:
            return
        request, self.pending = self.pending, None
        if request != self.request():
            if not self.debounce.isActive():
                self.start_preview()
            return
        self.preview = pair
        if error is not None:
            for label in self.panels:
                label.clear()
            self.status.setText(error)
            return
        self.render_preview()
        self.status.setText(tr('100% полностью применяет маску, 0% сохраняет исходник.') if self.photo else f"{tr('Кадр ')}{request[0]+1} / {len(self.frames)}")
        self.apply_button.setEnabled(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.render_preview()

    def render_preview(self):
        if self.preview is None:
            return
        for label, image in zip(self.panels, self.preview):
            preview = image.copy()
            preview.thumbnail((max(1,label.width()), max(1,label.height())), Image.Resampling.LANCZOS)
            backdrop = Image.new('RGBA', preview.size, '#353642')
            draw = ImageDraw.Draw(backdrop)
            for y in range(0, preview.height, 12):
                for x in range(0, preview.width, 12):
                    if (x // 12 + y // 12) % 2:
                        draw.rectangle((x, y, x+11, y+11), fill='#50515e')
            backdrop.alpha_composite(preview)
            view = QImage(backdrop.tobytes(), backdrop.width, backdrop.height,
                          backdrop.width*4, QImage.Format.Format_RGBA8888)
            label.setPixmap(QPixmap.fromImage(view))

    def done(self, result):
        self.debounce.stop()
        self.poller.stop()
        super().done(result)
