"""Interactive pin editor for a single still layer."""
import copy
import math
from time import monotonic
import numpy as np
from PyQt6.QtCore import Qt,QPointF,QRectF,QTimer
from PyQt6.QtGui import QPainter,QPen,QColor,QPolygonF,QKeySequence,QShortcut
from PyQt6.QtWidgets import (QWidget,QDialog,QDialogButtonBox,QComboBox,QVBoxLayout,
    QHBoxLayout,QFormLayout,QPushButton,QSlider,QLabel,QCheckBox,QDoubleSpinBox,QScrollArea)
import engine as E
import professional as Pro
import puppet as P
from motion_ui import tx,qimage


COLORS={'move':'#87dfff','anchor':'#ffb878','rotate':'#ceb1ff'}


class PinCanvas(QWidget):
    def __init__(self,editor):
        super().__init__()
        self.editor=editor
        self.setMinimumSize(210,190)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.drag=None

    def area(self):
        w,h=self.editor.source.size
        scale=min((self.width()-28)/w,(self.height()-28)/h)
        return QRectF((self.width()-w*scale)/2,(self.height()-h*scale)/2,w*scale,h*scale)

    def center(self,pin):
        a=self.area()
        x,y,_=P.value(pin,self.editor.time())
        unit=min(a.width(),a.height())/100
        return a.topLeft()+QPointF(pin['x']*a.width()+x*unit,pin['y']*a.height()+y*unit)

    def paintEvent(self,event):
        d=self.editor
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#101116'))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        a=self.area()
        p.fillRect(a,QColor('#272937'))
        im=P.deform(d.source,d.pins,d.time())
        p.drawImage(a,qimage(im))
        if d.mesh.isChecked():
            w,h=a.width(),a.height()
            x,y=np.meshgrid(np.linspace(0,w,1+max(3,round(w/25))),
                            np.linspace(0,h,1+max(3,round(h/25))))
            u,v=P.field(d.pins,d.time(),(w,h),x,y)
            p.setPen(QPen(QColor(193,196,250,116),1))
            for xx,yy in ((u,v),(u.T,v.T)):
                for row,col in zip(xx,yy):
                    p.drawPolyline(QPolygonF([a.topLeft()+QPointF(i,j) for i,j in zip(row,col)]))
        if d.clock.isActive():
            return
        for i,pin in enumerate(d.pins):
            point=self.center(pin)
            color=QColor(COLORS[pin['kind']])
            if i==d.index:
                radius=pin['radius']*min(a.width(),a.height())/100
                p.setPen(QPen(color,1,Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(point,radius,radius)
                p.setPen(QPen(QColor('white'),1.5))
                p.drawEllipse(point,10,10)
                if pin['kind']=='rotate':
                    angle=math.radians(P.value(pin,d.time())[2])
                    p.drawLine(point,point+QPointF(math.cos(angle)*radius,math.sin(angle)*radius))
            p.setBrush(color)
            p.setPen(QPen(QColor('#171825'),2))
            if pin['kind']=='anchor':
                p.drawRect(QRectF(point.x()-6,point.y()-6,12,12))
            else:
                p.drawEllipse(point,7,7)

    def mousePressEvent(self,event):
        d=self.editor
        d.stop()
        pos=event.position()
        a=self.area()
        i=next((i for i in reversed(range(len(d.pins)))
                if (pos-self.center(d.pins[i])).manhattanLength()<15),None)
        if i is None:
            if not a.contains(pos) or event.button()!=Qt.MouseButton.LeftButton:
                return
            d.pins.append(P.new_pin(d.kind.currentData(),(pos.x()-a.x())/a.width(),(pos.y()-a.y())/a.height()))
            i=len(d.pins)-1
        d.select(i)
        if event.button()==Qt.MouseButton.RightButton:
            d.delete()
            return
        pin=d.pins[i]
        self.drag=(pos,P.value(pin,d.time(),False),pin['x'],pin['y'],
                   pin['kind']=='anchor' or bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))

    def mouseMoveEvent(self,event):
        if not self.drag:
            return
        d=self.editor
        start,values,x,y,reposition=self.drag
        delta=event.position()-start
        a=self.area()
        pin=d.pins[d.index]
        if reposition:
            pin['x']=min(1,max(0,x+delta.x()/a.width()))
            pin['y']=min(1,max(0,y+delta.y()/a.height()))
            self.update()
            return
        unit=min(a.width(),a.height())/100
        dx,dy,angle=values
        if pin['kind']=='rotate':
            angle=max(-360,min(360,angle+delta.x()*1.5))
        else:
            dx=max(-100,min(100,dx+delta.x()/unit))
            dy=max(-100,min(100,dy+delta.y()/unit))
        d.key([dx,dy,angle])

    def mouseReleaseEvent(self,event):
        self.drag=None


class PuppetDialog(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.layer=w.layer()
        self.setWindowTitle('Puppet Tool   ·   '+self.layer['name'])
        self.resize(870,620)
        self.pins=copy.deepcopy(self.layer.get('motion',{}).get('puppet',[]))
        self.index=-1
        self.source=E.decode(Pro.frame_image(self.layer,0,w.p['duration'])).convert('RGBA')
        self.source.thumbnail((780,780),E.Image.Resampling.LANCZOS)
        self.clock=QTimer(self)
        self.clock.setInterval(33)
        self.clock.timeout.connect(self.tick)
        root=QVBoxLayout(self)
        header=QHBoxLayout()
        root.addLayout(header)
        self.kind=QComboBox()
        for name,key in [(tx('Смещение','Position'),'move'),(tx('Фиксация','Anchor'),'anchor'),(tx('Вращение','Rotation'),'rotate')]:
            self.kind.addItem(name,key)
        header.addWidget(QLabel(tx('Новая точка','New pin')))
        header.addWidget(self.kind)
        header.addStretch()
        self.mesh=QCheckBox(tx('Сетка','Mesh'))
        header.addWidget(self.mesh)
        main=QHBoxLayout()
        root.addLayout(main,1)
        self.canvas=PinCanvas(self)
        self.mesh.toggled.connect(self.canvas.update)
        main.addWidget(self.canvas,1)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(295)
        scroll.setMaximumWidth(330)
        main.addWidget(scroll)
        panel=QWidget()
        scroll.setWidget(panel)
        form=QFormLayout(panel)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.list=QComboBox()
        self.list.activated.connect(self.select)
        form.addRow(self.list)
        self.inputs={}
        def field(key,label,low,high):
            control=QDoubleSpinBox()
            control.setRange(low,high)
            control.setDecimals(0 if key=='cycles' else 1)
            control.setKeyboardTracking(False)
            control.valueChanged.connect(lambda v:self.edit(key,v))
            self.inputs[key]=control
            form.addRow(label,control)
        field('radius',tx('Радиус, %','Radius, %'),2,180)
        field('stiffness',tx('Жёсткость, %','Stiffness, %'),0,100)
        form.addRow(QLabel(tx('Текущий кадр','Current frame')))
        field('dx','X, %',-100,100)
        field('dy','Y, %',-100,100)
        field('angle',tx('Угол, °','Angle, °'),-360,360)
        form.addRow(QLabel(tx('Автодвижение','Auto motion')))
        field('amplitude',tx('Амплитуда','Amplitude'),0,90)
        field('direction',tx('Направление, °','Direction, °'),-180,180)
        field('cycles',tx('Циклы','Cycles'),1,12)
        field('phase',tx('Фаза, °','Phase, °'),0,360)
        def button(layout,text,fn):
            b=QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            if layout is form:form.addRow(b)
            else:layout.addWidget(b)
            return b
        self.remove=button(form,tx('Удалить точку','Delete pin'),self.delete)
        self.keys=QComboBox()
        self.keys.activated.connect(lambda i:self.goto(self.keys.itemData(i)))
        form.addRow(self.keys)
        self.clear=button(form,tx('Удалить ключ','Delete key'),self.clear_key)
        QShortcut(QKeySequence('Delete'),self,activated=self.delete)
        hint=QLabel(tx('Клик создаёт точку. Тяните для записи ключа, для вращения тяните по горизонтали. Shift + перетаскивание меняет исходное положение. ПКМ удаляет точку.',
                       'Click to add a pin. Drag to key movement, drag horizontally for rotation. Shift + drag moves the base. Right-click deletes.'))
        hint.setWordWrap(True)
        root.addWidget(hint)
        timeline=QHBoxLayout()
        root.addLayout(timeline)
        button(timeline,'Lock',lambda:self.goto(0))
        self.play=button(timeline,'▶',self.toggle)
        self.seek=QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0,100)
        self.seek.setValue(100)
        self.seek.valueChanged.connect(self.sync)
        self.seek.sliderPressed.connect(self.stop)
        timeline.addWidget(self.seek,1)
        self.label=QLabel()
        timeline.addWidget(self.label)
        button(timeline,'Home',lambda:self.goto(100))
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        root.addWidget(actions)
        self.select(len(self.pins)-1)

    def time(self):
        return self.seek.value()/100

    def select(self,index):
        self.stop()
        self.index=index
        self.list.clear()
        for i,pin in enumerate(self.pins):
            self.list.addItem(f"{i+1} · "+self.kind.itemText(self.kind.findData(pin['kind'])))
        self.list.setCurrentIndex(index)
        self.sync()

    def sync(self):
        self.canvas.update()
        self.label.setText(f'{self.seek.value()}%')
        self.keys.clear()
        self.clear.setEnabled(False)
        self.remove.setEnabled(self.index>=0)
        if self.index<0:
            for field in self.inputs.values():
                field.setEnabled(False)
            return
        pin=self.pins[self.index]
        x,y,r=P.value(pin,self.time(),False)
        values=dict(pin,dx=x,dy=y,angle=r)
        rotate=pin['kind']=='rotate'
        for k,field in self.inputs.items():
            field.blockSignals(True)
            field.setValue(values[k])
            field.blockSignals(False)
            enabled=k in ('radius','stiffness') or (pin['kind']!='anchor' and
                    (rotate if k=='angle' else not rotate if k in ('dx','dy','direction') else True))
            field.setEnabled(enabled)
        self.inputs['amplitude'].setSuffix('°' if rotate else '%')
        for k in sorted(pin['keys'],key=int):
            self.keys.addItem('◆ '+k+'%',int(k))
        self.keys.setCurrentIndex(self.keys.findData(self.seek.value()))
        self.keys.setPlaceholderText(tx('Ключи точки','Pin keys'))
        self.clear.setEnabled(str(self.seek.value()) in pin['keys'])

    def key(self,values):
        self.pins[self.index]['keys'][str(self.seek.value())]=values
        self.sync()

    def edit(self,k,v):
        self.stop()
        pin=self.pins[self.index]
        if k in ('dx','dy','angle'):
            self.key([self.inputs[n].value() for n in ('dx','dy','angle')])
        else:
            pin[k]=v
            self.canvas.update()

    def delete(self):
        if self.index>=0:
            self.canvas.drag=None
            self.pins.pop(self.index)
            self.select(min(self.index,len(self.pins)-1))

    def clear_key(self):
        self.stop()
        self.pins[self.index]['keys'].pop(str(self.seek.value()),None)
        self.sync()

    def goto(self,pos):
        self.stop()
        self.seek.setValue(pos)

    def stop(self):
        self.clock.stop()
        self.play.setText('▶')
        self.canvas.update()

    def toggle(self):
        if self.clock.isActive():
            self.stop()
        else:
            self.started=monotonic()-self.time()*self.w.p['duration']
            self.clock.start()
            self.play.setText('Ⅱ')

    def tick(self):
        self.seek.setValue(round(100*((monotonic()-self.started)/max(.01,self.w.p['duration'])%1)))

    def commit(self):
        if self.pins==self.layer.get('motion',{}).get('puppet',[]):
            return
        self.w.checkpoint()
        m=self.layer.setdefault('motion',{})
        if self.pins:
            m['puppet']=self.pins
        else:
            m.pop('puppet',None)
            if not m:
                self.layer.pop('motion')
        self.w.refresh()

    def done(self,result):
        self.stop()
        super().done(result)


def open_editor(w):
    if w.view_only or w.busy:return
    if not P.supported(w.layer()):
        w.statusBar().showMessage(tx('Выберите слой изображения','Select a still image'),3500)
        return
    w.timer.stop()
    dialog=PuppetDialog(w)
    if dialog.exec():
        dialog.commit()
    dialog.deleteLater()
