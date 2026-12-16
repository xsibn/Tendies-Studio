"""Motion editor and multi-selection commands."""
import copy
import math
import random
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QImage, QPixmap, QColor, QPainter, QFont
from PyQt6.QtWidgets import (QWidget,QDialog,QDialogButtonBox,QVBoxLayout,QHBoxLayout,QLabel,
    QComboBox,QSpinBox,QLineEdit,QPushButton,QSlider,QCheckBox,QListWidget,
    QListWidgetItem,QMenu,QFormLayout)
import motion as M
import devices as D
import engine as E
from localization import LANGUAGE


def tx(ru,en):
    return ru if LANGUAGE=='ru' else en


CATEGORIES = [
    ('2.5D', [
        ('flip','Переворот','3D Flip'), ('tilt','Наклон','3D Tilt'),
        ('float','Парение','Floating'), ('carousel','Карусель','3D Carousel'),
        ('extrude','Толщина','Extrude'), ('mirror','Отражение','Reflection'),
        ('orbit','Орбита','Orbit')]),
    (tx('Движение','Motion'), [
        ('wiggle','Покачивание','Wiggle'), ('bounce','Отскок','Bounce'),
        ('pendulum','Маятник','Pendulum'), ('breath','Дыхание','Breathing'),
        ('trail','Шлейф','Motion Trail'), ('echo','Эхо','Echo'),
        ('shake','Тряска','Shake'), ('pingpong','Туда и обратно','Ping-Pong')]),
    (tx('Эффекты','Effects'), [
        ('sweep','Блик','Light Sweep'), ('rgb','Хроматическая аберрация','Chromatic Aberration'),
        ('glitch','Глитч','Glitch'), ('vhs','Видеокассета','VHS'),
        ('heat','Горячий воздух','Heat Distortion'), ('rays','Лучи света','God Rays'),
        ('pulse','Пульсация','Pulsating Glow'), ('noise','Зерно','Animated Noise')]),
    (tx('Обои','Wallpaper'), [
        ('reveal','Из-за часов','Clock reveal'), ('burst','Искры из-за часов','Clock burst'),
        ('shatter','Осколки','Shatter'), ('curtain','Шторы','Curtains'),
        ('neon','Включение неона','Neon flicker'), ('day','Ночь → день','Night to day'),
        ('tv','Включение ТВ','TV power on'), ('fade','Появление','Fade in')])
]
FLAGS = {'fade','day','tv','reveal','curtain','pingpong'}


def qimage(im):
    raw = im.tobytes('raw','RGBA')
    return QImage(raw,im.width,im.height,im.width*4,QImage.Format.Format_RGBA8888).copy()


def selected(w):
    return w.layers.selected_layers() or ([w.sel] if w.layer() else [])


def put(layer,m):
    if m:
        layer['motion'] = m
    else:
        layer.pop('motion',None)


