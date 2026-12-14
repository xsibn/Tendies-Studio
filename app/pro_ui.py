from localization import LANGUAGE, tr
import themes
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPainter,QColor,QPixmap,QFont,QPen,QPolygonF
from PyQt6.QtWidgets import *
import base64, math
from PIL import Image, ImageOps
from phone_model import default_profile, cutout_geometry
import engine as E
import effects as F
import layer_groups as LG
from image_motion import spun_pose
from time import monotonic

import motion as M
import motion_ui as MU

class Dual(QWidget):
    def __init__(self,w):super().__init__();self.w=w;self.setMinimumHeight(190);self.cache={}
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);p.fillRect(self.rect(),themes.color('#111219'))
        pw,ph=self.w.screen_size()
        for i,state in enumerate(('Lock','Home')):
            s=min((self.width()/2-18)/pw,(self.height()-30)/ph);s=max(.01,s);x=(i+.5)*self.width()/2-pw/2*s;y=22
            p.setPen(themes.color('#b4a7d6'));p.drawText(QRectF(i*self.width()/2,0,self.width()/2,20),Qt.AlignmentFlag.AlignCenter,state)
            p.save();p.translate(x,y);p.scale(s,s);p.setClipRect(QRectF(0,0,pw,ph));p.fillRect(QRectF(0,0,pw,ph),QColor(self.w.p['bg']))
            for group in E.GROUPS:
                if group==E.CLOCK_DEPTH_GROUP and state=='Lock' and self.w.clock.isChecked():
                    p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',48,QFont.Weight.Bold));p.drawText(QRectF(0,70,pw,95),Qt.AlignmentFlag.AlignCenter,'09:41')
                for _,l in M.ordered(self.w.p,group,i):
                    if l.get('motion') or self.w.p.get('camera_shake'):
                        MU.draw_sprites(p,self.w.p,l,'Lock','Home',i,s,True,True,i*self.w.p['duration'])
                        continue
                    data=F.layer_image(l,F.particle_image(l) if l.get('particles') else None);key=hash(data);pix=self.cache.get(key)
                    if pix is None:
                        pix=QPixmap();pix.loadFromData(base64.b64decode(data));self.cache[key]=pix
                        if len(self.cache)>24:self.cache.pop(next(iter(self.cache)))
                    a,b,z,o,rot=spun_pose(l,LG.world_pose(self.w.p,l,state,state,0),monotonic()-self.w.spin_epoch);p.save();p.translate(a,ph-b);p.rotate(-rot);p.setOpacity(o);p.drawPixmap(QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z),pix,QRectF(pix.rect()));p.restore()
            if self.w.show_cutout.isChecked():
                g=cutout_geometry(default_profile(self.w.p),pw)
                if g:
                    cx,cy,cw,ch,r=g;p.setOpacity(1);p.setPen(Qt.PenStyle.NoPen);p.setBrush(themes.color('#08090d'));p.drawRoundedRect(QRectF(cx,cy,cw,ch),r,r)
            p.restore();p.setPen(QPen(themes.color('#b4a7d6'),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRect(QRectF(x,y,pw*s,ph*s))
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
        super().__init__(w);self.setWindowTitle(tr('Генератор частиц'));form=QFormLayout(self);existing=existing or {};self.kind=QComboBox();self.values={}
        self.texture = existing.get('texture')
        for kind, label in [
            ('Snow', 'Снег'), ('Rain', 'Дождь'), ('Stars', 'Звёзды'), ('Embers', 'Искры'),
            ('Bubbles', 'Пузырьки'), ('Confetti', 'Конфетти'), ('Petals', 'Лепестки'),
            ('Sparkles', 'Блики'), ('Custom', 'Своя картинка'),
        ]:
            self.kind.addItem(label if LANGUAGE == 'ru' else kind, kind)
        self.kind.setCurrentIndex(max(0,self.kind.findData(existing.get('kind','Snow'))))
        form.addRow(tr('Тип'),self.kind)
        self.texture_button = QPushButton()
        self.texture_button.clicked.connect(self.choose_texture)
        form.addRow(self.texture_button)
        self.kind.currentIndexChanged.connect(self.update_texture_button)
        self.update_texture_button()
        for key,label,lo,hi,default in [('count',tr('Количество'),1,500,100),('seed','Seed',0,999999,42),('speed',tr('Скорость'),0,1000,120),('size',tr('Размер'),1,20,3)]:
            v=QSpinBox();v.setRange(lo,hi);v.setValue(existing.get(key,default));self.values[key]=v;form.addRow(label,v)
        self.playback = QComboBox()
        for key, label in [('static','Статичный экспорт'), ('loop','Непрерывный цикл'),
                           ('gesture','По жесту Lock ↔ Home')]:
            self.playback.addItem(tr(label), key)
        self.playback.setCurrentIndex(max(0,self.playback.findData(existing.get('playback','static'))))
        form.addRow(tr('Воспроизведение'), self.playback)
        self.period = QDoubleSpinBox()
        self.period.setRange(1, 5)
        self.period.setSingleStep(.25)
        self.period.setSuffix(' s')
        self.period.setValue(existing.get('period',2))
        form.addRow(tr('Длина анимации'), self.period)
        self.playback.currentIndexChanged.connect(self.update_playback)
        self.update_playback()
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);form.addRow(buttons)

    def update_playback(self):
        self.period.setEnabled(self.playback.currentData() != 'static')
    def update_texture_button(self):
        self.texture_button.setVisible(self.kind.currentData() == 'Custom')
        self.texture_button.setText(tr('Заменить текстуру') if self.texture else tr('Выбрать текстуру'))

    def choose_texture(self):
        path, _ = QFileDialog.getOpenFileName(self, tr('Выбрать текстуру'), '', 'Images (*.png *.webp *.jpg *.jpeg *.bmp)')
        if not path:
            return
        try:
            with Image.open(path) as source:
                image = ImageOps.exif_transpose(source).convert('RGBA')
                image.thumbnail((256,256), Image.Resampling.LANCZOS)
            self.texture = base64.b64encode(E.png(image)).decode('ascii')
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            QMessageBox.warning(self, tr('Ошибка'), str(exc))
        self.update_texture_button()

    def accept(self):
        if self.kind.currentData() == 'Custom' and not self.texture:
            QMessageBox.warning(self, tr('Ошибка'), tr('Выбрать текстуру'))
            return
        super().accept()

    def result_values(self):
        kind = self.kind.currentData()
        values = {'kind':kind, **{k:v.value() for k,v in self.values.items()}}
        playback = self.playback.currentData()
        if playback != 'static':
            values.update(playback=playback, period=self.period.value())
        if kind == 'Custom':
            values['texture'] = self.texture
        return values
