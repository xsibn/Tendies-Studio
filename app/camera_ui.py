"""Non-destructive Lock to Home camera editor."""
import copy
from time import monotonic
from queue import Queue
from threading import Thread
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QDialog,QDialogButtonBox,QDoubleSpinBox,QFormLayout,
    QHBoxLayout,QVBoxLayout,QLabel,QPushButton,QSlider,QCheckBox,QComboBox,
    QSizePolicy,QScrollArea,QWidget)
import motion as M
import virtual_camera as VC
import devices as D
from motion_ui import tx,qimage


class CameraDialog(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.project=copy.deepcopy(w.p)
        self.camera=self.project.setdefault('camera',{})
        self.layers=self.project['layers']
        self.setWindowTitle(tx('Виртуальная камера','Virtual camera')+'   ·   Lock → Home')
        self.resize(790,600)
        layout=QVBoxLayout(self)
        main=QHBoxLayout()
        layout.addLayout(main,1)
        left=QVBoxLayout()
        main.addLayout(left,1)
        self.image=QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored)
        self.image.setMinimumSize(140,180)
        self.image.setStyleSheet('background:#101116;border-radius:6px')
        left.addWidget(self.image,1)
        self.status=QLabel()
        self.status.setWordWrap(True)
        left.addWidget(self.status)
        self.seek=QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0,100)
        self.seek.setValue(100)
        left.addWidget(self.seek)
        line=QHBoxLayout()
        left.addLayout(line)
        def button(row,text,fn):
            b=QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            row.addWidget(b)
            return b
        button(line,'Lock',lambda:self.goto(0))
        self.play=button(line,'▶',self.toggle)
        button(line,'Home',lambda:self.goto(100))
        self.timer=QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.advance)
        self.seek.sliderPressed.connect(self.stop)
        self.keylist=QComboBox()
        self.keylist.activated.connect(self.jump)
        left.addWidget(self.keylist)
        self.remove=button(left,tx('Удалить ключ','Delete key'),self.delete_key)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(330)
        main.addWidget(scroll,1)
        panel=QWidget()
        scroll.setWidget(panel)
        form=QFormLayout(panel)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.enabled=QCheckBox(tx('Камера включена','Camera enabled'))
        self.enabled.setChecked(self.camera.get('enabled',True))
        self.enabled.toggled.connect(lambda v:self.set_global('enabled',v))
        form.addRow(self.enabled)
        self.inputs={}
        def number(key,label,low,high,step,default=0):
            field=QDoubleSpinBox()
            field.setRange(low,high)
            field.setSingleStep(step)
            field.setKeyboardTracking(False)
            field.setValue(self.camera.get(key,default))
            field.valueChanged.connect(lambda value:self.change(key,value))
            self.inputs[key]=field
            form.addRow(label,field)
        def note(text):
            label=QLabel(text)
            label.setWordWrap(True)
            form.addRow(label)
        note(tx('Движение · изменение между Lock и Home создаёт ключ.',
                'Motion · editing between Lock and Home adds a key.'))
        number('x',tx('Сдвиг X','Pan X'),-5000,5000,5)
        number('y',tx('Сдвиг Y','Pan Y'),-5000,5000,5)
        number('zoom',tx('Зум, %','Zoom, %'),-90,500,5)
        number('roll',tx('Поворот, °','Roll, °'),-720,720,1)
        number('focus',tx('Фокус','Focus'),-.9,5,.1)
        self.smooth=QCheckBox(tx('Плавное движение','Ease in / out'))
        self.smooth.setChecked(self.camera.get('smooth',not bool(self.camera)))
        self.camera.setdefault('smooth',self.smooth.isChecked())
        self.smooth.toggled.connect(lambda v:self.set_global('smooth',v))
        form.addRow(self.smooth)
        note(tx('Оптика · для всей сцены','Lens · entire scene'))
        number('parallax',tx('Параллакс, %','Parallax, %'),0,200,10,1)
        number('aperture',tx('Сила размытия','Blur strength'),0,36,1)
        number('band',tx('Зона резкости','Focus range'),0,5,.1)
        note(tx('Слои · − дальше, + ближе. Ноль соответствует плоскости экрана.',
                'Layers · − farther, + nearer. Zero is the screen plane.'))
        self.layer=QComboBox()
        self.layer.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for i,l in enumerate(self.layers):
            if not l.get('is_null'):
                self.layer.addItem(f"{i+1} · {l['name']}",i)
        self.layer.setCurrentIndex(max(0,self.layer.findData(w.sel)))
        form.addRow(self.layer)
        number('depth',tx('Глубина слоя','Layer depth'),-.9,5,.1)
        self.fixed=QCheckBox(tx('Закрепить на экране','Pin to screen'))
        self.fixed.toggled.connect(lambda value:self.change('camera_fixed',value))
        form.addRow(self.fixed)
        self.focus_button=QPushButton(tx('Фокус на этом слое','Focus on this layer'))
        self.focus_button.setAutoDefault(False)
        self.focus_button.clicked.connect(lambda:self.inputs['focus'].setValue(self.inputs['depth'].value()))
        form.addRow(self.focus_button)
        self.layer.currentIndexChanged.connect(self.select)
        self.select()
        note(tx('Экспортируйте через Motion. Оставьте запас по краям фона для движения.',
                'Export using Motion. Extend the background beyond the frame for camera moves.'))
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)
        self.results=Queue()
        self.running=False
        self.dirty=False
        self.poller=QTimer(self)
        self.poller.timeout.connect(self.poll)
        self.poller.start(30)
        self.seek.valueChanged.connect(self.sync)
        self.sync()

    @staticmethod
    def assign(widget,value):
        widget.blockSignals(True)
        if isinstance(widget,QCheckBox):
            widget.setChecked(value)
        else:
            widget.setValue(value)
        widget.blockSignals(False)

    def select(self):
        index=self.layer.currentData()
        layer=self.layers[index] if index is not None else {}
        self.assign(self.inputs['depth'],layer.get('depth',0))
        self.assign(self.fixed,layer.get('camera_fixed',False))
        self.fixed.setEnabled(index is not None)
        for control in (self.inputs['depth'],self.focus_button):
            control.setEnabled(index is not None and not self.fixed.isChecked())

    def sync(self):
        pos=self.seek.value()
        view=VC.sample(self.camera,pos/100)
        for k,v in view.items():
            self.assign(self.inputs[k],v*100 if k=='zoom' else v)
            self.inputs[k].setEnabled(pos!=0 or k=='focus')
        self.assign(self.inputs['parallax'],self.camera.get('parallax',1)*100)
        keys=self.camera.get('keys',{})
        self.remove.setEnabled(str(pos/100) in keys)
        self.keylist.clear()
        for i in [0]+sorted(round(float(k)*100) for k in keys)+[100]:
            self.keylist.addItem('◆  '+str(i)+'%',i)
        self.keylist.setCurrentIndex(self.keylist.findData(pos))
        self.keylist.setPlaceholderText(tx('Перейти к ключу','Jump to key'))
        self.status.setText(f"Lock → Home   ·   {pos}%   ·   {pos*self.project['duration']/100:.2f} s")
        self.dirty=True

    def change(self,key,value):
        self.stop()
        if key in ('depth','camera_fixed'):
            layer=self.layers[self.layer.currentData()]
            layer[key]=value
            self.select()
        elif key in ('parallax','aperture','band'):
            self.camera[key]=value/100 if key=='parallax' else value
        else:
            pos=self.seek.value()
            if key=='zoom':
                value/=100
            if pos==0:
                self.camera['focus_start']=value
            elif pos==100:
                self.camera[key]=value
            else:
                point=VC.sample(self.camera,pos/100)
                point[key]=value
                self.camera.setdefault('keys',{})[str(pos/100)]=point
        self.sync()

    def set_global(self,key,value):
        self.stop()
        self.camera[key]=value
        self.sync()

    def delete_key(self):
        self.stop()
        self.camera.get('keys',{}).pop(str(self.seek.value()/100),None)
        self.sync()

    def goto(self,pos):
        self.stop()
        self.seek.setValue(pos)

    def jump(self,index):
        self.goto(self.keylist.itemData(index))

    def toggle(self):
        if self.timer.isActive():
            self.stop()
        else:
            if self.seek.value()==100:
                self.seek.setValue(0)
            self.started=monotonic()-self.seek.value()*self.project['duration']/100
            self.timer.start()
            self.play.setText('Ⅱ')

    def advance(self):
        self.seek.setValue(min(100,round((monotonic()-self.started)*100/max(.01,self.project['duration']))))
        if self.seek.value()==100:
            self.stop()

    def stop(self):
        self.timer.stop()
        self.play.setText('▶')

    def poll(self):
        if not self.results.empty():
            result=self.results.get()
            self.running=False
            if isinstance(result,Exception):
                self.status.setText(str(result))
            else:
                self.image.setPixmap(QPixmap.fromImage(qimage(result)).scaled(
                    self.image.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        if self.running or not self.dirty:
            return
        self.dirty=False
        self.running=True
        # Freeze editable fields only. Embedded frame data stays shared.
        project=dict(self.project,camera=copy.deepcopy(self.camera),layers=[dict(l) for l in self.layers])
        t=self.seek.value()/100
        results=self.results
        w,h=D.size(project)
        def work():
            try:
                results.put(M.render(project,t,'Lock','Home',(round(w*480/h),480)))
            except Exception as exc:
                results.put(exc)
        Thread(target=work,daemon=True).start()

    def commit(self):
        self.w.checkpoint()
        self.w.p['camera']=copy.deepcopy(self.camera)
        for old,new in zip(self.w.p['layers'],self.layers):
            for k in ('depth','camera_fixed'):
                if k in new:
                    old[k]=new[k]
        self.w.refresh()

    def done(self,result):
        self.stop()
        self.poller.stop()
        super().done(result)