class MotionDialog(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.setWindowTitle('Motion Studio')
        self.resize(640,525)
        self.w = w
        self.indices = selected(w)
        self.project = dict(w.p,layers=[dict(l) for l in w.p['layers']])
        self.base = w.layer().get('motion',{})
        self.reset = False
        self.timer = QTimer(self)
        self.changed = set()
        self.rows = {}
        root = QVBoxLayout(self)
        layout = QHBoxLayout()
        root.addLayout(layout,1)
        left = QVBoxLayout()
        layout.addLayout(left,1)
        search = QLineEdit()
        search.setPlaceholderText(tx('Поиск эффекта…','Search effects…'))
        left.addWidget(search)
        self.category = QComboBox()
        self.category.addItems([c for c,_ in CATEGORIES]+[tx('Включённые','Active')])
        left.addWidget(self.category)
        self.list = QListWidget()
        left.addWidget(self.list)
        for group,(_,effects) in enumerate(CATEGORIES):
            for key,ru,en in effects:
                item = QListWidgetItem(self.list)
                box = QCheckBox(tx(ru,en))
                box.setToolTip(en)
                if key in ('burst','reveal'):
                    box.setToolTip(tx('Перемещает слой за часы','Moves layer behind the clock'))
                if key in ('echo','trail'):
                    box.setToolTip(tx('Добавьте движение или ключи для видимого следа','Add movement or keys for visible trails'))
                box.setChecked(bool(self.base.get(key)))
                amount = QSpinBox()
                amount.setRange(1,200)
                amount.setSuffix('%')
                amount.setValue(round(100*self.base.get(key,1)))
                amount.setEnabled(box.isChecked())
                amount.setVisible(key not in FLAGS)
                row = QWidget()
                line = QHBoxLayout(row)
                line.setContentsMargins(4,3,4,3)
                line.addWidget(box,1)
                line.addWidget(amount)
                item.setSizeHint(row.sizeHint())
                self.list.setItemWidget(item,row)
                self.rows[key] = (group,item,box,amount,ru+' '+en)
                box.toggled.connect(amount.setEnabled)
                box.toggled.connect(lambda _,k=key:self.changed.add(k))
                amount.valueChanged.connect(lambda _,k=key:self.changed.add(k))
        def filter_rows():
            query = search.text().casefold().strip()
            index = self.category.currentIndex()
            for group,item,box,_,name in self.rows.values():
                visible = query in name.casefold() if query else (box.isChecked() if index==4 else group==index)
                item.setHidden(not visible)
        search.textChanged.connect(filter_rows)
        self.category.currentIndexChanged.connect(filter_rows)
        filter_rows()
        form = QFormLayout()
        left.addLayout(form)
        self.controls = {}
        for key,title,lo,hi,scale,default in [
                ('cycles',tx('Циклы','Cycles'),1,12,1,1),
                ('phase',tx('Фаза, °','Phase, °'),0,360,360,0),
                ('delay',tx('Задержка, %','Delay, %'),0,95,100,0)]:
            control = QSpinBox()
            control.setRange(lo,hi)
            control.setValue(round(self.base.get(key,default)*scale))
            control.valueChanged.connect(lambda _,k=key:self.changed.add(k))
            form.addRow(title,control)
            self.controls[key] = (control,scale,default)
        self.stagger = QSpinBox()
        self.stagger.setRange(0,90)
        if len(self.indices)>1:
            form.addRow(tx('Разброс старта, %','Stagger span, %'),self.stagger)
        self.parent_box = QComboBox()
        self.parent_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.parent_box.addItem(tx('Без привязки','None'),None)
        for i,l in enumerate(w.p['layers']):
            if all(l.get('folder_id')==w.p['layers'][j].get('folder_id') and
                   M.can_link(w.p,w.p['layers'][j],l) for j in self.indices):
                self.parent_box.addItem(f"{i+1} · {l['name']}",l['id'])
        self.parent_box.setCurrentIndex(max(0,self.parent_box.findData(self.base.get('parent'))))
        self.parent_box.currentIndexChanged.connect(lambda _:self.changed.add('parent'))
        form.addRow(tx('Родитель','Parent'),self.parent_box)
        right = QVBoxLayout()
        layout.addLayout(right)
        self.preview = QLabel()
        self.preview.setFixedSize(188,356)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.addWidget(self.preview)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0,100)
        self.slider.sliderPressed.connect(lambda:self.play.setChecked(False))
        right.addWidget(self.slider)
        self.play = QCheckBox(tx('Воспроизведение','Play'))
        self.play.setChecked(True)
        right.addWidget(self.play)
        clear = QPushButton(tx('Сбросить Motion','Reset Motion'))
        clear.clicked.connect(self.clear)
        right.addWidget(clear)
        status = QLabel(tx('Слоёв','Layers')+f' · {len(self.indices)}   |   Lock → Home   |   MP4 / Motion .tendies')
        root.addWidget(status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.timer.timeout.connect(self.tick)
        self.timer.start(80)
        self.last = None
        self.tick()

    def clear(self):
        self.reset = True
        for _,_,box,amount,_ in self.rows.values():
            box.setChecked(False)
            amount.setValue(100)
        for control,scale,default in self.controls.values():
            control.setValue(default*scale)
        self.parent_box.setCurrentIndex(0)
        self.stagger.setValue(0)

    def draft(self):
        for rank,i in enumerate(self.indices):
            layer = self.project['layers'][i]
            m = {} if self.reset else dict(self.w.p['layers'][i].get('motion',{}))
            for key in self.changed:
                m.pop(key,None)
                if key=='parent':
                    parent = next((v for v in self.w.p['layers'] if v['id']==self.parent_box.currentData()),None)
                    temp = dict(self.w.p['layers'][i])
                    M.bind(self.w.p,temp,parent,self.w.motion_time())
                    for field in ('parent','binding','bind_offset'):
                        m.pop(field,None)
                        if field in temp.get('motion',{}):
                            m[field] = temp['motion'][field]
                elif key in self.controls:
                    control,scale,default = self.controls[key]
                    if control.value()/scale != default:
                        m[key] = control.value()/scale
                else:
                    _,_,box,amount,_ = self.rows[key]
                    if box.isChecked():
                        m[key] = amount.value()/100
            if 'carousel' in self.changed and m.get('carousel') and len(self.indices)>1:
                m['phase'] = (self.controls['phase'][0].value()/360+rank/len(self.indices))%1
            if self.stagger.value():
                m['delay'] = self.stagger.value()/100*rank/max(1,len(self.indices)-1)
            put(layer,m)
            layer['group'] = self.w.p['layers'][i]['group']
            if any(k in self.changed and m.get(k) for k in ('burst','reveal')):
                layer['group'] = 'Background'
        return self.project

    def tick(self):
        if self.play.isChecked() and not self.slider.isSliderDown():
            self.slider.setValue((self.slider.value()+max(1,round(8/self.project['duration'])))%101)
        p = self.draft()
        key = self.slider.value(),repr([l.get('motion') for l in p['layers']])
        if key == self.last:
            return
        self.last = key
        w,h = D.size(p)
        t = self.slider.value()/100
        surface = QPixmap(round(w*350/h),350)
        surface.fill(QColor(p['bg']))
        q = QPainter(surface)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        q.scale(350/h,350/h)
        try:
            for group in E.GROUPS:
                if group == E.CLOCK_DEPTH_GROUP and self.w.clock.isChecked():
                    q.setOpacity(1-t)
                    q.setPen(QColor('white'))
                    q.setFont(QFont('Sans Serif',48,QFont.Weight.Bold))
                    q.drawText(QRectF(0,70,w,95),Qt.AlignmentFlag.AlignCenter,'09:41')
                    q.setOpacity(1)
                for _,layer in M.ordered(p,group,t):
                    draw_sprites(q,p,layer,'Lock','Home',t,350/h,True,True,None)
        finally:
            q.end()
        self.preview.setPixmap(surface)

    def commit(self):
        draft = self.draft()
        if all(draft['layers'][i] == self.w.p['layers'][i] for i in self.indices):
            return
        self.w.checkpoint()
        for i in self.indices:
            l = self.w.p['layers'][i]
            put(l,draft['layers'][i].get('motion',{}))
            l['group'] = draft['layers'][i]['group']
        refresh_selection(self.w,self.indices)


def refresh_selection(w,indices):
    w.refresh()
    for i in indices:
        if i in w.layers.items:
            w.layers.items[i].setSelected(True)


def edit(w):
    if w.view_only or w.busy or not w.layer():
        return
    w.timer.stop()
    dialog = MotionDialog(w)
    if dialog.exec():
        dialog.commit()
    dialog.timer.stop()
    dialog.deleteLater()


def tools(w,menu):
    indices = selected(w)
    layers = [w.p['layers'][i] for i in indices]
    if not layers:
        return

    def change(fn):
        if w.busy or w.view_only:
            return
        w.checkpoint()
        for rank,l in enumerate(layers):
            fn(l,rank)
        refresh_selection(w,indices)

    def start_path():
        w.timer.stop()
        w.go_time(0)
        w.canvas.path_target = w.layer()
        w.canvas.stroke = []
        w.canvas.setCursor(Qt.CursorShape.CrossCursor)
        w.statusBar().showMessage(tx('Нарисуйте путь мышью · ПКМ отменяет','Draw a path · right-click cancels'))

    def copy_motion():
        w.motion_clip = copy.deepcopy({k:w.layer()[k] for k in
            ('motion','keys','poses','ease','bezier','curves','spin_rpm','effect_keys') if k in w.layer()})
        for field in ('parent','binding','bind_offset'):
            w.motion_clip.get('motion',{}).pop(field,None)

    def paste(l,_):
        src = copy.deepcopy(w.motion_clip)
        # Keep the destination's Lock position, copy the authored displacement.
        delta = [l['poses']['Lock'][i]-src['poses']['Lock'][i] for i in (0,1)]
        for v in list(src['poses'].values())+[v for seq in src.get('keys',{}).values() for v in seq.values()]:
            v[0] += delta[0]
            v[1] += delta[1]
        links = {k:v for k,v in l.get('motion',{}).items() if k in ('parent','binding','bind_offset')}
        for k in ('motion','keys','ease','bezier','curves','spin_rpm','effect_keys'):
            l.pop(k,None)
        l.update(src)
        if links:
            l.setdefault('motion',{}).update(links)

    def randomize(l,_):
        m = l.setdefault('motion',{})
        if not any(k in m for k in ('orbit','float','wiggle','pendulum','breath','tilt','carousel','flip')):
            m['float'] = random.uniform(.45,1.3)
        m.update(phase=random.random(),cycles=random.randint(1,3))

    def stagger(l,i):
        l.setdefault('motion',{}).update(fade=1,delay=.8*i/max(1,len(layers)-1))

    def shake_camera(checked):
        w.checkpoint()
        if checked:
            w.p['camera_shake'] = True
        else:
            w.p.pop('camera_shake',None)
        refresh_selection(w,indices)

    menu.addAction('Motion Studio…',lambda:edit(w))
    camera = menu.addAction(tx('Тряска камеры · вся сцена','Camera shake · entire scene'))
    camera.setCheckable(True)
    camera.setChecked(bool(w.p.get('camera_shake')))
    camera.triggered.connect(shake_camera)
    menu.addAction(tx('Нарисовать путь','Draw path'),start_path)
    menu.addAction(tx('Удалить путь','Remove path'),lambda:change(
        lambda l,_:put(l,{k:v for k,v in l.get('motion',{}).items() if k!='path'})))
    menu.addAction(tx('Копировать анимацию','Copy animation'),copy_motion)
    menu.addAction(tx('Вставить анимацию','Paste animation'),lambda:change(paste)).setEnabled(hasattr(w,'motion_clip'))
    menu.addAction(tx('Случайное движение','Randomize motion'),lambda:change(randomize))
    menu.addAction(tx('Появление по очереди','Stagger fade'),lambda:change(stagger)).setEnabled(len(layers)>1)
    labels = menu.addMenu(tx('Цвет метки','Label color'))
    for color,name in [('#c5a6ff','Lavender'),('#ff947b','Coral'),('#74d6bb','Mint'),
                       ('#7ebeff','Sky'),('#ffda72','Amber'),('',tx('Убрать','Clear'))]:
        labels.addAction(name,lambda _=False,c=color:change(lambda l,i:l.update(label_color=c)))

    def align(l,axis,direction):
        v = w.pose(l)
        if w.preview and 0<w.t<1:
            v = l.setdefault('keys',{}).setdefault(w.transition(),{}).setdefault(str(round(w.t,3)),list(v))
        elif w.preview:
            v = l['poses'][w.b.currentText() if w.t else w.a.currentText()]
        limit = D.size(w.p)[axis]
        v[axis] = limit/2+direction*(limit/2-extents(l,v)[axis])
    align_menu = menu.addMenu(tx('Выровнять по экрану','Align to screen'))
    for axis,names in enumerate(((tx('Слева','Left'),tx('Центр X','Center X'),tx('Справа','Right')),
                                 (tx('Снизу','Bottom'),tx('Центр Y','Center Y'),tx('Сверху','Top')))):
        for direction,name in enumerate(names,-1):
            align_menu.addAction(name,lambda _=False,a=axis,d=direction:change(lambda l,i:align(l,a,d)))


def extents(l,v):
    a = math.radians(E.pose5(l,v)[4])
    c,s = abs(math.cos(a)),abs(math.sin(a))
    return ((l['w']*c+l['h']*s)*v[2]/2,(l['h']*c+l['w']*s)*v[2]/2)


def snap_axes(w,half):
    targets=([],[])
    selected=w.layer()
    for other in w.p['layers']:
        if other is selected or other.get('hidden') or not w.in_composition(other):
            continue
        v=w.display_pose(other)
        for axis,radius in enumerate(extents(other,v)):
            for edge in (v[axis]-radius,v[axis],v[axis]+radius):
                targets[axis].extend((edge,edge-half[axis],edge+half[axis]))
    return targets


def snap_targets(w,axis,half):
    return snap_axes(w,(half,half))[axis]


def end_path(canvas,apply):
    target = canvas.path_target
    stroke = canvas.stroke
    canvas.path_target = None
    canvas.stroke = []
    canvas.unsetCursor()
    w = canvas.w
    w.statusBar().clearMessage()
    if apply and target is w.layer() and len(stroke)>1:
        w.checkpoint()
        width,height = D.size(w.p)
        step = max(1,math.ceil((len(stroke)-1)/240))
        points = stroke[:-1:step]+[stroke[-1]]
        target.setdefault('motion',{})['path'] = [[(p.x()-points[0].x())/canvas.s/width,
            (points[0].y()-p.y())/canvas.s/height] for p in points]
        w.show_path.setChecked(True)
        w.refresh()
    canvas.update()


def draw_sprites(painter,project,layer,a,b,t,density,grouped,camera,elapsed,textures=None):
    h = D.size(project)[1]
    for im,(x,y,width,height,opacity,angle) in M.sprites(
            project,layer,a,b,t,min(density,2),grouped,camera,elapsed,preview=textures):
        painter.save()
        painter.translate(x,h-y)
        painter.rotate(-angle)
        painter.setOpacity(min(1,max(0,opacity)))
        painter.drawImage(QRectF(-width/2,-height/2,width,height),qimage(im))
        painter.restore()

