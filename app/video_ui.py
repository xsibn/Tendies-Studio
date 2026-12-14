"""Visual single-layer clip editor; no changes committed until Apply."""
import base64,time
from localization import tr
import themes
from PyQt6.QtCore import Qt,QTimer,QRectF,QSignalBlocker
from PyQt6.QtGui import QPixmap,QPainter,QColor,QPen,QShortcut,QKeySequence
from PyQt6.QtWidgets import *
from video_edit import ClipTimeline

class Filmstrip(QWidget):
    def __init__(self,editor):
        super().__init__();self.e=editor;self.setMinimumHeight(116);self.setMouseTracking(True);self.drag=None;self.thumbs={}
    def geometry_data(self):
        total=sum(b-a for a,b in self.e.model.segments);return 12,max(1,self.width()-24)/total
    def thumbnail(self,i):
        if i not in self.thumbs:
            p=QPixmap();p.loadFromData(base64.b64decode(self.e.frames[i]));self.thumbs[i]=p.scaled(100,58,Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            if len(self.thumbs)>100:self.thumbs.pop(next(iter(self.thumbs)))
        return self.thumbs[i]
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),themes.color('#14151e'));x,scale=self.geometry_data();fps=self.e.output_fps();offset=0
        p.setPen(themes.color('#a9a9bd'))
        total=len(self.e.model.indices());step=max(1,round(total/8))
        for i in range(0,total+1,step):
            xx=x+i*scale;p.drawLine(int(xx),23,int(xx),30);p.drawText(QRectF(xx,2,68,19),f'{i/fps:.2f}s')
        for j,(a,b) in enumerate(self.e.model.segments):
            left=x+offset*scale;w=(b-a)*scale;r=QRectF(left,34,w,64);p.fillRect(r,themes.color('#453958'))
            p.save();p.setClipRect(r)
            cells=max(1,int(w/80))
            for k in range(cells):
                idx=a+min(b-a-1,int((b-a)*k/cells));pix=self.thumbnail(idx);p.drawPixmap(QRectF(left+k*w/cells,37,w/cells,54),pix,QRectF(pix.rect()))
            p.restore();p.setPen(QPen(themes.color('#d6baff' if j==self.e.selected else '#77678f'),2));p.drawRect(r)
            if j==self.e.selected:
                p.fillRect(QRectF(left,34, min(7,w/3),64),themes.color('#cfb6ef'));p.fillRect(QRectF(left+w-min(7,w/3),34,min(7,w/3),64),themes.color('#cfb6ef'))
            offset+=b-a
        xx=x+(self.e.seek.value()+.5)*scale;p.setPen(QPen(themes.color('#f6e8ff'),2));p.drawLine(int(xx),23,int(xx),108);p.end()
    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton:return
        self.e.pause();x,s=self.geometry_data();f=max(0,min(len(self.e.model.indices())-1,int((event.position().x()-x)/s)));j,o=self.e.model.locate(f);self.e.selected=j
        a,b=self.e.model.segments[j];left=x+sum(v-u for u,v in self.e.model.segments[:j])*s;right=left+(b-a)*s
        if event.position().y()>=34 and event.position().y()<=98 and min(abs(event.position().x()-left),abs(event.position().x()-right))<=min(8,(right-left)/3):
            self.drag=(j,a,b,event.position().x(),s,'left' if abs(event.position().x()-left)<abs(event.position().x()-right) else 'right')
        else:self.drag='seek';self.e.seek.setValue(f)
        self.e.sync_selection();self.update()
    def mouseMoveEvent(self,event):
        if self.drag=='seek':
            x,s=self.geometry_data();self.e.seek.setValue(max(0,min(self.e.seek.maximum(),int((event.position().x()-x)/s))))
        elif isinstance(self.drag,tuple):
            j,a,b,x,s,side=self.drag;delta=round((event.position().x()-x)/s)
            lo,hi=(max(0,min(b-1,a+delta)),b) if side=='left' else (a,max(a+1,min(self.e.model.n,b+delta)))
            self.e.info.setText(f'{tr("Обрезка")} · {lo+1} – {hi}')
    def mouseReleaseEvent(self,event):
        if isinstance(self.drag,tuple):
            j,a,b,x,s,side=self.drag;delta=round((event.position().x()-x)/s);lo,hi=(max(0,min(b-1,a+delta)),b) if side=='left' else (a,max(a+1,min(self.e.model.n,b+delta)));self.e.model.trim(j,lo,hi);self.e.changed()
        self.drag=None

