"""Layer selection, stagger and scrubbable Sleep → Lock preview."""
from time import monotonic
from PyQt6.QtCore import Qt,QTimer,QRectF,QPointF
from PyQt6.QtGui import QPainter,QColor,QPixmap,QPen,QPainterPath
from PyQt6.QtWidgets import (QDialog,QWidget,QLabel,QPushButton,QSlider,QComboBox,
    QDoubleSpinBox,QListWidget,QListWidgetItem,QHBoxLayout,QVBoxLayout,QFormLayout,
    QDialogButtonBox,QCheckBox,QTabWidget)
import devices as D
import effects as F
import engine as E
import layer_groups as LG
import wake
from motion_ui import tx,selected,qimage

OPTIONS=[
    ('bottom','Выезд снизу','From bottom'),('top','Выезд сверху','From top'),
    ('left','Выезд слева','From left'),('right','Выезд справа','From right'),
    ('fade','Плавное появление','Fade in'),('zoom','Увеличение','Zoom in'),
    ('bounce','Пружинный отскок','Bounce'),('custom','Вручную','Custom'),('off','Отключить Wake','Disable Wake')]


class Preview(QWidget):
    def __init__(self,editor):
        super().__init__()
        self.editor=editor
        self.setMinimumSize(160,220)
        self.images={}
        self.drag=None
        self.zoom=1
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self,event):
        d=self.editor
        if event.button()!=Qt.MouseButton.LeftButton or not d.focus_layer():return
        d.tabs.setCurrentIndex(1)
        d.go(0)
        self.repaint()
        layer=d.focus_layer()
        self.drag=(event.position(),self.zoom,layer['id'],wake.manual(layer,D.size(d.scene)))

    def mouseMoveEvent(self,event):
        if not self.drag:return
        pos,zoom,ident,cfg=self.drag
        delta=(event.position()-pos)/zoom
        d=self.editor
        d.settings[ident]=dict(cfg,dx=round(cfg.get('dx',0)+delta.x(),2),
                               dy=round(cfg.get('dy',0)-delta.y(),2))
        d.show_custom()
        d.render_scene(0)

    def mouseReleaseEvent(self,event):
        if self.drag and event.position()!=self.drag[0]:self.mouseMoveEvent(event)
        self.drag=None
        self.update()

    def paintEvent(self,event):
        d=self.editor
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#101116'))
        if not d.scene:return
        w,h=D.size(d.scene)
        s=min((self.width()-16)/w,(self.height()-16)/h)
        focus=d.focus_layer() if not d.timer.isActive() and d.seek.value()==0 else None
        cx,cy=w/2,h/2
        if focus:
            x,y=focus['poses']['Sleep'][:2]
            left,right=min(0,x-45),max(w,x+45)
            bottom,top=min(0,y-45),max(h,y+45)
            cx,cy=(left+right)/2,h-(bottom+top)/2
            s=min((self.width()-16)/(right-left),(self.height()-16)/(top-bottom))
        if self.drag:s,cx,cy=self.drag[1],*self.center
        self.center=cx,cy
        self.zoom=s
        p.translate(self.width()/2-cx*s,self.height()/2-cy*s)
        p.scale(s,s)
        p.setClipRect(QRectF(0,0,w,h))
        p.fillRect(QRectF(0,0,w,h),QColor(d.scene['bg']))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for group in E.GROUPS:
            if group==E.CLOCK_DEPTH_GROUP and d.clock.isChecked():
                p.setPen(QColor('white'))
                font=p.font()
                font.setPixelSize(60)
                font.setBold(True)
                p.setFont(font)
                p.drawText(QRectF(0,68,w,110),Qt.AlignmentFlag.AlignCenter,'09:41')
            for l in d.scene['layers']:
                if l['group']!=group:continue
                key=hash(l['image'])
                if key not in self.images:
                    im=E.decode(l['image'])
                    edge=min(900,max(192,int((16*1024**2/max(1,len(d.scene['layers'])))**.5)))
                    if max(im.size)>edge:
                        im=im.copy()
                        im.thumbnail((edge,edge))
                    self.images[key]=QPixmap.fromImage(qimage(im))
                x,y,z,o,r=wake.pose(l,d.seek.value()/1000)
                pix=self.images[key]
                p.save()
                if l is focus:p.setClipping(False)
                p.translate(x,h-y)
                p.rotate(-r)
                p.setOpacity(min(1,max(0,o)))
                p.drawPixmap(QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z),pix,QRectF(pix.rect()))
                if l is focus:
                    p.setOpacity(1)
                    p.setPen(QPen(QColor('#bba6ff'),1.4/s,Qt.PenStyle.DashLine))
                    p.drawRect(QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z))
                p.restore()
        if focus:
            p.setClipping(False)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor('#cfbfff'),1.5/s))
            p.drawRect(QRectF(0,0,w,h))
            delay,duration=wake.timing(focus)
            path=QPainterPath()
            for i in range(61):
                x,y=wake.pose(focus,delay+duration*i/60)[:2]
                if i:path.lineTo(x,h-y)
                else:path.moveTo(x,h-y)
            p.drawPath(path)
            p.setBrush(QColor('#8862ee'))
            p.drawEllipse(path.pointAtPercent(0),6/s,6/s)


