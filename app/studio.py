from localization import tr, LANGUAGE, set_language
import sys, os, copy, time, subprocess, shutil, tempfile, queue, threading
from pathlib import Path
from project_paths import ASSETS, DOCS, ROOT
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QSize, QUrl, QSettings, QByteArray
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPixmap, QImage, QAction, QKeySequence, QTransform, QDesktopServices, QIcon
from PyQt6.QtWidgets import *
import engine as E
import devices as D
from phone_preview import PhoneDialog
from phone_model import default_profile, profiles_for_device, cutout_geometry
import effects as F
import professional as P
import professional_ui as PU
import resources as R
from resources_ui import ResourceList
from pro_ui import Dual, EffectDialog, ParticleDialog
import json, base64, zipfile, math
from video_ui import VideoDialog
from export_options import prepare_video
from export_ui import ExportDialog
from photo_ui import PhotoDialog
import photo_edit
from graph_ui import GraphDialog
from video_edit import write_mp4
from PIL import Image, ImageDraw, ImageFont

STYLE='''QWidget{background:#171820;color:#e8e7ef;font-size:12px} QMainWindow{background:#111219} QFrame#panel{background:#1e202a;border:1px solid #30323e;border-radius:10px} QLabel#heading{font-size:11px;font-weight:700;color:#a8a6bb;letter-spacing:1px} QLabel#brand{font-size:19px;font-weight:700;color:#e4d9ff} QPushButton,QToolButton,QComboBox,QLineEdit,QDoubleSpinBox,QSpinBox{background:#272936;border:1px solid #393b4a;border-radius:6px;padding:5px;color:#eeeaf6} QPushButton:hover{background:#383547;border-color:#a99acb} QPushButton#primary{background:#b4a7d6;color:#171421;font-weight:700;border:0} QPushButton:disabled{color:#777681} QListWidget{background:#191b24;border:0;outline:0} QListWidget::item{padding:5px;border-radius:5px} QListWidget::item:selected{background:#423952;color:#f5edff} QSplitter::handle{background:#111219} QSlider::groove:horizontal{height:4px;background:#424252} QSlider::handle:horizontal{background:#c9b9ef;width:12px;margin:-5px 0;border-radius:6px} QScrollArea{border:0} QMenuBar,QMenu{background:#222430} QMenu::item:selected{background:#423952} QStatusBar{color:#a8a6bb}
QDockWidget{color:#e4d9ff;font-weight:600}
QDockWidget::title{background:#242531;text-align:left;padding:5px 8px}
QMainWindow::separator{background:#111219;width:5px;height:5px}
QMainWindow::separator:hover{background:#73628e}
QToolButton:checked{background:#342d43;color:#e4d9ff}
QToolBar{background:#1e202a;border:0;border-bottom:1px solid #30323e;spacing:4px;padding:3px 6px}
QToolBar QToolButton{padding:3px 6px}
QToolButton#primary{background:#b4a7d6;color:#171421;font-weight:700}
QPushButton#primary:hover,QToolButton#primary:hover{background:#c9b9ef}
QLabel[previewSurface="true"]{background:#101116;border:1px solid #393b4a;border-radius:6px}
'''

WINDOWS = sys.platform == 'win32'
def data_dir():
    return Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'AppData/Local')))/'XSIBN/TendiesStudio' if WINDOWS else Path.home()/'.local/share/xsibn-tendies-studio-3'
def font_for_text():
    candidates = [Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/segoeui.ttf', Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf'] if WINDOWS else [Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
    for path in candidates:
        if path.is_file(): return ImageFont.truetype(str(path),100)
    return ImageFont.load_default(size=100)
def ffmpeg_path():
    name = 'ffmpeg.exe' if WINDOWS else 'ffmpeg'
    for root in (Path(sys.executable).parent, ROOT, ASSETS):
        for path in (root/name, root/'bin'/name):
            if path.is_file(): return str(path)
    if WINDOWS:
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError, OSError): pass
    return shutil.which(name)
def fresh(): return dict(name='Untitled',bg='#12101a',duration=.8,damping=50,stiffness=300,layers=[],device=D.DEFAULT)
def choose(parent,save=False,kind='image',name=''):
    filters={'image':('Images','*.png *.jpg *.jpeg *.webp *.bmp *.gif'),'video':('Video','*.mp4 *.mov *.mkv *.webm *.gif'),'project':('Projects','*.xsibn'),'tendies':('Tendies','*.tendies')}
    label,glob=filters[kind]; ext={'project':'.xsibn','tendies':'.tendies'}.get(kind,'')
    if WINDOWS:
        pattern=f'{label} ({glob});;'+tr('Все файлы (*)')
        if save:
            path,_=QFileDialog.getSaveFileName(parent,tr('Сохранить'),str(Path.home()/name),pattern)
            if path and ext and not path.lower().endswith(ext):
                path+=ext
                if Path(path).exists() and QMessageBox.question(parent,tr('Замена'),tr('Перезаписать ')+path+'?')!=QMessageBox.StandardButton.Yes:return ''
            return path
        return QFileDialog.getOpenFileName(parent,tr('Открыть'),str(Path.home()),pattern)[0]
    # GTK chooser via Zenity, without relying on portal response subscription.
    if shutil.which('zenity') and os.environ.get('DISPLAY',os.environ.get('WAYLAND_DISPLAY')):
        args=['zenity','--file-selection','--title='+(tr('Сохранить файл') if save else tr('Выбрать файл')),'--file-filter='+label+' | '+glob,'--file-filter='+tr('Все файлы (*)').replace(' (*)','')+' | *']
        if save: args+=['--save','--confirm-overwrite','--filename='+str(Path.home()/name)]
        try:
            r=subprocess.run(args,capture_output=True,text=True)
            if r.returncode==1 and not r.stderr.strip():return ''
            if r.returncode==0 and r.stdout.strip():
                p=r.stdout.rstrip('\n'); final=p if not save or not ext or p.lower().endswith(ext) else p+ext
                if final!=p and Path(final).exists() and QMessageBox.question(parent,tr('Замена'),tr('Перезаписать ')+final+'?')!=QMessageBox.StandardButton.Yes:return ''
                return final
        except OSError:pass
    dlg=QFileDialog(parent,tr('Сохранить') if save else tr('Открыть'));dlg.setOption(QFileDialog.Option.DontUseNativeDialog,True);dlg.setNameFilters([f'{label} ({glob})',tr('Все файлы (*)')]);dlg.setAcceptMode(QFileDialog.AcceptMode.AcceptSave if save else QFileDialog.AcceptMode.AcceptOpen);dlg.setFileMode(QFileDialog.FileMode.AnyFile if save else QFileDialog.FileMode.ExistingFile)
    if save:dlg.setDefaultSuffix(ext.lstrip('.'));dlg.selectFile(name)
    return dlg.selectedFiles()[0] if dlg.exec() else ''

