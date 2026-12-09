"""Modal photo editor; preview adjustments are never committed until Apply."""
import io,base64
from PIL import Image
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QPixmap,QImage
from PyQt6.QtWidgets import (QDialog,QHBoxLayout,QVBoxLayout,QLabel,QSlider,QPushButton,QFormLayout,QCheckBox,QDialogButtonBox,QWidget,QScrollArea,QSizePolicy)
from localization import tr
from photo_edit import adjust,source_for,DEFAULTS
class PhotoDialog(QDialog):
    def __init__(self,parent,layer):
        super().__init__(parent);self.setWindowTitle(tr('Редактор фото'));self.resize(820,540)
        self.source,initial=source_for(layer); self.original=Image.open(io.BytesIO(base64.b64decode(self.source))).convert('RGBA');self.proxy=self.original.copy();self.proxy.thumbnail((850,850)); self.controls={}
        root=QVBoxLayout(self);body=QHBoxLayout();root.addLayout(body,1)
        left=QVBoxLayout();body.addLayout(left,3);self.preview=QLabel();self.preview.setMinimumSize(200,160);self.preview.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored);self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);self.preview.setProperty('previewSurface', True);left.addWidget(self.preview,1)
        self.before=QCheckBox(tr('Показать оригинал'));left.addWidget(self.before);self.before.toggled.connect(self.schedule)
        self.info=QLabel(f'{self.original.width} × {self.original.height} · RGBA');left.addWidget(self.info)
        scroll=QScrollArea();scroll.setWidgetResizable(True);body.addWidget(scroll,2);panel=QWidget();scroll.setWidget(panel);form=QFormLayout(panel)
        for k,label,lo,hi in [('radius','Скругление углов (%)',0,50),('brightness','Яркость',-100,100),('contrast','Контраст',-100,100),('saturation','Насыщенность',-100,100),('temperature','Температура',-100,100),('tint','Оттенок',-100,100),('sharpness','Резкость',-100,100),('blur','Размытие (px)',0,30)]:
            row=QHBoxLayout();slider=QSlider(Qt.Orientation.Horizontal);slider.setRange(lo,hi);slider.setValue(int(initial[k]));v=QLabel(str(slider.value()));v.setMinimumWidth(32);row.addWidget(slider,1);row.addWidget(v);form.addRow(tr(label),row);self.controls[k]=slider;slider.valueChanged.connect(lambda n,v=v:v.setText(str(n)));slider.valueChanged.connect(self.schedule)
        reset=QPushButton(tr('Сбросить фото'));reset.clicked.connect(self.reset);form.addRow(reset)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr('Применить фото'));buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr('Отмена'));buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);root.addWidget(buttons)
        self.debounce=QTimer(self);self.debounce.setSingleShot(True);self.debounce.timeout.connect(self.render);self.schedule()
    def settings(self):return {k:s.value() for k,s in self.controls.items()}
    def reset(self):
        for k,s in self.controls.items():s.setValue(DEFAULTS[k])
    def schedule(self,*_):
        if hasattr(self,'debounce'):self.debounce.start(35)
    def resizeEvent(self,e):
        super().resizeEvent(e);self.schedule()
    def render(self):
        s=self.settings();s['blur']*=self.proxy.width/self.original.width
        im=self.proxy if self.before.isChecked() else adjust(self.proxy,s)
        # Checkerboard compositing for transparent pixels.
        from PIL import ImageDraw
        bg=Image.new('RGBA',im.size,(45,46,53,255));d=ImageDraw.Draw(bg)
        for y in range(0,im.height,16):
            for x in range(0,im.width,16):
                if (x//16+y//16)%2:d.rectangle((x,y,x+15,y+15),fill=(65,66,74,255))
        im=Image.alpha_composite(bg,im);q=QImage(im.tobytes(),im.width,im.height,im.width*4,QImage.Format.Format_RGBA8888).copy();self.preview.setPixmap(QPixmap.fromImage(q).scaled(self.preview.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