class WakeDialog(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.scene=None
        self.setWindowTitle('Wake Animation   ·   Sleep → Lock')
        self.resize(800,630)
        self.base=E.stable_project(E.synchronize_ios_states(F.baked_project(LG.bake(w.p))))
        self.original={l['id']:l.get('wake',{}) for l in self.base['layers']}
        layout=QVBoxLayout(self)
        main=QHBoxLayout()
        layout.addLayout(main,1)
        left=QVBoxLayout()
        main.addLayout(left,1)
        self.preview=Preview(self)
        left.addWidget(self.preview,1)
        self.seek=QSlider(Qt.Orientation.Horizontal)
        left.addWidget(self.seek)
        controls=QHBoxLayout()
        left.addLayout(controls)
        self.timer=QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)
        def button(text,fn):
            b=QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(fn)
            controls.addWidget(b)
            return b
        button('Sleep',lambda:self.go(0))
        self.play=button('▶',self.toggle)
        button('Lock',lambda:self.go(self.seek.maximum()))
        self.time_label=QLabel()
        controls.addWidget(self.time_label)
        self.seek.valueChanged.connect(self.redraw)
        self.seek.sliderPressed.connect(self.stop)
        self.clock=QCheckBox(tx('Показать часы','Show clock'))
        self.clock.setChecked(w.clock.isChecked())
        self.clock.toggled.connect(self.preview.update)
        left.addWidget(self.clock)
        right=QVBoxLayout()
        main.addLayout(right,1)
        right.addWidget(QLabel(tx('Галочка — включить Wake · строка — выбрать слой','Check to enable Wake · select a row to edit')))
        self.rows=QListWidget()
        right.addWidget(self.rows,1)
        chosen={w.p['layers'][i]['id'] for i in selected(w)}
        enabled={k for k,v in self.original.items() if v} or chosen
        for layer in self.base['layers']:
            item=QListWidgetItem(layer['name'])
            item.setData(Qt.ItemDataRole.UserRole,layer['id'])
            item.setCheckState(Qt.CheckState.Checked if layer['id'] in enabled else Qt.CheckState.Unchecked)
            self.rows.addItem(item)
        if not self.checked() and self.rows.count():
            index=next((i for i,l in enumerate(self.base['layers']) if l.get('wake')),self.rows.count()-1)
            self.rows.item(index).setCheckState(Qt.CheckState.Checked)
        active=self.checked()
        if active:
            ident=next((k for k in active if k in chosen),active[0])
            self.rows.setCurrentRow(list(self.original).index(ident))
        self.current_label=QLabel()
        self.current_label.setTextFormat(Qt.TextFormat.PlainText)
        self.current_label.setWordWrap(True)
        right.addWidget(self.current_label)
        defaults=self.original.get(self.checked()[0],{}) if self.checked() else {}
        initial=min((self.original[i].get('delay',0) for i in self.checked()),default=0)
        form=QFormLayout()
        self.tabs=QTabWidget()
        timing=QWidget()
        timing.setLayout(form)
        self.tabs.addTab(timing,tx('Время','Timing'))
        self.kind=QComboBox()
        for key,ru,en in OPTIONS:self.kind.addItem(tx(ru,en),key)
        self.kind.setCurrentIndex(max(0,self.kind.findData(defaults.get('kind'))))
        right.addWidget(self.kind)
        right.addWidget(self.tabs)
        def seconds(title,value,minimum,maximum):
            field=QDoubleSpinBox()
            field.setRange(minimum,maximum)
            field.setSingleStep(.05)
            field.setSuffix(tx(' с',' s'))
            field.setValue(value)
            field.valueChanged.connect(self.changed)
            form.addRow(title,field)
            return field
        self.duration=seconds(tx('Длительность','Duration'),defaults.get('duration',.8),.1,5)
        self.delay=seconds(tx('Задержка','Delay'),initial,0,60)
        self.stagger=seconds(tx('Интервал слоёв','Stagger'),defaults.get('stagger',.12),0,3)
        self.reverse=QCheckBox(tx('В обратном порядке','Reverse order'))
        self.reverse.setChecked(defaults.get('reverse',False))
        form.addRow(self.reverse)
        self.fields={}
        for title,english,rows in [
            ('Старт','Start',[
                ('dx','Сдвиг X','Offset X',-50000,50000,''),
                ('dy','Сдвиг Y ↑','Offset Y ↑',-50000,50000,''),
                ('scale','Масштаб','Scale',1,1000,'%'),
                ('angle','Поворот','Rotation',-1080,1080,'°'),
                ('opacity','Непрозрачность','Opacity',0,100,'%')]),
            ('Движение','Motion',[
                ('damping','Затухание','Damping',10,80,''),
                ('bend_x','Дуга X','Arc X',-5000,5000,''),
                ('bend_y','Дуга Y ↑','Arc Y ↑',-5000,5000,'')])]:
            page=QWidget()
            grid=QFormLayout(page)
            self.tabs.addTab(page,tx(title,english))
            if english=='Motion':
                self.curve=QComboBox()
                for key,ru,en in [('spring','Пружина','Spring'),('smooth','Плавно','Smooth'),
                    ('linear','Равномерно','Linear'),('in','Ускорение','Ease in'),('out','Замедление','Ease out')]:
                    self.curve.addItem(tx(ru,en),key)
                grid.addRow(tx('Скорость','Speed'),self.curve)
                self.curve.currentIndexChanged.connect(lambda:self.adjust('curve',self.curve.currentData()))
            for key,ru,en,lo,hi,suffix in rows:
                box=QDoubleSpinBox()
                box.setRange(lo,hi)
                box.setSuffix(suffix)
                box.setKeyboardTracking(False)
                box.valueChanged.connect(lambda v,k=key:self.adjust(k,v))
                self.fields[key]=box
                grid.addRow(tx(ru,en),box)
            if english=='Motion':
                reset=QPushButton(tx('Прямая траектория','Straight path'))
                reset.clicked.connect(lambda:self.adjust('bend_x',0,bend_y=0))
                grid.addRow(reset)
        self.settings={k:dict(self.original[k] or {'kind':'bottom'}) for k in active}
        self.disabled={}
        self.tabs.currentChanged.connect(lambda i:self.go(0) if i else None)
        hint=QLabel(tx('Перетащите старт выбранного слоя. Интервал и обратный порядок действуют на все отмеченные слои. Для видео выберите цикл или «Туда-обратно».',
                       'Drag the selected layer’s start. Stagger and reverse order affect all checked layers. For video choose Loop or Ping-pong.'))
        hint.setWordWrap(True)
        right.addWidget(hint)
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.rows.itemChanged.connect(self.enable_layer)
        self.rows.currentItemChanged.connect(self.load_selection)
        self.kind.currentIndexChanged.connect(self.changed)
        self.reverse.toggled.connect(self.changed)
        self.load_selection()
        self.toggle()

    def active_id(self):
        item=self.rows.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def enable_layer(self,item):
        k=item.data(Qt.ItemDataRole.UserRole)
        if item.checkState()==Qt.CheckState.Checked:
            self.settings[k]=self.disabled.pop(k,{'kind':'bottom'})
        else:
            self.disabled[k]=self.settings.get(k) or {'kind':'bottom'}
            self.settings[k]={}
        if self.rows.currentItem() is item:self.load_selection()
        else:self.rows.setCurrentItem(item)

    @staticmethod
    def set_field(field,value):
        blocked=field.blockSignals(True)
        if isinstance(field,QComboBox):field.setCurrentIndex(max(0,field.findData(value)))
        elif isinstance(field,QCheckBox):field.setChecked(value)
        else:field.setValue(value)
        field.blockSignals(blocked)

    def load_selection(self,*args):
        k=self.active_id()
        cfg=self.settings.get(k,{})
        self.set_field(self.kind,cfg.get('kind','off'))
        self.set_field(self.duration,cfg.get('duration',.8))
        self.set_field(self.delay,cfg.get('delay',0))
        self.set_field(self.stagger,cfg.get('stagger',.12))
        self.set_field(self.reverse,cfg.get('reverse',False))
        self.render_scene(0)

    def focus_layer(self):
        k=self.active_id()
        if not self.scene:return None
        return next((l for l in self.scene['layers'] if l['id']==k and l.get('wake')),None)

    def show_custom(self):
        self.set_field(self.kind,'custom')

    def adjust(self,key,value,**extra):
        layer=self.focus_layer()
        if not layer:return
        cfg=wake.manual(layer,D.size(self.scene))
        cfg[key]=value/100 if key in ('scale','opacity') else value
        cfg.update(extra)
        self.settings[layer['id']]=cfg
        self.show_custom()
        self.render_scene(0)
        if key in ('curve','damping'):self.toggle()

    def checked(self):
        return [self.rows.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.rows.count())
                if self.rows.item(i).checkState()==Qt.CheckState.Checked]

    def changed(self,*args):
        self.stop()
        k=self.active_id()
        if k is None:return
        source=self.sender()
        if source in (self.stagger,self.reverse):
            ids=self.checked()
            if self.reverse.isChecked():ids.reverse()
            start=min(self.settings[i].get('delay',0) for i in ids)
            for i,ident in enumerate(ids):
                self.settings[ident].update(delay=round(start+i*self.stagger.value(),2),
                    stagger=self.stagger.value(),reverse=self.reverse.isChecked())
        elif source is self.kind:
            kind=self.kind.currentData()
            if kind=='off':
                self.rows.currentItem().setCheckState(Qt.CheckState.Unchecked)
                return
            layer=self.focus_layer()
            if kind=='custom':
                cfg=wake.manual(layer,D.size(self.scene)) if layer else dict(kind=kind,dy=-100)
            else:cfg=dict(kind=kind)
            cfg.update(duration=self.duration.value(),delay=self.delay.value(),
                       stagger=self.stagger.value(),reverse=self.reverse.isChecked())
            self.settings[k]=cfg
            self.rows.blockSignals(True)
            self.rows.currentItem().setCheckState(Qt.CheckState.Checked)
            self.rows.blockSignals(False)
        elif source is self.duration:self.settings[k]['duration']=self.duration.value()
        elif source is self.delay:self.settings[k]['delay']=self.delay.value()
        self.set_field(self.delay,self.settings[k].get('delay',0))
        self.render_scene(0)

    def render_scene(self,ms):
        self.stop()
        ids=self.checked()
        on=self.active_id() in ids
        self.tabs.setEnabled(on)
        self.stagger.setEnabled(on and len(ids)>1)
        self.reverse.setEnabled(on and len(ids)>1)
        valid=all(c.get('delay',0)<=60 for c in self.settings.values())
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(valid)
        # Only wake settings and the Sleep pose are replaced while dragging.
        self.scene=dict(self.base,layers=[dict(l,poses=dict(l['poses'])) for l in self.base['layers']])
        end=0.
        self.rows.blockSignals(True)
        for i,layer in enumerate(self.scene['layers']):
            ident=layer['id']
            if ident in self.settings:
                if self.settings[ident]:layer['wake']=self.settings[ident]
                else:layer.pop('wake',None)
            label=layer['name']
            if ident==self.active_id():
                self.current_label.setText(tx('Редактируется · ','Editing · ')+label)
            if layer.get('wake'):
                config=layer['wake']
                mode=next((tx(ru,en) for key,ru,en in OPTIONS if key==config['kind']),'')
                label+=f" · {mode}  {config.get('delay',0):.2f} s"
            item=self.rows.item(i)
            if item.text()!=label:item.setText(label)
            if layer.get('wake') or layer['poses']['Sleep']!=layer['poses']['Lock']:
                end=max(end,sum(wake.timing(layer)))
        self.rows.blockSignals(False)
        wake.prepare(self.scene)
        self.seek.setMaximum(round(1000*(end or .8)))
        self.seek.setValue(ms)
        layer=self.focus_layer()
        if layer:
            cfg=wake.manual(layer,D.size(self.scene))
            self.set_field(self.curve,cfg.get('curve','spring'))
            self.fields['damping'].setEnabled(self.curve.currentData()=='spring')
            for k,field in self.fields.items():
                value=cfg.get(k,dict(scale=1,opacity=layer['poses']['Lock'][3],damping=50).get(k,0))
                self.set_field(field,value*100 if k in ('scale','opacity') else value)
        self.redraw()
        if not valid:self.time_label.setText(tx('Задержка > 60 с','Delay > 60 s'))

    def redraw(self):
        self.time_label.setText(f'{self.seek.value()/1000:.2f} s')
        self.preview.update()

    def go(self,ms):
        self.stop()
        self.seek.setValue(ms)
        self.preview.update()

    def toggle(self):
        if self.timer.isActive():
            self.stop()
        else:
            self.seek.setValue(0)
            self.started=monotonic()
            self.play.setText('Ⅱ')
            self.timer.start()

    def tick(self):
        self.seek.setValue(min(self.seek.maximum(),round((monotonic()-self.started)*1000)))
        if self.seek.value()>=self.seek.maximum():self.stop()

    def stop(self):
        self.timer.stop()
        self.play.setText('▶')

    def commit(self):
        if all(self.original[k]==v for k,v in self.settings.items()):return
        self.w.checkpoint()
        for layer in self.w.p['layers']:
            if layer['id'] in self.settings:
                config=self.settings[layer['id']]
                if config:layer['wake']=config
                else:layer.pop('wake',None)
        self.w.refresh()

    def done(self,result):
        self.stop()
        super().done(result)


def edit(w):
    if w.view_only or w.busy:return
    if not any(not l.get('hidden') and not l.get('is_null') for l in w.p['layers']):
        w.statusBar().showMessage(tx('Добавьте видимый слой','Add a visible layer'),3000)
        return
    w.timer.stop()
    dialog=WakeDialog(w)
    if dialog.exec():dialog.commit()
    dialog.deleteLater()