class LayerList(QListWidget):
    def __init__(self,w):
        super().__init__();self.w=w
        self.setAcceptDrops(True);self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
    def dragEnterEvent(self,e):
        if not self.w.busy and not self.w.view_only and any(u.isLocalFile() for u in e.mimeData().urls()):
            e.setDropAction(Qt.DropAction.CopyAction);e.accept()
        else:e.ignore()
    def dragMoveEvent(self,e):self.dragEnterEvent(e)
    def dropEvent(self,e):
        if self.w.busy or self.w.view_only:return e.ignore()
        paths=[u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.w.import_assets(paths,direct=True);e.setDropAction(Qt.DropAction.CopyAction);e.accept()
        else:e.ignore()

class Canvas(QWidget):
    def __init__(self,w):
        super().__init__();self.w=w;self.setMinimumSize(250,260);self.setAcceptDrops(True);self.last=None;self.cache={};self.overscan_x=220;self.overscan_y=220;self.zoom=1.0;self.pan_x=0.0;self.pan_y=0.0;self.mode=None

    def current_padding(self):
        return (self.overscan_x,self.overscan_y) if self.w.show_overscan.isChecked() and not self.w.view_only else (0,0)

    def center_view(self,reset_zoom=False):
        if reset_zoom:self.zoom=1.0
        self.pan_x=0.0;self.pan_y=0.0;self.w.update_zoom_label();self.update()

    def fit_view(self):
        self.center_view(reset_zoom=True)

    def actual_size(self):
        px,py=self.current_padding();base=max(.01,min((self.width()-44)/(self.w.screen_size()[0]+2*px),(self.height()-32)/(self.w.screen_size()[1]+2*py)));self.zoom=1/base;self.center_view()

    def zoom_by(self,factor,anchor=None):
        old=self.zoom;new=max(0.05,min(30.0,old*factor))
        if abs(new-old)<1e-9:return
        if anchor is None:anchor=QPointF(self.width()/2,self.height()/2)
        stage=self.stage if hasattr(self,'stage') else QRectF(0,0,1,1)
        cx=self.width()/2+self.pan_x; cy=self.height()/2+self.pan_y
        rx=anchor.x()-cx; ry=anchor.y()-cy
        ratio=new/old
        self.pan_x -= rx*(ratio-1)
        self.pan_y -= ry*(ratio-1)
        self.zoom=new;self.w.update_zoom_label();self.update()

    def screen_rect_world(self):
        pad_x,pad_y=self.current_padding();phone_w,phone_h=self.w.screen_size()[0],self.w.screen_size()[1]
        return QRectF(pad_x,pad_y,phone_w,phone_h)

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);p.fillRect(self.rect(),QColor('#111219'))
        phone_w,phone_h=self.w.screen_size()[0],self.w.screen_size()[1];pad_x,pad_y=self.current_padding();stage_w,stage_h=phone_w+pad_x*2,phone_h+pad_y*2
        base=min((self.width()-44)/stage_w,(self.height()-32)/stage_h);base=max(.01,base);s=base*self.zoom;self.s=s
        stage_x=(self.width()-stage_w*s)/2+self.pan_x;stage_y=(self.height()-stage_h*s)/2+self.pan_y
        self.stage=QRectF(stage_x,stage_y,stage_w*s,stage_h*s)
        self.area=QRectF(stage_x+pad_x*s,stage_y+pad_y*s,phone_w*s,phone_h*s)

        # workspace
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#0d0e15'));p.drawRoundedRect(self.stage,18,18)
        p.setPen(QPen(QColor('#2a2d3d'),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(self.stage,18,18)

        if not self.w.view_only and self.w.show_guides.isChecked():
            p.save();p.setPen(QPen(QColor('#2b2e3d'),1,Qt.PenStyle.DashLine));p.setBrush(Qt.BrushStyle.NoBrush)
            grid_step=max(28,int(80*s))
            for xx in range(int(self.stage.left())+grid_step,int(self.stage.right()),grid_step):p.drawLine(QPointF(xx,self.stage.top()+10),QPointF(xx,self.stage.bottom()-10))
            for yy in range(int(self.stage.top())+grid_step,int(self.stage.bottom()),grid_step):p.drawLine(QPointF(self.stage.left()+10,yy),QPointF(self.stage.right()-10,yy))
            p.restore()

        # screen frame
        p.setPen(QPen(QColor('#777187'),2));p.setBrush(QColor(self.w.p['bg']));p.drawRoundedRect(self.area,12,12)

        # draw content in stage coordinates
        p.save();
        if self.w.view_only or not self.w.show_overscan.isChecked():p.setClipRect(self.area)
        p.translate(stage_x,stage_y);p.scale(s,s)
        for group in E.GROUPS:
            if group=='Floating' and self.w.clock.isChecked() and ((self.w.b.currentText() if self.w.preview and self.w.t>=.5 else self.w.a.currentText() if self.w.preview else self.w.state.currentText()) in ('Lock','Locked','Sleep')):
                p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',48,QFont.Weight.Bold));p.drawText(QRectF(pad_x,pad_y+70,phone_w,95),Qt.AlignmentFlag.AlignCenter,'09:41')
            for i,l in enumerate(self.w.p['layers']):
                if l['group']!=group or l.get('hidden'):continue
                a,b,z,o,rot=self.w.pose(l);data=l['image'];frames=l.get('frames',[])
                if self.w.view_only:a,b,z,o,rot=P.camera_pose(self.w.p,l,[a,b,z,o,rot],self.w.t)
                if frames:
                    progress=self.w.t if self.w.preview else float(self.w.state.currentText() in ('Home','Unlock'));data=frames[E.video_frame_index(len(frames),progress)]
                if l.get('particles'):data=F.particle_image(l,self.w.t*self.w.p['duration'] if self.w.preview else 0)
                data=F.layer_image(dict(l,effects=P.effects_at(l,self.w.t)),data)
                key=(l['id'],hash(data));pix=self.cache.get(key)
                if pix is None:
                    pix=QPixmap();pix.loadFromData(base64.b64decode(data));E.cache_pixmap(self.cache,key,pix)
                p.save();p.translate(pad_x+a,pad_y+phone_h-b);p.rotate(-rot);p.setOpacity(o);r=QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z);p.drawPixmap(r,pix,QRectF(pix.rect()));p.setOpacity(1)
                if i==self.w.sel and not self.w.view_only:
                    p.setPen(QPen(QColor('#c7b5ee'),1/s,Qt.PenStyle.DashLine));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRect(r)
                    p.setPen(QPen(QColor('#c7b5ee'),1/s));p.drawLine(QPointF(0,r.top()),QPointF(0,r.top()-24/s));p.setBrush(QColor('#c7b5ee'));p.drawEllipse(QPointF(0,r.top()-24/s),5/s,5/s)
                p.restore()
        p.restore()
        # Overlay the frame after all content, so large images never hide it.
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor('#d2bff4'),1.5));p.drawRoundedRect(self.area,10,10)
        if not self.w.view_only and self.w.show_safe.isChecked():
            p.setPen(QPen(QColor('#829bdf'),1,Qt.PenStyle.DashLine));p.drawRect(self.area.adjusted(24*s,59*s,-24*s,-34*s))
        if not self.w.view_only and self.w.show_lock.isChecked():
            p.setPen(QPen(QColor('#d7a8ef'),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(self.area.left()+36*s,self.area.top()+110*s),QPointF(self.area.right()-36*s,self.area.top()+110*s));p.drawLine(QPointF(self.area.left()+36*s,self.area.bottom()-134*s),QPointF(self.area.right()-36*s,self.area.bottom()-134*s))
        if not self.w.view_only and self.w.show_path.isChecked() and self.w.layer():
            l=self.w.layer();p.setPen(QPen(QColor('#cfb6ff'),1.5,Qt.PenStyle.DashLine));last=None
            for i in range(41):
                x,y,z,o,*_=E.pose_at(l,self.w.a.currentText(),self.w.b.currentText(),i/40);pt=QPointF(self.area.x()+x*s,self.area.y()+(self.w.screen_size()[1]-y)*s)
                if last is not None:p.drawLine(last,pt)
                last=pt
            for t in [0,1]+[float(k) for k in l.get('keys',{}).get(self.w.transition(),{})]:
                x,y,z,o,*_=E.pose_at(l,self.w.a.currentText(),self.w.b.currentText(),t);pt=QPointF(self.area.x()+x*s,self.area.y()+(self.w.screen_size()[1]-y)*s);p.setBrush(QColor('#cfb6ff'));p.drawEllipse(pt,3,3)
        if not self.w.view_only and self.w.pen_points is not None and self.w.layer():
            l=self.w.layer();a,b,z,o,rot=self.w.pose(l);p.save();p.translate(self.area.x()+a*s,self.area.y()+(self.w.screen_size()[1]-b)*s);p.rotate(-rot);p.setPen(QPen(QColor('#ffe09a'),2));prev=None
            for u,v in self.w.pen_points:
                pt=QPointF((u-.5)*l['w']*z*s,(v-.5)*l['h']*z*s)
                if prev is not None:p.drawLine(prev,pt)
                p.drawEllipse(pt,3,3);prev=pt
            p.restore()
        if self.w.show_cutout.isChecked():
            geometry=cutout_geometry(default_profile(self.w.p),phone_w)
            if geometry:
                x,y,cw,ch,radius=geometry
                p.save();p.setClipRect(self.area);p.translate(self.area.topLeft());p.scale(s,s);p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#08090d'));p.drawRoundedRect(QRectF(x,y,cw,ch),radius,radius);p.restore()
        if not self.w.view_only and self.w.show_map.isChecked():self.draw_map(p)
        p.end()

    def draw_map(self,p):
        box=QRectF(self.width()-150,12,138,108);p.fillRect(box,QColor('#20212d'));p.setPen(QColor('#59536b'));p.drawRect(box)
        bounds=QRectF(-220,-220,self.w.screen_size()[0]+440,self.w.screen_size()[1]+440)
        for l in self.w.p['layers']:
            if l.get('hidden'):continue
            x,y,z,o,rot=self.w.pose(l);r=QRectF(x-l['w']*z/2,self.w.screen_size()[1]-y-l['h']*z/2,l['w']*z,l['h']*z);bounds=bounds.united(r)
        k=min(126/bounds.width(),96/bounds.height());ox=box.center().x()-bounds.center().x()*k;oy=box.center().y()-bounds.center().y()*k
        def mapped(r):return QRectF(ox+r.x()*k,oy+r.y()*k,r.width()*k,r.height()*k)
        p.save();p.setClipRect(box);p.setPen(QColor('#8f80b4'))
        for l in self.w.p['layers']:
            if l.get('hidden'):continue
            x,y,z,o,rot=self.w.pose(l);p.drawRect(mapped(QRectF(x-l['w']*z/2,self.w.screen_size()[1]-y-l['h']*z/2,l['w']*z,l['h']*z)))
        p.setPen(QPen(QColor('#e5d7ff'),2));p.drawRect(mapped(QRectF(0,0,self.w.screen_size()[0],self.w.screen_size()[1])));p.setPen(QPen(QColor('#6f9fd5'),1,Qt.PenStyle.DashLine));p.drawRect(mapped(QRectF(-self.area.x()/self.s,-self.area.y()/self.s,self.width()/self.s,self.height()/self.s)));p.restore()
        self.map_transform=(box,k,ox,oy)

    def hit_layer(self,pos):
        if not hasattr(self,'area') or (not self.w.show_overscan.isChecked() and not self.area.contains(pos)):return -1
        point=QPointF((pos.x()-self.area.x())/self.s,(pos.y()-self.area.y())/self.s)
        for group in reversed(E.GROUPS):
            for i in reversed(range(len(self.w.p['layers']))):
                l=self.w.p['layers'][i]
                if l['group']!=group or l.get('hidden'):continue
                x,y,z,o,rot=self.w.pose(l);tr=QTransform();tr.translate(x,self.w.screen_size()[1]-y);tr.rotate(-rot);inv,ok=tr.inverted()
                if ok and QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z).contains(inv.map(point)):return i
        return -1

    def mousePressEvent(self,e):
        if self.w.view_only or not hasattr(self,'area'):return
        if self.w.pen_points is None and self.w.layer() and e.button()==Qt.MouseButton.LeftButton:
            l=self.w.layer();a,b,z,o,rot=self.w.pose(l);center=QPointF(self.area.x()+a*self.s,self.area.y()+(self.w.screen_size()[1]-b)*self.s);tr=QTransform();tr.translate(center.x(),center.y());tr.rotate(-rot);handle=tr.map(QPointF(0,-l['h']*z*self.s/2-24))
            if (e.position()-handle).manhattanLength()<14:
                self.w.checkpoint();self.mode='rotate';self.last=e.position();self.rot_center=center;self.rot_initial=rot;self.rot_total=rot;self.rot_angle=math.atan2(e.position().y()-center.y(),e.position().x()-center.x());return
        if self.w.pen_points is not None and e.button()==Qt.MouseButton.LeftButton and self.w.layer():
            l=self.w.layer();a,b,z,o,rot=self.w.pose(l);dx=(e.position().x()-self.area.x())/self.s-a;dy=(e.position().y()-self.area.y())/self.s-(self.w.screen_size()[1]-b);r=E.math.radians(rot);u=dx*E.math.cos(r)-dy*E.math.sin(r);v=dx*E.math.sin(r)+dy*E.math.cos(r);self.w.pen_points.append((u/(l['w']*z)+.5,v/(l['h']*z)+.5));self.update();return
        if not self.w.view_only and self.w.show_map.isChecked() and hasattr(self,'map_transform') and e.button()==Qt.MouseButton.LeftButton:
            box,k,ox,oy=self.map_transform
            if box.contains(e.position()):
                x=(e.position().x()-ox)/k;y=(e.position().y()-oy)/k;self.pan_x+=(self.width()/2-self.area.x()-x*self.s);self.pan_y+=(self.height()/2-self.area.y()-y*self.s);self.update();return
        pan_combo=(e.button()==Qt.MouseButton.MiddleButton) or (e.button()==Qt.MouseButton.LeftButton and (e.modifiers() & Qt.KeyboardModifier.AltModifier))
        if pan_combo:
            self.mode='pan';self.last=e.position();return
        if e.button()==Qt.MouseButton.LeftButton and not self.w.view_only:
            i=self.hit_layer(e.position())
            if i<0:return
            self.w.layers.setCurrentRow(i);self.w.checkpoint();self.mode='layer';self.last=e.position();self.raw_pose=list(self.w.pose(self.w.layer()))

    def mouseMoveEvent(self,e):
        if self.last is None:return
        d=e.position()-self.last;self.last=e.position()
        if self.mode=='pan':
            self.pan_x += d.x();self.pan_y += d.y();self.update()
        elif self.mode=='rotate' and self.w.layer():
            angle=math.atan2(e.position().y()-self.rot_center.y(),e.position().x()-self.rot_center.x());self.rot_total-=math.degrees((angle-self.rot_angle+math.pi)%(2*math.pi)-math.pi);self.rot_angle=angle;v=max(-36000,min(36000,self.rot_total))
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:v=round(v/15)*15
            self.w.edit_pose()[4]=v;self.w.fields();self.w.track.update();self.update()
        elif self.mode=='layer' and self.w.layer():
            v=self.w.edit_pose();self.raw_pose[0]+=d.x()/self.s;self.raw_pose[1]-=d.y()/self.s;v[:2]=self.raw_pose[:2]
            if self.w.snap.isChecked() and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                l=self.w.layer();hx=l['w']*v[2]/2;hy=l['h']*v[2]/2
                for axis,limit,half in [(0,self.w.screen_size()[0],hx),(1,self.w.screen_size()[1],hy)]:
                    targets=[0,limit/2,limit,half,limit-half];nearest=min(targets,key=lambda t:abs(t-v[axis]))
                    if abs(nearest-v[axis])*self.s<8:v[axis]=nearest
            self.w.fields();self.w.track.update();self.update()

    def mouseReleaseEvent(self,e):self.last=None;self.mode=None

    def wheelEvent(self,e):
        if self.w.view_only:self.zoom_by(1.12 if e.angleDelta().y()>0 else 1/1.12,e.position());return
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.12 if e.angleDelta().y()>0 else 1/1.12,e.position());return
        if self.w.layer() and not self.w.view_only:
            self.w.checkpoint();v=self.w.edit_pose();v[2]=max(.01,min(8,v[2]*(1.05 if e.angleDelta().y()>0 else 1/1.05)));self.w.fields();self.w.track.update();self.update()
        else:
            self.zoom_by(1.08 if e.angleDelta().y()>0 else 1/1.08,e.position())

    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():e.acceptProposedAction()

    def dropEvent(self,e):
        if self.w.view_only:return
        self.w.import_assets([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()],direct=True)
        e.setDropAction(Qt.DropAction.CopyAction);e.accept()