class VideoDialog(QDialog):
    def __init__(self,parent,layer):
        super().__init__(parent);self.setWindowTitle(tr('Видеомонтаж / Clip editor'));self.resize(880,580);self.frames=layer['frames'];self.n=len(self.frames);self.fps0=float(layer.get('video_fps',12));self.model=ClipTimeline(self.n);self.selected=0;self.still_frame=None;self.still_index=None;self.clock=0;self.anchor=0
        v=QVBoxLayout(self);header=QHBoxLayout();v.addLayout(header);header.addWidget(QLabel(str(layer.get('name','Video'))));header.addStretch();header.addWidget(QLabel(f'{self.n} {tr("кадров")} · {self.fps0:g} FPS'))
        body=QHBoxLayout();v.addLayout(body,1);self.image=QLabel();self.image.setMinimumSize(200,160);self.image.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored);self.image.setAlignment(Qt.AlignmentFlag.AlignCenter);self.image.setProperty('previewSurface', True);body.addWidget(self.image,1)
        side=QVBoxLayout();body.addLayout(side);form=QFormLayout();side.addLayout(form);self.start=QSpinBox();self.end=QSpinBox();self.start.setRange(1,self.n);self.end.setRange(1,self.n);form.addRow(tr('Первый кадр'),self.start);form.addRow(tr('Последний кадр'),self.end)
        self.speed=QDoubleSpinBox();self.speed.setRange(.25,max(1,min(4,60/self.fps0)));self.speed.setValue(1);self.speed.setSingleStep(.25);form.addRow(tr('Скорость ×'),self.speed);self.reverse=QCheckBox(tr('Обратное воспроизведение'));side.addWidget(self.reverse);self.loop=QCheckBox(tr('Повтор предпросмотра'));self.loop.setChecked(True);side.addWidget(self.loop);side.addStretch();self.info=QLabel();side.addWidget(self.info);self.summary=QLabel();side.addWidget(self.summary)
        self.seek=QSlider(Qt.Orientation.Horizontal);v.addWidget(self.seek);self.seek.valueChanged.connect(self.render)
        controls=QHBoxLayout();v.addLayout(controls)
        for index, (label,fn) in enumerate([('⏮',lambda:self.step(-1)),('▶ / ⏸',self.toggle),('⏭',lambda:self.step(1)),(tr('Разделить'),self.split),(tr('Удалить фрагмент'),self.delete),('←',lambda:self.move(-1)),('→',lambda:self.move(1)),(tr('Отменить'),self.undo),(tr('Повторить'),self.redo),(tr('Стоп-кадр'),self.still)]):
            if index == 5:
                controls.addStretch()
                controls = QHBoxLayout()
                v.addLayout(controls)
            b=QPushButton(label);b.clicked.connect(fn);controls.addWidget(b)
        controls.addStretch()
        self.strip=Filmstrip(self);v.addWidget(self.strip);hint=QLabel(tr('Тяни края фрагмента для обрезки • кликай по дорожке для перемотки • S — разделить'));hint.setWordWrap(True);v.addWidget(hint)
        self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.timeout.connect(self.tick);self.speed.valueChanged.connect(self.settings_changed);self.reverse.toggled.connect(self.settings_changed);self.start.editingFinished.connect(self.trim_fields);self.end.editingFinished.connect(self.trim_fields)
        self.match_duration=QCheckBox(tr('Подогнать длительность проекта под клип'));self.match_duration.setChecked(False);v.addWidget(self.match_duration)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr('Применить монтаж'));buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);v.addWidget(buttons)
        for key,fn in [('Space',self.toggle),('S',self.split),('Ctrl+Z',self.undo),('Ctrl+Shift+Z',self.redo)]:QShortcut(QKeySequence(key),self).activated.connect(fn)
        self.changed()
    def output_fps(self):return self.fps0*self.speed.value()
    def sync_selection(self):
        self.selected=min(self.selected,len(self.model.segments)-1);a,b=self.model.segments[self.selected]
        with QSignalBlocker(self.start),QSignalBlocker(self.end):self.start.setValue(a+1);self.end.setValue(b)
    def changed(self):
        self.pause();self.seek.setRange(0,len(self.model.indices())-1);self.sync_selection();self.render(self.seek.value())
    def settings_changed(self,*args):self.pause();self.render(self.seek.value())
    def trim_fields(self):
        a,b=self.start.value()-1,self.end.value()
        if a<b:self.model.trim(self.selected,a,b)
        self.changed()
    def split(self):
        j,o=self.model.locate(self.seek.value());self.model.split(j,o);self.selected=j;self.changed()
    def delete(self):self.model.delete(self.selected);self.changed()
    def move(self,d):
        j=self.selected+d
        if 0<=j<len(self.model.segments):self.model.move(self.selected,d);self.selected=j;self.changed()
    def undo(self):self.model.undo();self.changed()
    def redo(self):self.model.redo();self.changed()
    def render(self,i):
        ids=self.model.indices();idx=ids[max(0,min(i,len(ids)-1))];pix=QPixmap();pix.loadFromData(base64.b64decode(self.frames[idx]));self.image.setPixmap(pix.scaled(self.image.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));self.info.setText(f'{tr("Кадр ")}{i+1}/{len(ids)} · {i/self.output_fps():.2f}s');self.summary.setText(f'{len(ids)/self.output_fps():.2f}s · {self.output_fps():g} FPS');self.strip.update()
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'strip'):self.render(self.seek.value())
    def pause(self):
        if hasattr(self,'timer'):self.timer.stop()
    def step(self,d):self.pause();self.seek.setValue(self.seek.value()+d)
    def toggle(self):
        if self.timer.isActive():self.pause();return
        self.anchor=self.seek.value();
        if self.reverse.isChecked() and self.anchor==0:self.anchor=self.seek.maximum();self.seek.setValue(self.anchor)
        elif not self.reverse.isChecked() and self.anchor==self.seek.maximum():self.anchor=0;self.seek.setValue(0)
        self.clock=time.monotonic();self.timer.start(10)
    def tick(self):
        n=len(self.model.indices());i=self.anchor+int((time.monotonic()-self.clock)*self.output_fps())*(-1 if self.reverse.isChecked() else 1)
        if not self.loop.isChecked() and not 0<=i<n:self.seek.setValue(max(0,min(n-1,i)));self.pause();return
        self.seek.setValue(i%n)
    def still(self):
        self.still_index = self.model.indices()[self.seek.value()]
        self.still_frame = self.frames[self.still_index]
        self.accept()
    def done(self,result):self.pause();super().done(result)
    def result_indices(self):
        ids = self.model.indices()
        return ids[::-1] if self.reverse.isChecked() else ids

    def result_values(self):
        return [self.frames[i] for i in self.result_indices()], self.output_fps()
