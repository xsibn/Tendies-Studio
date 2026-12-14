from localization import tr
import themes
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QWidget,QDialogButtonBox
from PyQt6.QtCore import Qt,QPointF,QRectF
from PyQt6.QtGui import QPainter,QColor,QPen,QPainterPath
from motion_curve import cubic
class Curve(QWidget):
    def __init__(self,points):
        super().__init__();self.points=list(points);self.drag=None;self.setMinimumSize(420,290)
    def pos(self,x,y):return QPointF(42+x*(self.width()-70),self.height()-35-y*(self.height()-60))
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.fillRect(self.rect(),themes.color('#14151e'))
        for i in range(5):
            v=i/4;p.setPen(themes.color('#393747'));p.drawLine(self.pos(v,0),self.pos(v,1));p.drawLine(self.pos(0,v),self.pos(1,v))
        a,b,c,d=self.points;path=QPainterPath(self.pos(0,0));path.cubicTo(self.pos(a,b),self.pos(c,d),self.pos(1,1));p.setPen(QPen(themes.color('#c8b4ef'),3));p.drawPath(path)
        for x,y,u,v in [(0,0,a,b),(1,1,c,d)]:
            p.setPen(QPen(themes.color('#807194'),1));p.drawLine(self.pos(x,y),self.pos(u,v));p.setBrush(themes.color('#d9c8ff'));p.drawEllipse(self.pos(u,v),6,6)
        p.setPen(themes.color('#ddd6ed'));p.drawText(4,20,tr('Прогресс'));p.drawText(self.width()-90,self.height()-8,tr('Время →'));p.end()
    def mousePressEvent(self,e):
        self.drag=min((0,2),key=lambda i:(self.pos(*self.points[i:i+2])-e.position()).manhattanLength());self.mouseMoveEvent(e)
    def mouseMoveEvent(self,e):
        if self.drag is None:return
        i=self.drag;x=max(0,min(1,(e.position().x()-42)/(self.width()-70)));y=max(0,min(1,(self.height()-35-e.position().y())/(self.height()-60)));self.points[i:i+2]=[x,y];self.update()
    def mouseReleaseEvent(self,e):self.drag=None
class GraphDialog(QDialog):
    def __init__(self,parent,layer):
        super().__init__(parent);self.setWindowTitle('Graph Editor • '+layer['name']);l=QVBoxLayout(self);l.addWidget(QLabel(tr('Кривая прогресса между ключами • перетаскивай две ручки')));self.curve=Curve(layer.get('bezier',[.42,0,.58,1]));l.addWidget(self.curve);r=QHBoxLayout();l.addLayout(r)
        for name,pts in [('Linear',[0,0,1,1]),('Ease In',[.42,0,1,1]),('Ease Out',[0,0,.58,1]),('Smooth',[.42,0,.58,1])]:
            b=QPushButton(name);r.addWidget(b);b.clicked.connect(lambda _,v=pts:self.preset(v))
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(self.accept);b.rejected.connect(self.reject);l.addWidget(b)
    def preset(self,v):self.curve.points=list(v);self.curve.update()
