from localization import tr
import base64
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import *
from video_edit import clip_frames
class VideoDialog(QDialog):
    def __init__(self,parent,layer):
        super().__init__(parent);self.setWindowTitle(tr('Видеомонтаж / Clip editor'));self.resize(720,650);self.frames=layer['frames'];self.n=len(self.frames);self.fps0=layer.get('video_fps',12)
        v=QVBoxLayout(self);v.addWidget(QLabel(tr('Обрезка клипа • скорость • обратное воспроизведение • стоп-кадр')))
        self.image=QLabel();self.image.setAlignment(Qt.AlignmentFlag.AlignCenter);self.image.setMinimumSize(320,300);v.addWidget(self.image,1)
        self.seek=QSlider(Qt.Orientation.Horizontal);self.seek.setRange(0,self.n-1);v.addWidget(self.seek);self.seek.valueChanged.connect(self.render)
        self.info=QLabel();v.addWidget(self.info);form=QFormLayout();v.addLayout(form)
        self.start=QSpinBox();self.start.setRange(0,self.n-1);self.end=QSpinBox();self.end.setRange(1,self.n);self.end.setValue(self.n);form.addRow(tr('Первый кадр (с 0)'),self.start);form.addRow(tr('Конец (не включительно)'),self.end)
        self.speed=QDoubleSpinBox();self.speed.setRange(.25, min(4,60/self.fps0));self.speed.setValue(1);self.speed.setSingleStep(.25);form.addRow(tr('Скорость ×'),self.speed)
        self.reverse=QCheckBox(tr('Обратное воспроизведение'));form.addRow(self.reverse)
        self.start.valueChanged.connect(lambda x:self.end.setMinimum(x+1));self.end.valueChanged.connect(lambda x:self.start.setMaximum(x-1))
        row=QHBoxLayout();v.addLayout(row)
        for name,fn in [(tr('Начало здесь'),lambda:self.start.setValue(min(self.seek.value(),self.end.value()-1))),(tr('Конец здесь'),lambda:self.end.setValue(max(self.start.value()+1,self.seek.value()+1))),('▶ / Pause',self.toggle),(tr('Стоп-кадр'),self.still)]:
            b=QPushButton(name);b.clicked.connect(fn);row.addWidget(b)
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.still_frame=None
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);v.addWidget(buttons);self.render(0)
    def render(self,i):
        pix=QPixmap();pix.loadFromData(base64.b64decode(self.frames[i]));self.image.setPixmap(pix.scaled(self.image.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));self.info.setText(tr('Кадр ')+f'{i+1}/{self.n} · {i/self.fps0:.2f}'+tr(' с'))
    def toggle(self):
        if self.timer.isActive():self.timer.stop();return
        self.seek.setValue(self.end.value()-1 if self.reverse.isChecked() else self.start.value());self.timer.start(max(1,round(1000/(self.fps0*self.speed.value()))))
    def tick(self):
        i=self.seek.value()+(-1 if self.reverse.isChecked() else 1);self.seek.setValue(i if self.start.value()<=i<self.end.value() else self.end.value()-1 if self.reverse.isChecked() else self.start.value())
    def still(self):self.still_frame=self.frames[self.seek.value()];self.accept()
    def result_values(self):return clip_frames(self.frames,self.start.value(),self.end.value(),self.reverse.isChecked()),self.fps0*self.speed.value()