class Timeline(QWidget):
    def __init__(self,w):super().__init__();self.w=w;self.setMinimumHeight(100);self.drag_key=None
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.fillRect(self.rect(),QColor('#191b24'));x0, span = self.ruler()
        divisions = max(2, min(10, int(span / 64)))
        for i in range(divisions + 1):
            x=x0+span*i/divisions;p.setPen(QColor('#323440'));p.drawLine(QPointF(x,20),QPointF(x,self.height()));p.setPen(QColor('#a8a6bb'));p.drawText(QRectF(x-46,0,92,20),Qt.AlignmentFlag.AlignCenter, f'{self.w.a.currentText().upper()} · 0' if i==0 else f'{self.w.b.currentText().upper()} · {self.w.p["duration"]:.2f}' if i==divisions else f'{self.w.p["duration"]*i/divisions:.2f}')
        for i,l in enumerate(self.w.p['layers']):
            y=34+i*25
            if i==self.w.sel:p.fillRect(QRectF(0,y-11,self.width(),24),QColor('#352d45'))
            p.setPen(QColor('#ded8eb'));p.drawText(QRectF(8,y-11,x0-12,24),Qt.AlignmentFlag.AlignVCenter,p.fontMetrics().elidedText(l['name'], Qt.TextElideMode.ElideRight, x0-12));p.setPen(QPen(QColor('#73628e'),3));p.drawLine(QPointF(x0,y),QPointF(x0+span,y))
            if l.get('frames'):
                length=len(l['frames'])/l.get('video_fps',12);fraction=min(1,length/self.w.p['duration']);p.fillRect(QRectF(x0,y-9,span*fraction,18),QColor('#546986'));p.setPen(QColor('#fff'));p.drawText(QRectF(x0+8,y-9,max(0,span*fraction-16),18),Qt.AlignmentFlag.AlignCenter,f'VIDEO · {length:.2f} s')
            for t in [0,1]+[float(k) for k in l.get('keys',{}).get(self.w.transition(),{})]:
                x=x0+t*span;p.save();p.translate(x,y);p.rotate(45);p.fillRect(QRectF(-4,-4,8,8),QColor('#c9b9ef'));p.restore()
        p.setPen(QPen(QColor('#e6d9ff'),2));x=x0+self.w.t*span;p.drawLine(QPointF(x,20),QPointF(x,self.height()));p.end()
    def ruler(self):
        label_width = min(145, max(64, self.width() // 4))
        return label_width, max(1, self.width() - label_width - 44)

    def mousePressEvent(self,e):
        i=int((e.position().y()-22)//25)
        if 0<=i<len(self.w.p['layers']):self.w.layers.setCurrentRow(i)
        self.drag_key=None
        if not self.w.view_only and 0<=i<len(self.w.p['layers']):
            keys=self.w.p['layers'][i].get('keys',{}).get(self.w.transition(),{});x0,span=self.ruler()
            if keys:
                k=min(keys,key=lambda k:abs(x0+float(k)*span-e.position().x()))
                if abs(x0+float(k)*span-e.position().x())<9:self.w.checkpoint();self.drag_key=(keys,k)
        self.seek(e)
    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            if self.drag_key:
                keys,k=self.drag_key;x0,span=self.ruler();n=str(round(max(.001,min(.999,(e.position().x()-x0)/span)),3))
                if n!=k and n not in keys:keys[n]=keys.pop(k);self.drag_key=(keys,n);self.update()
            self.seek(e)
    def mouseReleaseEvent(self,e):self.drag_key=None
    def seek(self,e):
        x0, span = self.ruler()
        value = int(1000 * max(0, min(1, (e.position().x() - x0) / span)))
        self.w.slider.setValue(value)
        self.w.scrub(value)

class Studio(QMainWindow):
    ffmpeg_path=staticmethod(ffmpeg_path)
    def __init__(self):
        super().__init__();self.p=fresh();self.sel=-1;self.t=0;self.preview=True;self.view_only=False;self.history=[];self.future=[];self.jobs=queue.Queue();self.busy=False;self.last_export='';self.pen_points=None;self.layer_icons={}
        self.setWindowTitle('Tendies Studio 8.0 • Workspace Redesign')
        self.resize(1280, 800)
        self.setDockOptions(QMainWindow.DockOption.AllowTabbedDocks |
                            QMainWindow.DockOption.AllowNestedDocks)
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.build_workspace()
        self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.timeout.connect(self.tick);self.poller=QTimer(self);self.poller.timeout.connect(self.poll);self.poller.start(100);self.auto=QTimer(self);self.auto.timeout.connect(self.autosave);self.auto.start(60000)
        for key,fn in [('Escape',self.cancel_pen),('Ctrl+Z',self.undo),('Ctrl+Y',self.redo),('Ctrl+S',self.save),('Ctrl+O',self.open),('Ctrl+0',lambda:self.canvas.center_view(True)),('Ctrl+=',lambda:self.canvas.zoom_by(1.12)),('Ctrl+-',lambda:self.canvas.zoom_by(1/1.12)),('F11',lambda:self.showNormal() if self.isFullScreen() else self.showFullScreen())]:
            ac=QAction(self);ac.setProperty("shortcut_name",key);ac.setShortcut(QKeySequence(key));ac.triggered.connect(fn);self.addAction(ac)
        self.mode_switch.currentIndexChanged.connect(self.switch_mode)
        self.device.currentTextChanged.connect(self.change_device)
        self.update_device()
        self.refresh()
        self.update_zoom_label()
        self.dual_timer = QTimer(self)
        self.dual_timer.timeout.connect(lambda: self.dual.update() if self.dual.isVisible() else None)
        self.dual_timer.start(250)
        PU.tools(self)
        self.init_assets()
        self.release_menu()
        self.phone_action = QAction(self)
        self.phone_action.setShortcut(QKeySequence('F6'))
        self.phone_action.triggered.connect(self.phone_preview)
        self.addAction(self.phone_action)
        self.restore_workspace()
        self.statusBar().showMessage(tr('Ctrl+Wheel = zoom, Alt+Drag = pan'))
        try:
            vals=json.loads((Path.home()/".xsibn-shortcuts.json").read_text());actions=[a for a in self.actions() if a.property("shortcut_name")]
            if len(vals)==len(actions):
                for a,v in zip(actions,vals):a.setShortcut(QKeySequence(v))
        except (OSError,ValueError):pass
    def build_workspace(self):
        self.edit_controls = []
        self.edit_buttons = []
        file_menu = self.menuBar().addMenu(tr('Файл'))
        project_bar = self.workspace_toolbar('projectToolbar', 'Проект')
        for label, callback in [
            ('Новый', self.new), ('Открыть', self.open), ('Сохранить', self.save),
        ]:
            project_bar.addAction(file_menu.addAction(tr(label), callback))
        file_menu.addAction(tr('Показать файл' if WINDOWS else 'AirDrop'), self.airdrop)
        project_bar.addSeparator()

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(6, 5, 6, 5)
        self.mode_switch = QComboBox()
        self.mode_switch.addItems([tr('Редактирование'), tr('Предпросмотр')])
        project_bar.addWidget(self.mode_switch)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        project_bar.addWidget(spacer)
        phone = project_bar.addAction('iPhone', self.phone_preview)
        phone.setToolTip(tr('Интерактивный предпросмотр iPhone (F6)'))
        export = project_bar.addAction(tr('Экспорт .tendies'), self.export)
        project_bar.widgetForAction(export).setObjectName('primary')

        self.workspace_menu = self.menuBar().addMenu(tr('Окна'))
        layers_dock, layers_layout = self.workspace_dock('layersDock', 'Слои', Qt.DockWidgetArea.LeftDockWidgetArea)
        self.layers = LayerList(self)
        self.layers.setIconSize(QSize(26, 26))
        self.layers.setMinimumWidth(124)
        layers_layout.addWidget(self.layers, 1)
        self.layers.currentRowChanged.connect(self.select)
        self.layers.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.layers.customContextMenuRequested.connect(self.layer_menu)
        self.btn(layers_layout, tr('＋ Импорт файлов'), self.choose_media)
        self.menu_button(layers_layout, 'Добавить слой', [
            ('＋ Изображение', self.add),
            ('＋ Видео / GIF', self.video), ('＋ Текст', self.text),
            ('＋ Фигура / градиент', self.shape), ('Импорт .tendies', self.import_tendies),
            ('Частицы', self.add_particles),
        ])
        layer_actions = QHBoxLayout()
        layers_layout.addLayout(layer_actions)
        for label, hint, callback in [
            ('↑', 'Выше', lambda: self.move(1)), ('↓', 'Ниже', lambda: self.move(-1)),
            ('○', 'Скрыть / показать', self.hide), ('×', 'Удалить', self.delete),
        ]:
            self.btn(layer_actions, label, callback).setToolTip(tr(hint))
        self.edit_controls.append(layers_dock.widget())

        self.state = QComboBox(self)
        self.state.addItems(E.STATES)
        self.state.hide()
        self.canvas = Canvas(self)
        self.canvas.setMinimumSize(142, 128)
        self.canvas.setToolTip(tr('Ctrl+Wheel: zoom · Alt+Drag: pan · круглая ручка: поворот · Shift: шаг 15°'))
        self.dual = Dual(self)
        self.dual.setMinimumSize(142, 128)
        self.dual.hide()
        view_menu = self.menuBar().addMenu(tr('Вид'))
        self.addToolBarBreak()
        canvas_bar = self.workspace_toolbar('canvasToolbar', 'Холст')
        for attr, label, checked in [
            ('clock', 'Часы / Depth', True), ('show_overscan', 'Overscan', True),
            ('show_guides', 'Grid', True), ('show_safe', 'Safe', True),
            ('show_lock', 'Lock', True), ('show_cutout', 'Вырез', True),
            ('show_path', 'Motion path', False), ('show_map', 'Мини-карта', True),
            ('snap', 'Snap', True),
        ]:
            action = view_menu.addAction(tr(label))
            action.setCheckable(True)
            action.setChecked(checked)
            action.toggled.connect(lambda _: (self.canvas.update(), self.dual.update()))
            setattr(self, attr, action)
            canvas_bar.addAction(action)
        self.edit_controls.append(self.snap)
        canvas_bar.addSeparator()
        canvas_bar.addAction(view_menu.addAction(tr('Два экрана'), self.toggle_dual))
        actual_size = view_menu.addAction('1:1', self.canvas.actual_size)
        center_view = view_menu.addAction(tr('По центру'), lambda: self.canvas.center_view(False))

        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.dual, 1)
        footer = QHBoxLayout()
        layout.addLayout(footer)
        self.resolution = QLabel()
        self.resolution.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        footer.addWidget(self.resolution, 1)
        self.btn(footer, '−', lambda: self.canvas.zoom_by(1/1.12))
        self.zoom_info = QLabel('100%')
        footer.addWidget(self.zoom_info)
        self.btn(footer, '+', lambda: self.canvas.zoom_by(1.12))
        self.btn(footer, 'Fit', self.canvas.fit_view)
        for action in (actual_size, center_view):
            button = QToolButton()
            button.setDefaultAction(action)
            footer.addWidget(button)

        properties, side = self.workspace_dock('propertiesDock', 'Свойства', Qt.DockWidgetArea.RightDockWidgetArea)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        side.addWidget(scroll)
        inspector = QWidget()
        scroll.setWidget(inspector)
        sections = QVBoxLayout(inspector)
        sections.setContentsMargins(2, 2, 2, 2)
        self.layer_properties, form = self.property_section(sections, 'Слой')
        self.name = QLineEdit()
        form.addRow(tr('Название'), self.name)
        self.group = QComboBox()
        self.group.addItems(E.GROUPS)
        form.addRow(tr('Группа'), self.group)
        self.photo_button = self.btn(form, tr('Редактор фото'), self.edit_photo)
        self.video_button = self.btn(form, tr('Монтаж видео'), self.edit_video)
        self.mask_button = self.btn(form, tr('Автомаска'), lambda: PU.ai(self))
        self.btn(form, tr('Эффекты'), self.edit_effects)
        self.btn(form, tr('Вписать слой'), lambda: self.fit_layer(False))
        self.menu_button(form, 'Инструменты', [
            ('Заполнить экран', lambda: self.fit_layer(True)), ('Центр слоя', self.center_layer),
            ('Копировать позу', self.copy_pose), ('Перо: начать', self.start_pen),
            ('Замкнуть', self.finish_pen), ('Убрать маску', self.clear_mask),
        ])
        self.transform_properties, form = self.property_section(sections, 'Трансформация')
        self.spins = {}
        for key, label, lo, hi, step in [
            ('x', 'X', -5000, 5000, 1), ('y', 'Y', -5000, 5000, 1),
            ('scale', 'Масштаб', .01, 8, .05), ('opacity', 'Opacity', 0, 1, .05),
            ('rotation', 'Поворот °', -36000, 36000, 1),
        ]:
            spin = QDoubleSpinBox()
            spin.setRange(lo, hi)
            spin.setDecimals(3)
            spin.setSingleStep(step)
            self.spins[key] = spin
            form.addRow(tr(label), spin)
        self.ease = QComboBox()
        self.ease.addItems(['smooth', 'linear', 'in', 'out', 'bezier'])
        form.addRow('Easing', self.ease)
        self.ease.currentTextChanged.connect(self.change_ease)
        self.btn(form, tr('Применить / Key'), self.apply)
        project_section, form = self.property_section(sections, 'Проект', expanded=False)
        self.title = QLineEdit(self.p['name'])
        form.addRow(tr('Название'), self.title)
        self.title.editingFinished.connect(self.sync)
        self.params = {}
        for key, label, lo, hi in [
            ('duration', 'Секунды', .05, 60), ('damping', 'Damping', .1, 1000),
            ('stiffness', 'Stiffness', .1, 5000),
        ]:
            spin = QDoubleSpinBox()
            spin.setRange(lo, hi)
            spin.setValue(self.p[key])
            spin.setDecimals(2)
            spin.valueChanged.connect(self.sync)
            self.params[key] = spin
            form.addRow(tr(label), spin)
        self.btn(form, tr('Цвет фона'), self.bg)
        _, form = self.property_section(sections, 'Устройство')
        self.device = QComboBox()
        self.device.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.device.setMinimumContentsLength(8)
        self.device.addItems(D.PRESETS)
        form.addRow(self.device)
        self.model = QComboBox()
        self.model.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.model.setMinimumContentsLength(8)
        self.model.setToolTip(tr('Точная модель iPhone'))
        self.model.currentTextChanged.connect(self.change_preview_model)
        form.addRow(self.model)
        sections.addStretch()
        self.edit_controls.extend([self.layer_properties, self.transform_properties, project_section, self.device])

        timeline, bottom = self.workspace_dock('timelineDock', 'Таймлайн', Qt.DockWidgetArea.BottomDockWidgetArea)
        controls = QHBoxLayout()
        bottom.addLayout(controls)
        self.a = QComboBox(self)
        self.b = QComboBox(self)
        for box in (self.a, self.b):
            box.addItems(E.STATES)
            box.hide()
        self.b.setCurrentText('Home')
        self.transition_label = self.btn(controls, 'LOCK → HOME', self.pick_transition)
        self.transition_label.setToolTip(tr('Другой переход'))
        for icon, hint, callback in [
            (QStyle.StandardPixmap.SP_MediaPlay, 'Play', self.play),
            (QStyle.StandardPixmap.SP_MediaStop, 'Stop', self.stop),
            (QStyle.StandardPixmap.SP_MediaSkipBackward, 'Previous frame', lambda: self.step_frame(-1)),
            (QStyle.StandardPixmap.SP_MediaSkipForward, 'Next frame', lambda: self.step_frame(1)),
        ]:
            button = self.btn(controls, '', callback)
            button.setIcon(self.style().standardIcon(icon))
            button.setToolTip(tr(hint))
            button.setAccessibleName(tr(hint))
        controls.addStretch()
        self.time_label = QLabel('0.00 s')
        controls.addWidget(self.time_label)
        self.loop = QCheckBox('Loop')
        controls.addWidget(self.loop)
        self.key_button = self.btn(controls, '+ Key', self.apply)
        self.key_button.setToolTip('Add key')
        self.edit_buttons.append(self.key_button)
        timeline_tools = QHBoxLayout()
        bottom.addLayout(timeline_tools)
        for label, caption, callback in [
            ('|◀', 'Начало | 0', lambda: self.go_time(0)),
            ('▶|', 'Конец | →', lambda: self.go_time(1000)),
        ]:
            button = self.btn(timeline_tools, label, callback)
            button.setToolTip(tr(caption))
            button.setAccessibleName(tr(caption))
        for label, callback in [
            ('График', self.graph), ('Видео → длительность', self.match_video),
            ('− Key', self.del_key), ('Отменить', self.undo), ('Повторить', self.redo),
        ]:
            self.edit_buttons.append(self.btn(timeline_tools, tr(label), callback))
        timeline_tools.addStretch()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.valueChanged.connect(self.scrub)
        bottom.addWidget(self.slider)
        self.track = Timeline(self)
        tracks = QScrollArea()
        tracks.setMinimumHeight(66)
        tracks.setWidgetResizable(True)
        tracks.setWidget(self.track)
        bottom.addWidget(tracks, 1)
        self.a.currentTextChanged.connect(self.transition_change)
        self.b.currentTextChanged.connect(self.transition_change)
        self.resizeDocks([layers_dock, properties], [170, 212], Qt.Orientation.Horizontal)
        self.resizeDocks([timeline], [182], Qt.Orientation.Vertical)

    def workspace_toolbar(self, name, title):
        bar = QToolBar(tr(title), self)
        bar.setObjectName(name)
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, bar)
        return bar

    def workspace_dock(self, name, title, area):
        dock = QDockWidget(tr(title), self)
        dock.setObjectName(name)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(6, 4, 6, 5)
        layout.setSpacing(4)
        dock.setWidget(panel)
        self.addDockWidget(area, dock)
        self.workspace_menu.addAction(dock.toggleViewAction())
        return dock, layout

    def menu_button(self, layout, title, actions):
        button = QPushButton(tr(title))
        menu = QMenu(button)
        for label, callback in actions:
            menu.addAction(tr(label), callback)
        button.setMenu(menu)
        if isinstance(layout, QFormLayout):
            layout.addRow(button)
        else:
            layout.addWidget(button)
        return button

    def property_section(self, layout, title, expanded=True):
        section = QWidget()
        vertical = QVBoxLayout(section)
        vertical.setContentsMargins(0, 0, 0, 4)
        toggle = QToolButton()
        toggle.setText(tr(title))
        toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        toggle.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        toggle.setCheckable(True)
        vertical.addWidget(toggle)
        content = QWidget()
        form = QFormLayout(content)
        form.setContentsMargins(4, 2, 4, 2)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        vertical.addWidget(content)

        def set_expanded(opened):
            toggle.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
            content.setVisible(opened)

        toggle.toggled.connect(set_expanded)
        toggle.setChecked(expanded)
        set_expanded(expanded)
        layout.addWidget(section)
        return section, form

    def restore_workspace(self):
        self.workspace_settings = QSettings('XSIBN', 'Tendies Studio')
        self.default_workspace = self.saveState(8)
        self.workspace_menu.addSeparator()
        self.workspace_menu.addAction(tr('Сбросить рабочее пространство'), self.reset_workspace)
        geometry = self.workspace_settings.value('workspace/geometry', type=QByteArray)
        state = self.workspace_settings.value('workspace/docks', type=QByteArray)
        if geometry:
            self.restoreGeometry(geometry)
        if state and not self.restoreState(state, 8):
            self.reset_workspace()

    def reset_workspace(self):
        self.restoreState(self.default_workspace, 8)
        self.workspace_settings.remove('workspace/docks')

    def closeEvent(self, event):
        super().closeEvent(event)
        if event.isAccepted():
            self.workspace_settings.setValue('workspace/geometry', self.saveGeometry())
            self.workspace_settings.setValue('workspace/docks', self.saveState(8))

    def phone_preview(self):
        self.sync();self.stop();PhoneDialog(self,self.p).exec();self.update_device();self.canvas.update();self.dual.update()
    def release_menu(self):
        help_menu=self.menuBar().addMenu('Help / Справка')
        help_menu.addAction('About / О программе',self.about_release)
        help_menu.addAction('Quick start / Инструкция',lambda:self.open_release_file('QUICKSTART_'+LANGUAGE.upper()+'.md'))
        help_menu.addAction('Third-party notices / Лицензии',lambda:self.open_release_file('THIRD_PARTY_NOTICES.md'))
        lang=self.menuBar().addMenu('Language / Язык')
        for name,code in [('English','en'),('Русский','ru')]:
            action=lang.addAction(name);action.setCheckable(True);action.setChecked(code==LANGUAGE);action.triggered.connect(lambda checked,c=code:self.change_language(c))
    def change_language(self,code):
        try:set_language(code)
        except OSError as e:self.error(e);return
        QMessageBox.information(self,'Language / Язык','Restart the application to apply the language. Save your project first. / Перезапусти приложение для смены языка, предварительно сохрани проект.')
    def open_release_file(self,name):
        path=DOCS/name
        if path.is_file():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:self.error('File not found: '+name)
    def about_release(self):
        d=QMessageBox(self);d.setWindowTitle('Tendies Studio');d.setIconPixmap(QPixmap(str(ASSETS/'icon.png')).scaled(96,96,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));d.setText('Tendies Studio 8.0 • Workspace Redesign');d.setInformativeText('Publisher: XSIBN\nNative iOS export • Windows / Linux\nUnofficial editor; not affiliated with Apple.\nPython, Qt and FFmpeg are bundled in the Windows build.\nKnown issue: iOS dark/tinted appearance may flicker.');d.exec()
    def init_assets(self):
        self.asset_dock, layout = self.workspace_dock('assetsDock', 'Ресурсы', Qt.DockWidgetArea.LeftDockWidgetArea)
        self.asset_list = ResourceList(self)
        self.asset_list.setMinimumWidth(140)
        layout.addWidget(self.asset_list)
        self.btn(layout, tr('＋ Импорт файлов'), self.choose_assets)
        self.btn(layout, tr('Добавить выбранные в сцену'), self.add_assets)
        self.btn(layout, tr('Удалить из ресурсов'), self.remove_assets)
        self.edit_controls.append(self.asset_dock.widget())
        self.asset_list.reload()
        self.asset_dock.hide()
    def choose_assets(self):
        paths,_=QFileDialog.getOpenFileNames(self,tr('Импорт ресурсов'),'',tr('Медиа (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.mp4 *.mov *.mkv *.webm *.gif *.avi *.m4v);;Все файлы (*)'))
        self.import_assets(paths)
    def choose_media(self):
        paths,_=QFileDialog.getOpenFileNames(self,tr('Добавить файлы в сцену'),'',tr('Медиа (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.mp4 *.mov *.mkv *.webm *.gif *.avi *.m4v);;Все файлы (*)'))
        self.import_assets(paths,direct=True)
    def video_quality(self):
        # Shared settings for file dialog and drag-and-drop video imports.
        d=QDialog(self);d.setWindowTitle('Video quality / Качество видео');v=QVBoxLayout(d);form=QFormLayout();v.addLayout(form)
        fps=QComboBox();fps.addItems(['12','24','30','60']);fps.setCurrentText('30');form.addRow('FPS',fps)
        res=QComboBox();res.addItems(['Compact (540 × 1170)','Balanced (720 × 1560)','Native device pixels']);res.setCurrentIndex(1);form.addRow('Resolution / Разрешение',res)
        dur=QDoubleSpinBox();dur.setRange(.1,10);dur.setDecimals(2);dur.setValue(3);form.addRow('Clip seconds / Секунды',dur)
        info=QLabel();info.setWordWrap(True);v.addWidget(info)
        native=D.spec(self.p)[2:4];boxes=[(540,1170),(720,1560),native]
        def update(*_):
            w,h=boxes[res.currentIndex()];n=round(dur.value()*int(fps.currentText()));info.setText(f'Up to {n} frames · {w} × {h} max · {n*w*h*4/1024**2:.0f} MiB RGBA before compression. Source is never enlarged; higher FPS may repeat source frames. iOS memory and actual FPS are not guaranteed.')
        fps.currentIndexChanged.connect(update);res.currentIndexChanged.connect(update);dur.valueChanged.connect(update);update()
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);v.addWidget(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return None
        return int(fps.currentText()),boxes[res.currentIndex()],dur.value()
    def import_assets(self,paths,direct=False):
        if self.busy or self.view_only:return
        files=R.collect(paths)
        if not files:
            self.statusBar().showMessage(tr('Нет поддерживаемых файлов'));return
        ff=ffmpeg_path();project=self.p
        quality=self.video_quality() if any(f.suffix.lower() in R.VIDEOS for f in files) else (30,(720,1560),3)
        if quality is None:return
        def work():
            assets=[];errors=[]
            for f in files:
                try:
                    asset=R.load(f,ff,*quality);E.video_budget([*assets,asset]);assets.append(asset)
                except Exception as e:errors.append(f'{f.name}: {e}')
            return project,assets,errors
        self.job('direct_assets' if direct else 'assets',work)
    def add_assets(self):
        if self.view_only or self.busy:return
        ids={i.data(Qt.ItemDataRole.UserRole) for i in self.asset_list.selectedItems()};assets=[a for a in self.p.get('assets',[]) if a['id'] in ids]
        if not assets:return
        self.checkpoint();had_video=any(l.get('frames') for l in self.p['layers']);new=[R.instantiate(a,self.screen_size()) for a in assets];self.p['layers'].extend(new);self.sel=len(self.p['layers'])-1
        if not had_video and any(l.get('frames') for l in new):self.params['duration'].setValue(max(len(l['frames'])/l['video_fps'] for l in new if l.get('frames')))
        self.refresh()
    def remove_assets(self):
        if self.view_only or self.busy:return
        ids={i.data(Qt.ItemDataRole.UserRole) for i in self.asset_list.selectedItems()}
        if ids:self.checkpoint();self.p['assets']=[a for a in self.p.get('assets',[]) if a['id'] not in ids];self.asset_list.reload()
    def reset_transition(self):
        if not self.p.get('manual_ios_states'):
            for box,value in ((self.a,'Lock'),(self.b,'Home')):
                box.blockSignals(True);box.setCurrentText(value);box.blockSignals(False)
            self.transition_label.setText('LOCK → HOME')
    def sync_states(self):
        E.sync_ios_inplace(self.p)
    def switch_mode(self,index):
        self.view_only=bool(index);self.pen_points=None;self.canvas.last=None;self.canvas.mode=None
        self.timer.stop();self.preview=self.view_only or self.preview;self.canvas.fit_view()
        for w in self.edit_controls+self.edit_buttons:w.setEnabled(not self.view_only)

        self.fields();self.canvas.update();self.track.update()
        self.statusBar().showMessage(tr('Предпросмотр: монтаж заблокирован') if self.view_only else tr('Редактирование: состояния и ключевые кадры'))
    def layer_menu(self,pos):
        if self.view_only or self.busy:return
        item=self.layers.itemAt(pos)
        if item is None:return
        self.layers.setCurrentItem(item)
        menu=QMenu(self)
        for text,fn in [(tr('Автомаска'),lambda:PU.ai(self)),(tr('Восстановить оригинал'),self.restore_mask_image),(tr('Дублировать'),self.duplicate),(tr('Скрыть / показать'),self.hide),(tr('Эффекты'),self.edit_effects),(tr('Удалить'),self.delete)]:menu.addAction(text,fn)
        if self.layer() and self.layer().get('frames'):menu.addAction(tr('Монтаж видео'),self.edit_video)
        elif self.layer() and not self.layer().get('particles'):menu.addAction(tr('Редактор фото'),self.edit_photo)
        menu.exec(self.layers.viewport().mapToGlobal(pos))
    def restore_mask_image(self):
        l=self.layer()
        if self.busy or self.view_only or not l or 'original_image' not in l:return
        self.checkpoint();l['image']=l.pop('original_image');self.canvas.cache.clear();self.refresh()
    def edit_photo(self):
        if self.busy or self.view_only:return
        l=self.layer()
        if not l or l.get('frames') or l.get('particles'):return self.error(tr('Выбери слой изображения'))
        self.timer.stop()
        try:
            d=PhotoDialog(self,l)
            if not d.exec():return
            updated=dict(l);photo_edit.apply(updated,d.source,d.settings())
        except Exception as exc:return self.error(str(exc))
        self.checkpoint();l.clear();l.update(updated);self.canvas.cache.clear();self.refresh()
    def edit_video(self):
        if self.busy or self.view_only:return
        l=self.layer()
        if not l or not l.get('frames'):return self.error(tr('Выбери слой видео / GIF'))
        self.timer.stop();d=VideoDialog(self,l)
        if not d.exec():return
        if d.still_frame is None:
            frames,fps=d.result_values()
            try:E.video_budget([dict(x,frames=frames) if x is l else x for x in self.p['layers']])
            except ValueError as exc:return self.error(exc)
        self.checkpoint()
        if d.still_frame is not None:l['image']=d.still_frame;l.pop('frames',None)
        else:
            l['frames'],l['video_fps']=frames,fps;l['image']=frames[0]
            if d.match_duration.isChecked():self.params['duration'].setValue(len(frames)/fps)
        self.canvas.cache.clear();self.refresh()
        if l.get('frames') and QMessageBox.question(self,tr('Видео'),tr('Сохранить смонтированный клип отдельно в MP4?'))==QMessageBox.StandardButton.Yes:
            f=QFileDialog.getSaveFileName(self,tr('Экспорт видео'),l['name']+'.mp4','MP4 (*.mp4)')[0]
            if f:
                if not f.lower().endswith('.mp4'):f+='.mp4'
                ff=ffmpeg_path()
                if not ff:return self.error(tr('FFmpeg не найден'))
                frames=list(l['frames']);fps=l['video_fps'];self.job('clip',lambda:(write_mp4(ff,frames,fps,f),f)[1])
    def screen_size(self):return D.size(self.p)
    def update_device(self):
        self.device.blockSignals(True);self.device.setCurrentText(self.p.get("device",D.DEFAULT));self.device.blockSignals(False)
        profile=default_profile(self.p);self.p['preview_model']=profile.name
        self.model.blockSignals(True);self.model.clear();self.model.addItems([v.name for v in profiles_for_device(self.p.get('device',D.DEFAULT))]);self.model.setCurrentText(profile.name);self.model.blockSignals(False)
        w,h,pw,ph,_=D.spec(self.p)
        self.resolution.setText(f"{pw} × {ph} px")
        self.resolution.setToolTip(f"{pw} × {ph} px  ·  {w} × {h} pt")
    def change_preview_model(self,name):
        if not name or name==self.p.get('preview_model'):return
        self.p['preview_model']=name;self.canvas.update();self.dual.update()
    def change_device(self,device):
        if self.busy:
            self.update_device();return
        self.checkpoint();self.stop();self.pen_points=None;D.change(self.p,device);self.update_device();self.canvas.fit_view();self.refresh();self.dual.update()
    def toggle_dual(self):
        active=self.dual.isHidden();self.dual.setVisible(active);self.canvas.setVisible(not active);self.dual.update()
    def add_particles(self):
        l=self.layer();existing=l.get('particles') if l else None;d=ParticleDialog(self,existing)
        if d.exec():
            f=d.result_values()
            if existing:self.checkpoint();l['particles']=f;self.refresh()
            else:
                data=F.particles(f['kind'],f['count'],f['seed'],f['speed'],f['size'],0);l=E.make_layer(base64.b64decode(data),f['kind'],self.screen_size());l['particles']=f;l['w'],l['h']=self.screen_size();l['group']='Foreground';l['poses']={k:[*[v/2 for v in self.screen_size()],1,1] for k in E.STATES};self.append(l)
    def edit_effects(self):
        l=self.layer()
        if not l:return self.error(tr('Выбери слой'))
        d=EffectDialog(self,l)
        if d.exec():self.checkpoint();l['effects']=d.result_values();self.refresh()
    def start_pen(self):
        if not self.layer():return self.error(tr('Выбери слой'))
        self.stop();self.dual.hide();self.canvas.show();self.pen_points=[];self.pen_id=self.layer()['id'];self.statusBar().showMessage(tr('Перо: кликай по контуру слоя, затем нажми Замкнуть'))
    def finish_pen(self):
        if self.pen_points is None:return
        if len(self.pen_points)<3:return self.error(tr('Нужно минимум три точки'))
        l=self.layer()
        if not l or l['id']!=self.pen_id:self.pen_points=None;return self.error(tr('Выбран другой слой'))
        self.checkpoint();l['mask']=self.pen_points;self.pen_points=None;self.refresh()
    def cancel_pen(self):
        self.pen_points=None;self.canvas.update()
    def clear_mask(self):
        self.pen_points=None
        if self.layer():self.checkpoint();self.layer().pop('mask',None);self.refresh()
    def btn(self,l,text,fn,primary=False):
        b=QPushButton(text);b.clicked.connect(fn);b.setObjectName('primary' if primary else '');l.addRow(b) if isinstance(l,QFormLayout) else l.addWidget(b);return b
    def update_zoom_label(self):
        if hasattr(self,'zoom_info'):self.zoom_info.setText(f'{int(round(self.canvas.zoom*100))}% Fit')
    def layer(self):return self.p['layers'][self.sel] if 0<=self.sel<len(self.p['layers']) else None
    def checkpoint(self):self.history.append(copy.deepcopy(self.p));self.history=self.history[-25:];self.future.clear()
    def restore(self,p):self.pen_points=None;self.p=p;[E.normalize_rotation(l) for l in p['layers']];self.p.setdefault("device",D.DEFAULT);self.sync_states();self.update_device();self.sel=-1;self.preview=True;self.t=0;self.slider.blockSignals(True);self.slider.setValue(0);self.slider.blockSignals(False);self.timer.stop();self.reset_transition();self.title.setText(p['name']);[v.blockSignals(True) for v in self.params.values()];[v.setValue(p[k]) for k,v in self.params.items()];[v.blockSignals(False) for v in self.params.values()];self.refresh();self.update_zoom_label()
    def undo(self):
        if self.view_only:return
        if self.history:self.future.append(copy.deepcopy(self.p));self.restore(self.history.pop())
    def redo(self):
        if self.view_only:return
        if self.future:self.history.append(copy.deepcopy(self.p));self.restore(self.future.pop())
    def refresh(self):
        self.sync_states()
        if hasattr(self,"asset_list"):self.asset_list.reload()
        self.layers.blockSignals(True);self.layers.clear()
        icons = {}
        for layer in self.p['layers']:
            hidden = layer.get('hidden', False)
            item = QListWidgetItem(('○  ' if hidden else '●  ') + layer['name'])
            item.setToolTip(f"{layer['name']} · {layer['group']}")
            frames = layer.get('frames')
            source = layer.get('image') or (frames[0] if frames else None)
            if source:
                image, icon = self.layer_icons.get(layer['id'], (None, None))
                if image is not source:
                    pixmap = QPixmap()
                    try:
                        pixmap.loadFromData(base64.b64decode(source))
                    except (ValueError, TypeError):
                        pass
                    icon = QIcon(pixmap.scaled(26, 26, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation)) if not pixmap.isNull() else QIcon()
                icons[layer['id']] = (source, icon)
                item.setIcon(icon)
            self.layers.addItem(item)
        self.layer_icons = icons
        self.layers.setCurrentRow(self.sel);self.layers.blockSignals(False);self.track.setMinimumHeight(max(100,30+25*len(self.p['layers'])));self.fields();self.canvas.update();self.track.update()
    def select(self,i):self.pen_points=None;self.sel=i;self.fields();self.canvas.update();self.track.update()
    def pick_transition(self):
        d=QDialog(self);d.setWindowTitle(tr('Состояния перехода'));f=QFormLayout(d);a=QComboBox();b=QComboBox();a.addItems(E.STATES if self.p.get('manual_ios_states') else ['Lock','Home']);b.addItems(E.STATES if self.p.get('manual_ios_states') else ['Lock','Home']);a.setCurrentText(self.a.currentText());b.setCurrentText(self.b.currentText());f.addRow(tr('Начало'),a);f.addRow(tr('Конец'),b);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);f.addRow(buttons)
        if d.exec():
            if a.currentText()==b.currentText():return self.error(tr('Выбери два разных состояния'))
            self.a.setCurrentText(a.currentText());self.b.setCurrentText(b.currentText());self.transition_label.setText(a.currentText().upper()+' → '+b.currentText().upper());self.go_time(0)
    def go_time(self,v):
        self.timer.stop();self.slider.setValue(v);self.scrub(v)
    def graph(self):
        l=self.layer()
        if not l or self.view_only:return
        d=GraphDialog(self,l)
        if d.exec():
            self.checkpoint();l['bezier']=list(d.curve.points);l['ease']='bezier';self.refresh()
    def match_video(self):
        l=self.layer()
        if not l or not l.get('frames') or self.view_only:return
        self.checkpoint();self.params['duration'].setValue(len(l['frames'])/l.get('video_fps',12));self.refresh()
    def transition(self):return self.a.currentText()+'>'+self.b.currentText()
    def pose(self,l):return E.pose_at(l,self.a.currentText(),self.b.currentText(),self.t) if self.preview else l['poses'][self.state.currentText()]
    def edit_pose(self):
        l=self.layer()
        if not self.preview:return l['poses'][self.state.currentText()]
        if self.t<=0:return l['poses'][self.a.currentText()]
        if self.t>=1:return l['poses'][self.b.currentText()]
        v=list(self.pose(l));return l.setdefault('keys',{}).setdefault(self.transition(),{}).setdefault(str(round(self.t,3)),v)
    def fields(self):
        self.sync_states()
        l=self.layer()
        self.layer_properties.setVisible(bool(l))
        self.transform_properties.setVisible(bool(l))
        self.video_button.setVisible(bool(l and l.get('frames')))
        self.photo_button.setVisible(bool(l and not l.get('frames') and not l.get('particles')))
        self.mask_button.setVisible(bool(l and not l.get('frames') and not l.get('particles')))
        self.key_button.setEnabled(bool(l) and not self.view_only)
        self.time_label.setText(f"{self.t * self.p['duration']:.2f} s")
        if not l:return
        self.name.setText(l['name']);self.group.setCurrentText(l['group']);self.ease.blockSignals(True);self.ease.setCurrentText(l.get('ease','smooth'));self.ease.blockSignals(False)
        for k,v in zip(('x','y','scale','opacity','rotation'),self.pose(l)):self.spins[k].setValue(v)
    def apply(self):
        if self.view_only:return
        l=self.layer()
        if not l:return
        self.checkpoint();v=[self.spins[k].value() for k in ('x','y','scale','opacity','rotation')];l['name']=self.name.text();l['group']=self.group.currentText()
        if self.preview and 0<self.t<1:l.setdefault('keys',{}).setdefault(self.transition(),{})[str(round(self.t,3))]=v
        else:l['poses'][self.a.currentText() if self.preview and self.t==0 else self.b.currentText() if self.preview else self.state.currentText()]=v
        self.refresh()
    def fit_layer(self,cover=False):
        l=self.layer()
        if not l or self.view_only:return
        self.checkpoint();v=self.edit_pose();w,h=self.screen_size();v[:3]=[w/2,h/2,min(8,max(.01,(max if cover else min)(w/l['w'],h/l['h'])))];self.fields();self.canvas.update()
    def center_layer(self):
        l=self.layer()
        if not l or self.view_only:return
        self.checkpoint();self.edit_pose()[:2]=[v/2 for v in self.screen_size()];self.fields();self.canvas.update()
    def change_ease(self,v):
        if self.layer():self.checkpoint();self.layer()['ease']=v;self.canvas.update()
    def sync(self, *_):
        self.p['name'] = self.title.text()
        self.p.update({key: spin.value() for key, spin in self.params.items()})
        self.time_label.setText(f"{self.t * self.p['duration']:.2f} s")
        self.track.update()
    def state_change(self,*_):self.preview=False;self.timer.stop();self.fields();self.canvas.update()
    def transition_change(self,*_):self.scrub(self.slider.value())
    def scrub(self,v):self.t=v/1000;self.preview=True;self.fields();self.canvas.update();self.track.update()
    def step_frame(self,d):
        self.timer.stop();self.slider.setValue(max(0,min(1000,self.slider.value()+d*max(1,round(1000/(30*self.p['duration']))))));self.scrub(self.slider.value())
    def play(self):self.mode_switch.setCurrentIndex(1);self.sync();self.start=time.monotonic();self.timer.start(16)
    def tick(self):
        t=min(1,(time.monotonic()-self.start)/self.p['duration']);self.slider.setValue(int(t*1000));self.scrub(int(t*1000))
        if t>=1:
            if self.loop.isChecked():self.start=time.monotonic()
            else:self.timer.stop()
    def stop(self):self.timer.stop();self.mode_switch.setCurrentIndex(0);self.scrub(self.slider.value())
    def del_key(self):
        if self.view_only:return
        if self.layer():
            keys=self.layer().get('keys',{}).get(self.transition(),{})
            if keys:self.checkpoint();del keys[min(keys,key=lambda k:abs(float(k)-self.t))];self.refresh()
    def copy_pose(self):
        if self.view_only:return
        if self.layer():self.checkpoint();v=list(self.pose(self.layer()));self.layer()['poses']={k:v.copy() for k in E.STATES};self.refresh()
    def error(self,e):QMessageBox.warning(self,tr('Ошибка'),str(e))
    def append(self,l):E.normalize_rotation(l);self.checkpoint();self.p['layers'].append(l);self.sel=len(self.p['layers'])-1;self.refresh()
    def add_path(self,f):
        try:self.append(E.make_layer(Path(f).read_bytes(),Path(f).stem,self.screen_size()))
        except Exception as e:self.error(e)
    def add(self):
        f=choose(self)
        if f:self.add_path(f)
    def duplicate(self):
        if self.layer():l=copy.deepcopy(self.layer());l['id']=str(E.uuid.uuid4()).upper();l['name']+=' copy';self.append(l)
    def hide(self):
        if self.layer():self.checkpoint();self.layer()['hidden']=not self.layer().get('hidden',False);self.refresh()
    def delete(self):
        if self.layer():self.checkpoint();self.p['layers'].pop(self.sel);self.sel=min(self.sel,len(self.p['layers'])-1);self.refresh()
    def move(self,d):
        if self.layer() and 0<=self.sel+d<len(self.p['layers']):self.checkpoint();a=self.p['layers'];i=self.sel;a[i],a[i+d]=a[i+d],a[i];self.sel+=d;self.refresh()
    def bg(self):
        c=QColorDialog.getColor(QColor(self.p['bg']),self)
        if c.isValid():self.checkpoint();self.p['bg']=c.name();self.canvas.update()
    def text(self):
        t,ok=QInputDialog.getText(self,tr('Текст'),tr('Надпись'))
        if not ok or not t:return
        c=QColorDialog.getColor(QColor('white'),self)
        if not c.isValid():return
        im=Image.new('RGBA',(1600,350));d=ImageDraw.Draw(im);f=font_for_text();d.text((800,175),t,font=f,fill=c.name(),anchor='mm');box=im.getbbox()
        if box:
            im=im.crop(box);l=E.make_layer(E.png(im),t,self.screen_size());l['w']=280;l['h']=280*im.height/im.width;self.append(l)
    def shape(self):
        k,ok=QInputDialog.getItem(self,tr('Фигура'),tr('Тип'),['ellipse','rectangle','gradient'],0,False)
        if not ok:return
        c=QColorDialog.getColor(QColor('#b4a7d6'),self)
        if not c.isValid():return
        im=Image.new('RGBA',(512,512));d=ImageDraw.Draw(im)
        if k=='ellipse':d.ellipse((0,0,511,511),fill=c.name())
        elif k=='rectangle':d.rectangle((0,0,511,511),fill=c.name())
        else:
            for y in range(512):d.line((0,y,511,y),fill=(c.red(),c.green(),c.blue(),255-y*255//511))
        l=E.make_layer(E.png(im),k,self.screen_size());l['w']=l['h']=180;self.append(l)
    def new(self):
        if self.view_only:return
        if QMessageBox.question(self,tr('Новый проект'),tr('Очистить текущий проект?'))==QMessageBox.StandardButton.Yes:self.checkpoint();self.restore(fresh())
    def open(self):
        if self.view_only:return
        f=choose(self,kind='project')
        if f:
            try:p=json.loads(Path(f).read_text());p.setdefault("device",D.DEFAULT);assert all(k in p for k in fresh());self.checkpoint();self.restore(p)
            except Exception as e:self.error(e)
    def save(self):
        self.sync();self.sync_states();f=choose(self,True,'project',self.p['name']+'.xsibn')
        if f:
            try:Path(f).write_text(json.dumps(self.p,ensure_ascii=False));self.statusBar().showMessage(tr('Сохранено: ')+f)
            except Exception as e:self.error(e)
    def autosave(self):
        if self.p['layers'] or self.p.get('assets'):
            try:self.sync_states();d=data_dir();d.mkdir(parents=True,exist_ok=True);p=d/'autosave.tmp';p.write_text(json.dumps(self.p,ensure_ascii=False));p.replace(d/'autosave.xsibn')
            except OSError as e:self.statusBar().showMessage(str(e))
    def import_tendies(self):
        f=choose(self,kind='tendies')
        if f:
            try:self.checkpoint();p=fresh();p['name']=Path(f).stem;p['layers']=E.import_layers(f);p['device']=E.import_device(f);self.restore(p);self.sel=0;self.refresh();self.statusBar().showMessage(tr('Импорт PNG-слоёв; неизвестные эффекты не перенесены'))
            except Exception as e:self.error(e)
    def video(self):
        if self.busy:return
        ffmpeg=ffmpeg_path()
        if not ffmpeg:self.error(tr('FFmpeg не найден. Установите FFmpeg или положите ffmpeg.exe рядом с программой.'));return
        f=choose(self,kind='video')
        if not f:return
        quality=self.video_quality()
        if quality is None:return
        screen=self.screen_size()
        def work():
            asset=R.load(f,ffmpeg,*quality);return R.instantiate(asset,screen)
        self.job('video',work)
    def job(self,k,fn):
        self.busy=True;self.statusBar().showMessage(tr('Обработка…'))
        def worker():
            try:self.jobs.put((k,fn()))
            except Exception as e:self.jobs.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:k,v=self.jobs.get_nowait()
        except queue.Empty:return
        self.busy=False
        if k in ('assets','direct_assets'):
            project,assets,errors=v
            if project is not self.p:return
            existing={a['id'] for a in self.p.get('assets',[])};new=[]
            for a in assets:
                if a['id'] not in existing:new.append(a);existing.add(a['id'])
            if k=='direct_assets' and assets:
                layers=[R.instantiate(a,self.screen_size()) for a in assets]
                self.checkpoint();had_video=any(l.get('frames') for l in self.p['layers'])
                self.p.setdefault('assets',[]).extend(new);self.p['layers'].extend(layers);self.sel=len(self.p['layers'])-1
                if not had_video and any(l.get('frames') for l in layers):self.params['duration'].setValue(max(len(l['frames'])/l['video_fps'] for l in layers if l.get('frames')))
                self.refresh();self.statusBar().showMessage(tr('Добавлено слоёв: ')+str(len(layers)))
            else:
                if new:self.checkpoint();self.p.setdefault('assets',[]).extend(new);self.asset_list.reload()
                self.statusBar().showMessage(tr('Импортировано ресурсов: ')+str(len(new)))
            if errors:self.error('\n'.join(errors))
        elif k=='error':self.error(v)
        elif k=='ai':
            project,ident,source,data=v
            if project is not self.p:return
            for l in self.p['layers']:
                if l['id']==ident and l['image']==source:self.checkpoint();l.setdefault('original_image',source);l['image']=data;self.canvas.cache.clear();self.refresh();self.statusBar().showMessage(tr('Автомаска готова'));break
        elif k=='clip':self.statusBar().showMessage(tr('MP4 сохранён: ')+v)
        elif k=='video':self.mode_switch.setCurrentIndex(0);self.append(v);self.match_video();self.go_time(0);self.statusBar().showMessage(tr('Видео: длительность сцены синхронизирована; экспорт текстур — бета'))
        else:self.last_export=v;self.statusBar().showMessage(tr('Экспорт: ')+v)
    def export(self):
        if self.busy:
            return
        self.sync()
        dialog = ExportDialog(self, self.p)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        mode, fps, scale = dialog.options()
        path = choose(self, True, 'tendies', self.p['name'] + '.tendies')
        if not path:
            return
        project = copy.deepcopy(self.p)

        def work():
            if mode in ('state', 'loop', 'pingpong'):
                prepare_video(project, fps, scale)
                E.export_video(project, path, autoreverse=mode == 'pingpong', state_driven=mode == 'state')
            else:
                E.export_v2(F.baked_project(project), path, mode == 'advanced')
            return path

        self.job('export', work)

    def airdrop(self):
        f=self.last_export or choose(self,kind='tendies')
        if not f:return
        if WINDOWS:
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(f).resolve().parent))):self.error(tr('Не удалось открыть папку'))
            return
        n,ok=QInputDialog.getText(self,'AirDrop',tr('Имя устройства Puffdrop'))
        if ok and n:
            try:subprocess.Popen([str(Path.home()/'.local/bin/puffdrop'),'send',n,f]);self.statusBar().showMessage(tr('Отправка запущена'))
            except OSError as e:self.error(e)

if __name__=='__main__':
    app=QApplication(sys.argv);app.setApplicationName('Tendies Studio');app.setApplicationVersion('8.0');app.setOrganizationName('XSIBN');app.setStyle('Fusion');app.setWindowIcon(QIcon(str(ASSETS/'icon.png')));app.setStyleSheet(STYLE);w=Studio();w.show();sys.exit(app.exec())
