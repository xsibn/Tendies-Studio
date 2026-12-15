"""Layer linking and editor-only controller guides."""
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QPen, QColor, QPainter, QKeySequence
from PyQt6.QtWidgets import (QDialog,QComboBox,QCheckBox,QVBoxLayout,QHBoxLayout,
    QDialogButtonBox,QPushButton,QWidget,QLabel,QToolTip)
import motion as M
from motion_ui import tx


def valid(child,parent,p):
    return child and parent and child.get('folder_id')==parent.get('folder_id') and M.can_link(p,child,parent)


def apply(w,parent,flags=M.CHANNELS):
    child=w.layer()
    if not child or w.busy or w.view_only or (parent and not valid(child,parent,w.p)):
        return
    w.checkpoint()
    M.bind(w.p,child,parent,w.motion_time(),flags,w.canvas.spin_elapsed(child))
    w.refresh()


def settings(w):
    child=w.layer()
    if not child or w.busy or w.view_only:
        return
    w.timer.stop()
    dialog=QDialog(w)
    dialog.setWindowTitle(tx('Привязка слоя','Layer parenting'))
    layout=QVBoxLayout(dialog)
    layout.addWidget(QLabel(tx('Родитель для ','Parent of ')+child['name']))
    box=QComboBox()
    box.addItem(tx('Без привязки','None'),None)
    current=M.parent_of(w.p,child)
    for i,layer in enumerate(w.p['layers']):
        if valid(child,layer,w.p):
            box.addItem(f"{i+1} · {layer['name']}",i)
            if layer is current:
                box.setCurrentIndex(box.count()-1)
    layout.addWidget(box)
    layout.addWidget(QLabel(tx('Наследовать','Inherit')))
    flags=child.get('motion',{}).get('binding',{}).get('channels',M.CHANNELS)
    controls={}
    for key,ru in zip(M.CHANNELS,('Позиция','Масштаб','Вращение','Прозрачность')):
        control=QCheckBox(tx(ru,key.title()))
        control.setChecked(key in flags)
        control.setEnabled(box.currentIndex()>0)
        box.currentIndexChanged.connect(lambda i,c=control:c.setEnabled(i>0))
        layout.addWidget(control)
        controls[key]=control
    layout.addWidget(QLabel(tx('Положение в текущем кадре сохранится.','Keeps the current frame in place.')))
    buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec():
        target=w.p['layers'][box.currentData()] if box.currentIndex() else None
        enabled=[k for k,c in controls.items() if c.isChecked()]
        if current is not target or set(enabled)!=set(flags):
            apply(w,target,enabled)


class Wire(QWidget):
    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor('#bcafff'),2))
        painter.drawLine(self.start,self.end)
        painter.drawEllipse(self.end,4,4)


class PickWhip(QPushButton):
    wire=None

    def __init__(self,w):
        super().__init__()
        self.setAccessibleName(tx('Привязать перетягиванием','Pick whip'))
        self.w=w
        self.setFixedWidth(30)
        self.setToolTip(tx('Перетащите на слой-родитель','Drag onto a parent layer'))
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(self.palette().buttonText().color(),1.45))
        center=QPointF(self.rect().center())
        for radius in (3,7):
            p.drawEllipse(center,radius,radius)

    def target(self,event):
        tree=self.w.layers
        point=tree.viewport().mapFromGlobal(event.globalPosition().toPoint())
        row=tree.itemAt(point)
        index=row.data(0,tree.role) if row else None
        if isinstance(index,int):
            candidate=self.w.p['layers'][index]
            if valid(self.w.layer(),candidate,self.w.p):
                return candidate

    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton or self.w.busy or not self.w.layer():
            return
        self.w.timer.stop()
        host=self.w.layers.parentWidget()
        self.wire=Wire(host)
        self.wire.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.wire.setGeometry(host.rect())
        self.wire.start=self.wire.end=self.mapTo(host,self.rect().center())
        self.wire.show()

    def mouseMoveEvent(self,event):
        if self.wire:
            point=event.globalPosition().toPoint()
            self.wire.end=self.wire.mapFromGlobal(point)
            self.wire.update()
            parent=self.target(event)
            QToolTip.showText(point,parent['name'] if parent else '',self)

    def mouseReleaseEvent(self,event):
        if self.wire:
            self.wire.hide()
            self.wire.deleteLater()
            self.wire=None
            QToolTip.hideText()
            parent=self.target(event)
            if parent:
                w=self.w
                indices=w.layers.selected_layers()
                if len(indices)<2:
                    apply(w,parent)
                    return
                children=[w.p['layers'][i] for i in indices]
                if not all(valid(child,parent,w.p) for child in children):
                    w.statusBar().showMessage(tx('Выберите родителя вне выделения в той же композиции',
                                                 'Choose a parent outside the selection in this composition'),4000)
                    return
                w.checkpoint()
                for child in children:
                    M.bind(w.p,child,parent,w.motion_time(),elapsed=w.canvas.spin_elapsed(child))
                from motion_ui import refresh_selection
                refresh_selection(w,indices)


def add_null(w):
    if not w.busy and not w.view_only:
        w.append(M.new_null(w.p))


def install(w,layout):
    row=QHBoxLayout()
    row.setSpacing(3)
    w.null_button=QPushButton('+ Null')
    w.null_button.setShortcut(QKeySequence('Ctrl+Alt+Shift+Y'))
    w.null_button.setToolTip(tx('Создать управляющий слой','Create a null controller')+' · Ctrl+Alt+Shift+Y')
    w.null_button.clicked.connect(lambda:add_null(w))
    w.whip=PickWhip(w)
    w.parent_button=QPushButton(tx('Привязка','Parent'))
    w.parent_button.clicked.connect(lambda:settings(w))
    for control in (w.null_button,w.whip,w.parent_button):
        row.addWidget(control)
    layout.addLayout(row)


def guides(canvas,painter,pad_x,pad_y):
    w=canvas.w
    if w.view_only:
        return
    def point(layer):
        x,y=w.display_pose(layer)[:2]
        return QPointF(pad_x+x,pad_y+w.screen_size()[1]-y)
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    selected=w.layer()
    for layer in w.p['layers']:
        if layer.get('hidden') or not w.in_composition(layer):
            continue
        parent=M.parent_of(w.p,layer)
        if parent and selected is not None and (layer is selected or parent is selected):
            painter.setPen(QPen(QColor('#bcafff'),1.5/canvas.s,Qt.PenStyle.DashLine))
            painter.drawLine(point(parent),point(layer))
            painter.drawEllipse(point(parent),4/canvas.s,4/canvas.s)
        if layer.get('is_null'):
            painter.save()
            painter.translate(point(layer))
            _,_,scale,_,angle=w.display_pose(layer)
            painter.rotate(-angle)
            size=max(8/canvas.s,layer['w']*scale/2)
            painter.setPen(QPen(QColor('#f29b77'),1.6/canvas.s))
            painter.drawRect(QRectF(-size,-size,2*size,2*size))
            for x,y in ((6/canvas.s,0),(0,6/canvas.s)):
                painter.drawLine(QPointF(-x,-y),QPointF(x,y))
            painter.restore()
    painter.restore()
