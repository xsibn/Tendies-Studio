from localization import tr
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter,QColor,QPixmap,QFont,QPen,QPolygonF
from PyQt6.QtWidgets import *
import base64, math
from phone_model import default_profile, cutout_geometry
import engine as E
import effects as F

class Dual(QWidget):
    def __init__(self,w):super().__init__();self.w=w;self.setMinimumHeight(190);self.cache={}
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);p.fillRect(self.rect(),QColor('#111219'))
        pw,ph=self.w.screen_size()
        for i,state in enumerate(('Lock','Home')):
            s=min((self.width()/2-18)/pw,(self.height()-30)/ph);s=max(.01,s);x=(i+.5)*self.width()/2-pw/2*s;y=22
            p.setPen(QColor('#b4a7d6'));p.drawText(QRectF(i*self.width()/2,0,self.width()/2,20),Qt.AlignmentFlag.AlignCenter,state)
            p.save();p.translate(x,y);p.scale(s,s);p.setClipRect(QRectF(0,0,pw,ph));p.fillRect(QRectF(0,0,pw,ph),QColor(self.w.p['bg']))
            for group in E.GROUPS:
                if group=='Floating' and state=='Lock' and self.w.clock.isChecked():
                    p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',48,QFont.Weight.Bold));p.drawText(QRectF(0,70,pw,95),Qt.AlignmentFlag.AlignCenter,'09:41')
                for l in self.w.p['layers']:
                    if l['group']!=group or l.get('hidden'):continue
                    data=F.layer_image(l,F.particle_image(l) if l.get('particles') else None);key=hash(data);pix=self.cache.get(key)
                    if pix is None:
                        pix=QPixmap();pix.loadFromData(base64.b64decode(data));self.cache[key]=pix
                        if len(self.cache)>24:self.cache.pop(next(iter(self.cache)))
                    a,b,z,o,rot=E.pose5(l,l['poses'][state]);p.save();p.translate(a,ph-b);p.rotate(-rot);p.setOpacity(o);p.drawPixmap(QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z),pix,QRectF(pix.rect()));p.restore()
            if self.w.show_cutout.isChecked():
                g=cutout_geometry(default_profile(self.w.p),pw)
                if g:
                    cx,cy,cw,ch,r=g;p.setOpacity(1);p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#08090d'));p.drawRoundedRect(QRectF(cx,cy,cw,ch),r,r)
            p.restore();p.setPen(QPen(QColor('#b4a7d6'),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRect(QRectF(x,y,pw*s,ph*s))
        p.end()

class EffectDialog(QDialog):
    def __init__(self,w,l):
        super().__init__(w);self.setWindowTitle(tr('Эффекты слоя'));self.resize(390,330);self.w=w;self.l=l;self.values={};form=QFormLayout(self);f=l.get('effects',{})
        for key,label,lo,hi,default in [('blur',tr('Размытие'),0,50,0),('brightness',tr('Яркость'),0,3,1),('contrast',tr('Контраст'),0,3,1),('saturation',tr('Насыщенность'),0,3,1),('glow',tr('Свечение'),0,80,0),('feather',tr('Растушёвка маски'),0,80,0)]:
            v=QDoubleSpinBox();v.setRange(lo,hi);v.setSingleStep(.1 if hi==3 else 1);v.setValue(f.get(key,default));form.addRow(label,v);self.values[key]=v
        self.invert=QCheckBox(tr('Инвертировать маску'));self.invert.setChecked(f.get('invert',False));form.addRow(self.invert)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel|QDialogButtonBox.StandardButton.Reset);buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);buttons.button(QDialogButtonBox.StandardButton.Reset).clicked.connect(self.reset);form.addRow(buttons)
    def reset(self):
        for k,v in self.values.items():v.setValue(1 if k in ('brightness','contrast','saturation') else 0)
        self.invert.setChecked(False)
    def result_values(self):return {**{k:v.value() for k,v in self.values.items()},'invert':self.invert.isChecked()}

class ParticleDialog(QDialog):
    def __init__(self,w,existing=None):
        super().__init__(w);self.setWindowTitle(tr('Генератор частиц'));form=QFormLayout(self);existing=existing or {};self.kind=QComboBox();self.kind.addItems(['Snow','Rain','Stars','Embers']);self.kind.setCurrentText(existing.get('kind','Snow'));form.addRow(tr('Пресет'),self.kind);self.values={}
        for key,label,lo,hi,default in [('count',tr('Количество'),1,500,100),('seed','Seed',0,999999,42),('speed',tr('Скорость'),0,1000,120),('size',tr('Размер'),1,20,3)]:
            v=QSpinBox();v.setRange(lo,hi);v.setValue(existing.get(key,default));self.values[key]=v;form.addRow(label,v)
        form.addRow(QLabel(tr('Движение — предпросмотр; экспорт — статичный слой.')));buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);form.addRow(buttons)
    def result_values(self):return {'kind':self.kind.currentText(),**{k:v.value() for k,v in self.values.items()}}
