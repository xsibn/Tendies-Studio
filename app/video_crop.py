"""A device-proportional crop stored in decoded source pixels."""
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSignal
from PyQt6.QtGui import QPainter,QColor,QPen,QPainterPath
from PyQt6.QtWidgets import QWidget



class CropCanvas(QWidget):
    picked=pyqtSignal(object)
    picking=False
    offset=None
    changed=pyqtSignal()

    def __init__(self,native):
        super().__init__()
        self.ratio=native[0]/native[1]
        self.active=False
        self.source=None
        self.pix=None
        self.drag=None
        self.error=''
        self.setMouseTracking(True)
        self.setMinimumSize(250,165)
        self.reset()

    def reset(self):
        self.cx=self.cy=.5
        self.zoom=1.
        self.drag=None
        self.update()
        self.changed.emit()

    def enable(self,on):
        self.active=on
        self.drag=None
        self.unsetCursor()
        self.update()
        self.changed.emit()

    def crop(self):
        if not self.active or not self.source:
            return None
        w,h=self.source
        height=min(h,w/self.ratio)*self.zoom
        cw=min(w,max(1,round(height*self.ratio)))
        ch=min(h,max(1,round(height)))
        x=min(w-cw,max(0,round(self.cx*w-cw/2)))
        y=min(h-ch,max(0,round(self.cy*h-ch/2)))
        if self.offset is not None:
            x,y=self.offset
        return x,y,cw,ch

    def area(self):
        w,h=self.source
        s=min((self.width()-12)/w,(self.height()-12)/h)
        return QRectF((self.width()-w*s)/2,(self.height()-h*s)/2,w*s,h*s)

    def selection(self):
        a=self.area()
        x,y,w,h=self.crop()
        scale=a.width()/self.source[0]
        return QRectF(a.x()+x*scale,a.y()+y*scale,w*scale,h*scale)

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#101116'))
        if not self.pix or not self.source:
            p.setPen(QColor('#ddddea'))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,self.error)
            return
        a=self.area()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(a,self.pix,QRectF(self.pix.rect()))
        if not self.active:
            return
        r=self.selection()
        path=QPainterPath()
        path.addRect(a)
        path.addRect(r)
        p.fillPath(path,QColor(6,7,15,168))
        p.setPen(QPen(QColor(255,255,255,105),1))
        for t in (1/3,2/3):
            x,y=r.left()+t*r.width(),r.top()+t*r.height()
            p.drawLine(QPointF(x,r.top()),QPointF(x,r.bottom()))
            p.drawLine(QPointF(r.left(),y),QPointF(r.right(),y))
        p.setPen(QPen(QColor('#e5d7ff'),2))
        p.drawRect(r)
        for corner in self.corners():
            p.fillRect(QRectF(corner.x()-4,corner.y()-4,8,8),QColor('white'))

    def corners(self):
        r=self.selection()
        return [r.topLeft(),r.topRight(),r.bottomRight(),r.bottomLeft()]

    def handle(self,pos):
        return next((i for i,c in enumerate(self.corners()) if (pos-c).manhattanLength()<13),None)

    def mousePressEvent(self,e):
        if not self.crop() or e.button()!=Qt.MouseButton.LeftButton:
            return
        if self.picking and self.selection().contains(e.position()):
            a=self.area()
            delta=e.position()-a.topLeft()
            self.picked.emit((delta.x()*self.source[0]/a.width(),delta.y()*self.source[1]/a.height()))
            return
        if self.offset is not None or self.picking:
            return
        pos=e.position()
        i=self.handle(pos)
        if i is not None:
            self.drag=('resize',self.corners()[(i+2)%4],i)
        elif self.area().contains(pos):
            offset=self.selection().center()-pos if self.selection().contains(pos) else QPointF()
            self.drag=('move',offset,None)
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self,e):
        if not self.crop():
            return
        if self.offset is not None or self.picking:
            return
        pos=e.position()
        i=self.handle(pos)
        if self.drag is None:
            self.setCursor((Qt.CursorShape.SizeFDiagCursor if i%2==0 else Qt.CursorShape.SizeBDiagCursor)
                           if i is not None else Qt.CursorShape.SizeAllCursor)
            return
        a=self.area()
        mode,point,i=self.drag
        if mode=='move':
            center=pos+point
        else:
            dx=1 if i in (1,2) else -1
            dy=1 if i>=2 else -1
            limit=min(a.height(),a.width()/self.ratio)
            room=min((a.right()-point.x() if dx>0 else point.x()-a.left())/self.ratio,
                     a.bottom()-point.y() if dy>0 else point.y()-a.top())
            delta=pos-point
            length=(dx*delta.x()*self.ratio+dy*delta.y())/(1+self.ratio**2)
            height=min(room,max(.12*limit,length))
            self.zoom=height/limit
            center=point+QPointF(dx*height*self.ratio/2,dy*height/2)
        self.cx=(center.x()-a.x())/a.width()
        self.cy=(center.y()-a.y())/a.height()
        self.update()
        self.changed.emit()

    def mouseReleaseEvent(self,e):
        self.drag=None
