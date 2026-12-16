from localization import tr, LANGUAGE, set_language
import sys, os, copy, time, subprocess, shutil, tempfile, queue, threading
from pathlib import Path
from project_paths import ASSETS, DOCS, ROOT
from job_control import JobCancelled, JobControl
import themes
import workspace_ui as UI
from PyQt6.QtCore import QItemSelectionModel, Qt, QTimer, QRectF, QPointF, QSize, QUrl, QSettings, QByteArray
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPixmap, QImage, QAction, QActionGroup, QKeySequence, QTransform, QDesktopServices, QIcon
from PyQt6.QtWidgets import *
import engine as E
import motion as M
import motion_ui as MU
import parent_ui as Parenting
import wake_ui
import puppet_ui
import puppet
import layer_groups as LG
from image_motion import anchor_offset, retain_anchor, spun_pose, supports_spin, spin_rpm
import devices as D
from phone_preview import PhoneDialog
from phone_model import default_profile, profiles_for_device, cutout_geometry
import effects as F
import professional as P
import professional_ui as PU
import resources as R
from canvas_fx import CanvasTextures, Surfaces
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
QLabel#compositionTitle{background:#242531;color:#e4d9ff;padding:4px 8px;font-weight:600}
QTreeWidget{background:#191b24;border:0;outline:0}
QTreeWidget::item{padding:4px}
QTreeWidget::item:selected{background:#423952;color:#f5edff}
QToolButton:checked{background:#342d43;color:#e4d9ff}
QToolBar{background:#1e202a;border:0;border-bottom:1px solid #30323e;spacing:4px;padding:3px 6px}
QToolBar QToolButton{padding:3px 6px}
QToolButton#primary{background:#b4a7d6;color:#171421;font-weight:700}
QPushButton#primary:hover,QToolButton#primary:hover{background:#c9b9ef}
QLabel[previewSurface="true"]{background:#101116;border:1px solid #393b4a;border-radius:6px}
'''

WINDOWS = sys.platform == 'win32'
def read_project(path):
    # Previous Windows builds used the system code page.
    for encoding in dict.fromkeys(('utf-8-sig','locale','cp1251')):
        try:
            with Path(path).open(encoding=encoding) as stream:
                return json.load(stream)
        except UnicodeDecodeError:
            if encoding=='cp1251':raise


def write_project(path,project,*,background=False):
    path=Path(path)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,
                                         suffix='.tmp',delete=False) as stream:
            tmp=Path(stream.name)
            if background:
                encoder=json.JSONEncoder(ensure_ascii=False,separators=(',',':'))
                written=0
                for chunk in encoder.iterencode(project):
                    written+=stream.write(chunk)
                    if written>=256*1024:
                        # Give the GUI a turn between large, GIL-bound JSON strings.
                        time.sleep(.002)
                        written=0
            else:
                json.dump(project,stream,ensure_ascii=False,separators=(',',':'))
        tmp.replace(path)
        tmp=None
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)


def report_exception(kind,value,tb):
    import traceback
    try:
        folder=data_dir()
        folder.mkdir(parents=True,exist_ok=True)
        with (folder/'last-error.log').open('w',encoding='utf-8') as stream:
            traceback.print_exception(kind,value,tb,file=stream)
        window=QApplication.activeWindow()
        if isinstance(window,QMainWindow):
            window.statusBar().showMessage(str(value)+' · '+str(folder/'last-error.log'))
    except Exception:
        sys.__excepthook__(kind,value,tb)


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

class LayerList(QTreeWidget):
    role = Qt.ItemDataRole.UserRole
    def __init__(self,w):
        super().__init__();self.w=w
        self.items = {}
        self.setHeaderHidden(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setUniformRowHeights(True)
        self.setIndentation(14)
        self.setAcceptDrops(True);self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
    def set_layer(self, index):
        item = self.items.get(index)
        if item is not None and item.parent() is not None:
            item.parent().setExpanded(True)
        self.setCurrentItem(item)

    def selected_layers(self):
        return sorted(item.data(0, self.role) for item in self.selectedItems()
                      if isinstance(item.data(0, self.role), int))

    def visible_rows(self):
        rows = []
        for index in range(self.topLevelItemCount()):
            item = self.topLevelItem(index)
            rows.append(item)
            if item.isExpanded():
                rows.extend(item.child(child) for child in range(item.childCount()))
        return rows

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
    path_target = None
    def __init__(self,w):
        super().__init__();self.w=w;self.setMinimumSize(250,260);self.setAcceptDrops(True);self.last=None;self.cache=Surfaces(96*1024**2);self.overscan_x=220;self.overscan_y=220;self.zoom=1.0;self.pan_x=0.0;self.pan_y=0.0;self.mode=None;self.anchor_drag=None;self.spin_pause={}

        self.effect_preview=None
        self.textures=CanvasTextures()
        self.refine=QTimer(self)
        self.refine.setSingleShot(True)
        self.refine.setInterval(130)
        self.refine.timeout.connect(self.update)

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
        self.refine.start(130)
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
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);p.fillRect(self.rect(),themes.color('#111219'))
        phone_w,phone_h=self.w.screen_size()[0],self.w.screen_size()[1];pad_x,pad_y=self.current_padding();stage_w,stage_h=phone_w+pad_x*2,phone_h+pad_y*2
        base=min((self.width()-44)/stage_w,(self.height()-32)/stage_h);base=max(.01,base);s=base*self.zoom;self.s=s
        stage_x=(self.width()-stage_w*s)/2+self.pan_x;stage_y=(self.height()-stage_h*s)/2+self.pan_y
        self.stage=QRectF(stage_x,stage_y,stage_w*s,stage_h*s)
        self.area=QRectF(stage_x+pad_x*s,stage_y+pad_y*s,phone_w*s,phone_h*s)

        # workspace
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(themes.color('#0d0e15'));p.drawRoundedRect(self.stage,18,18)
        p.setPen(QPen(themes.color('#2a2d3d'),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(self.stage,18,18)

        if not self.w.view_only and self.w.show_guides.isChecked():
            p.save();p.setPen(QPen(themes.color('#2b2e3d'),1,Qt.PenStyle.DashLine));p.setBrush(Qt.BrushStyle.NoBrush)
            grid_step=max(28,int(80*s))
            for xx in range(int(self.stage.left())+grid_step,int(self.stage.right()),grid_step):p.drawLine(QPointF(xx,self.stage.top()+10),QPointF(xx,self.stage.bottom()-10))
            for yy in range(int(self.stage.top())+grid_step,int(self.stage.bottom()),grid_step):p.drawLine(QPointF(self.stage.left()+10,yy),QPointF(self.stage.right()-10,yy))
            p.restore()

        # screen frame
        p.setPen(QPen(themes.color('#777187'),2));p.setBrush(QColor(self.w.p['bg']));p.drawRoundedRect(self.area,12,12)

        # draw content in stage coordinates
        p.save();
        if self.w.view_only or not self.w.show_overscan.isChecked():p.setClipRect(self.area)
        p.translate(stage_x,stage_y);p.scale(s,s)
        start,end,progress = self.w.motion_time()
        playing=self.w.timer.isActive()
        self.textures.interactive=playing or self.refine.isActive() or self.w.slider.isSliderDown()
        density=s*self.devicePixelRatioF()
        is_motion=self.w.view_only and M.active(self.w.p)
        poses={}
        heavy=sum(1 for layer in self.w.p['layers'] if not layer.get('hidden') and
                  (layer.get('effect_keys') or layer.get('motion') or (layer.get('frames') and layer.get('effects'))))
        self.textures.fx_limit=max(160,32*round(12/math.sqrt(max(1,heavy))))
        # Round to stable buckets so adding a layer doesn't invalidate all textures.
        count=max(1,len(self.w.p['layers']))
        budget_edge=math.sqrt(16*1024**2/count)
        preview_limit=max(128,128*int(budget_edge/128))
        for group in E.GROUPS:
            if group==E.CLOCK_DEPTH_GROUP and self.w.clock.isChecked() and ((self.w.b.currentText() if self.w.preview and self.w.t>=.5 else self.w.a.currentText() if self.w.preview else self.w.state.currentText()) in ('Lock','Locked','Sleep')):
                p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',48,QFont.Weight.Bold));p.drawText(QRectF(pad_x,pad_y+70,phone_w,95),Qt.AlignmentFlag.AlignCenter,'09:41')
            for i,l in M.ordered(self.w.p,group,progress,editor=not self.w.view_only):
                if l['group']!=group or l.get('hidden') or not self.w.in_composition(l):continue
                a,b,z,o,rot=self.w.display_pose(l);data=l['image'];frames=l.get('frames',[])
                poses[id(l)]=(a,b,z,o,rot)
                if self.effect_preview and self.effect_preview[0] is l:
                    l=dict(l,effects=self.effect_preview[1],_editing_fx=True)
                if self.w.view_only:a,b,z,o,rot=P.camera_pose(self.w.p,l,[a,b,z,o,rot],self.w.t)
                custom = bool(is_motion or l.get('is_null') or l.get('motion') or self.w.p.get('camera_shake'))
                if custom:
                    p.save()
                    p.translate(pad_x,pad_y)
                    MU.draw_sprites(p,self.w.p,l,start,end,progress,s,self.w.open_folder is None,
                                    self.w.view_only,self.spin_elapsed(l),self.textures)
                    p.restore()
                else:
                    # Skip raster work for invisible artwork but keep selection handles.
                    radius=math.hypot(l['w'],l['h'])*z*s/2
                    cx=self.area.x()+a*s
                    cy=self.area.y()+(phone_h-b)*s
                    clip=self.area if self.w.view_only or not self.w.show_overscan.isChecked() else self.rect()
                    pix=None
                    if o>0 and cx+radius>=clip.left() and cx-radius<=clip.right() and cy+radius>=clip.top() and cy-radius<=clip.bottom():
                        index=None
                        if frames:
                            fraction=self.w.t if self.w.preview else float(self.w.state.currentText() in ('Home','Unlock'))
                            index=E.video_frame_index(len(frames),fraction)
                            data=frames[index]
                        elapsed=self.w.t*self.w.p['duration'] if self.w.preview else 0
                        limit=max(preview_limit,2048) if i==self.w.sel and self.zoom>1 else preview_limit
                        size=min(limit,max(l['w'],l['h'])*z*density)
                        if not (frames or l.get('particles') or l.get('effect_keys') or l.get('_editing_fx')):
                            # Keep a single texture across Lock/Home scale changes and playback.
                            size=limit
                        ahead=None
                        if playing and frames:
                            stride=max(1,round(len(frames)/max(1,60*self.w.p['duration'])))
                            ahead=(index,stride)
                        pix=self.textures.image(l,self.w.t,self.w.p['duration'],size,cache=self.cache,
                                                data=data,elapsed=elapsed,ahead=ahead)
                p.save()
                p.translate(pad_x+a,pad_y+phone_h-b)
                p.rotate(-rot)
                r=QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z)
                if not custom and pix is not None:
                    p.setOpacity(o)
                    p.drawPixmap(r,pix,QRectF(pix.rect()))
                    p.setOpacity(1)
                if i==self.w.sel and not self.w.view_only:
                    p.setPen(QPen(themes.color('#c7b5ee'),1/s,Qt.PenStyle.DashLine));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRect(r)
                    if self.w.open_folder or LG.parent(self.w.p,l) is None:
                        p.setPen(QPen(themes.color('#c7b5ee'),1/s));p.drawLine(QPointF(0,r.top()),QPointF(0,r.top()-24/s));p.setBrush(themes.color('#c7b5ee'));p.drawEllipse(QPointF(0,r.top()-24/s),5/s,5/s)
                    if self.w.anchor_button.isChecked():
                        u,v=l.get('anchor',(.5,.5))
                        p.translate(r.left()+u*r.width(),r.top()+v*r.height())
                        p.setPen(QPen(QColor('#ffe09a'),1.8/s))
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.drawEllipse(QPointF(0,0),6/s,6/s)
                        p.drawLine(QPointF(-10/s,0),QPointF(10/s,0))
                        p.drawLine(QPointF(0,-10/s),QPointF(0,10/s))
                p.restore()
        Parenting.guides(self,p,pad_x,pad_y)
        selected = self.w.selected_folder
        if selected and not self.w.view_only:
            group = self.w.transform_target()
            x,y,z,o,rotation = self.w.pose(group)
            width,height = group['w']*z,group['h']*z
            p.save()
            p.translate(pad_x+x,pad_y+phone_h-y)
            p.rotate(-rotation)
            p.setPen(QPen(themes.color('#bfa7ed'),1/s,Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(-width/2,-height/2,width,height))
            p.restore()
        p.restore()
        # Overlay the frame after all content, so large images never hide it.
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(themes.color('#d2bff4'),1.5));p.drawRoundedRect(self.area,10,10)
        if not self.w.view_only and self.w.show_safe.isChecked():
            p.setPen(QPen(themes.color('#829bdf'),1,Qt.PenStyle.DashLine));p.drawRect(self.area.adjusted(24*s,59*s,-24*s,-34*s))
        if not self.w.view_only and self.w.show_lock.isChecked():
            p.setPen(QPen(themes.color('#d7a8ef'),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(self.area.left()+36*s,self.area.top()+110*s),QPointF(self.area.right()-36*s,self.area.top()+110*s));p.drawLine(QPointF(self.area.left()+36*s,self.area.bottom()-134*s),QPointF(self.area.right()-36*s,self.area.bottom()-134*s))
        if self.path_target is not None:
            p.setPen(QPen(QColor('#76e3cd'),2))
            for p1,p2 in zip(self.stroke,self.stroke[1:]):
                p.drawLine(p1,p2)
        if not self.w.view_only and self.w.show_path.isChecked() and self.w.layer():
            l=self.w.layer();p.setPen(QPen(themes.color('#cfb6ff'),1.5,Qt.PenStyle.DashLine));last=None
            for i in range(41):
                x,y,z,o,*_=M.pose(self.w.p,l,self.w.a.currentText(),self.w.b.currentText(),i/40,self.w.open_folder is None);pt=QPointF(self.area.x()+x*s,self.area.y()+(self.w.screen_size()[1]-y)*s)
                if last is not None:p.drawLine(last,pt)
                last=pt
            for t in [0,1]+[float(k) for k in l.get('keys',{}).get(self.w.transition(),{})]:
                x,y,z,o,*_=M.pose(self.w.p,l,self.w.a.currentText(),self.w.b.currentText(),t,self.w.open_folder is None);pt=QPointF(self.area.x()+x*s,self.area.y()+(self.w.screen_size()[1]-y)*s);p.setBrush(themes.color('#cfb6ff'));p.drawEllipse(pt,3,3)
        if not self.w.view_only and self.w.pen_points is not None and self.w.layer():
            l=self.w.layer();a,b,z,o,rot=self.w.display_pose(l);p.save();p.translate(self.area.x()+a*s,self.area.y()+(self.w.screen_size()[1]-b)*s);p.rotate(-rot);p.setPen(QPen(themes.color('#ffe09a'),2));prev=None
            for u,v in self.w.pen_points:
                pt=QPointF((u-.5)*l['w']*z*s,(v-.5)*l['h']*z*s)
                if prev is not None:p.drawLine(prev,pt)
                p.drawEllipse(pt,3,3);prev=pt
            p.restore()
        if self.w.show_cutout.isChecked():
            geometry=cutout_geometry(default_profile(self.w.p),phone_w)
            if geometry:
                x,y,cw,ch,radius=geometry
                p.save();p.setClipRect(self.area);p.translate(self.area.topLeft());p.scale(s,s);p.setPen(Qt.PenStyle.NoPen);p.setBrush(themes.color('#08090d'));p.drawRoundedRect(QRectF(x,y,cw,ch),radius,radius);p.restore()
        if not self.w.view_only and self.w.show_map.isChecked():self.draw_map(p,poses)
        p.end()

    def draw_map(self,p,poses):
        box=QRectF(self.width()-150,12,138,108);p.fillRect(box,themes.color('#20212d'));p.setPen(themes.color('#59536b'));p.drawRect(box)
        bounds=QRectF(-220,-220,self.w.screen_size()[0]+440,self.w.screen_size()[1]+440)
        rects=[]
        for l in self.w.p['layers']:
            if l.get('hidden') or not self.w.in_composition(l):continue
            x,y,z,o,rot=poses[id(l)] if id(l) in poses else self.w.display_pose(l);r=QRectF(x-l['w']*z/2,self.w.screen_size()[1]-y-l['h']*z/2,l['w']*z,l['h']*z);bounds=bounds.united(r);rects.append(r)
        k=min(126/bounds.width(),96/bounds.height());ox=box.center().x()-bounds.center().x()*k;oy=box.center().y()-bounds.center().y()*k
        def mapped(r):return QRectF(ox+r.x()*k,oy+r.y()*k,r.width()*k,r.height()*k)
        p.save();p.setClipRect(box);p.setPen(themes.color('#8f80b4'))
        for rect in rects:p.drawRect(mapped(rect))
        p.setPen(QPen(themes.color('#e5d7ff'),2));p.drawRect(mapped(QRectF(0,0,self.w.screen_size()[0],self.w.screen_size()[1])));p.setPen(QPen(themes.color('#6f9fd5'),1,Qt.PenStyle.DashLine));p.drawRect(mapped(QRectF(-self.area.x()/self.s,-self.area.y()/self.s,self.width()/self.s,self.height()/self.s)));p.restore()
        self.map_transform=(box,k,ox,oy)

    def hit_layer(self,pos):
        if not hasattr(self,'area') or (not self.w.show_overscan.isChecked() and not self.area.contains(pos)):return -1
        point=QPointF((pos.x()-self.area.x())/self.s,(pos.y()-self.area.y())/self.s)
        for i in reversed(range(len(self.w.p['layers']))):
            layer=self.w.p['layers'][i]
            if layer.get('is_null') and not layer.get('hidden') and self.w.in_composition(layer):
                x,y,z,_,angle=self.w.display_pose(layer)
                tr=QTransform()
                tr.translate(x,self.w.screen_size()[1]-y)
                tr.rotate(-angle)
                local=tr.inverted()[0].map(point)
                if max(abs(local.x()),abs(local.y()))<=max(8/self.s,layer['w']*z/2):
                    return i
        for group in reversed(E.GROUPS):
            for i,l in reversed(M.ordered(self.w.p,group,self.w.motion_time()[2])):
                if l['group']!=group or l.get('hidden') or not self.w.in_composition(l):continue
                x,y,z,o,rot=self.w.display_pose(l);tr=QTransform();tr.translate(x,self.w.screen_size()[1]-y);tr.rotate(-rot);inv,ok=tr.inverted()
                if ok and QRectF(-l['w']*z/2,-l['h']*z/2,l['w']*z,l['h']*z).contains(inv.map(point)):return i
        return -1

    def mousePressEvent(self,e):
        if self.w.view_only or self.w.busy or not hasattr(self,'area'):return
        if self.path_target is not None:
            if e.button()==Qt.MouseButton.LeftButton:
                self.stroke = [e.position()]
            else:
                MU.end_path(self,False)
            return
        if (self.w.anchor_button.isChecked() and self.w.layer() and
                e.button()==Qt.MouseButton.LeftButton and not e.modifiers() & Qt.KeyboardModifier.AltModifier):
            self.begin_anchor_drag(e.position())
            return
        if (self.w.pen_points is None and self.w.layer() and e.button()==Qt.MouseButton.LeftButton
                and (self.w.open_folder or LG.parent(self.w.p,self.w.layer()) is None)):
            l=self.w.layer();a,b,z,o,rot=self.w.display_pose(l);center=QPointF(self.area.x()+a*self.s,self.area.y()+(self.w.screen_size()[1]-b)*self.s);tr=QTransform();tr.translate(center.x(),center.y());tr.rotate(-rot);handle=tr.map(QPointF(0,-l['h']*z*self.s/2-24))
            if (e.position()-handle).manhattanLength()<14:
                dx,dy = anchor_offset(l,[a,b,z,o,rot])
                pivot = center+QPointF(dx*self.s,-dy*self.s)
                self.w.checkpoint();self.mode='rotate';self.last=e.position();self.rot_center=pivot;self.rot_total=self.w.pose(l)[4];self.rot_angle=math.atan2(e.position().y()-pivot.y(),e.position().x()-pivot.x());return
        if self.w.pen_points is not None and e.button()==Qt.MouseButton.LeftButton and self.w.layer():
            l=self.w.layer();a,b,z,o,rot=self.w.display_pose(l);dx=(e.position().x()-self.area.x())/self.s-a;dy=(e.position().y()-self.area.y())/self.s-(self.w.screen_size()[1]-b);r=E.math.radians(rot);u=dx*E.math.cos(r)-dy*E.math.sin(r);v=dx*E.math.sin(r)+dy*E.math.cos(r);self.w.pen_points.append((u/(l['w']*z)+.5,v/(l['h']*z)+.5));self.update();return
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
            self.w.select_canvas_layer(i)
            self.w.checkpoint()
            self.mode='layer'
            self.last=e.position()
            self.raw_pose=list(self.w.pose(self.w.transform_target()))

    def spin_elapsed(self,layer):
        if self.anchor_drag and self.anchor_drag['layer'] is layer:
            return self.anchor_drag['elapsed']
        return time.monotonic()-self.w.spin_epoch-self.spin_pause.get(layer['id'],0)

    def begin_anchor_drag(self,position):
        layer = self.w.layer()
        elapsed = self.spin_elapsed(layer)
        x,y,z,_,rotation = self.w.display_pose(layer,elapsed)
        transform = QTransform()
        transform.translate(self.area.x()+x*self.s,self.area.y()+(self.w.screen_size()[1]-y)*self.s)
        transform.rotate(-rotation)
        inverse,valid = transform.inverted()
        if not valid:
            return
        width,height = layer['w']*z*self.s,layer['h']*z*self.s
        if not QRectF(-width/2,-height/2,width,height).adjusted(-10,-10,10,10).contains(inverse.map(position)):
            return
        self.w.checkpoint()
        poses = list(layer['poses'].values())
        poses.extend(pose for keys in layer.get('keys',{}).values() for pose in keys.values())
        self.anchor_drag = dict(layer=layer,inverse=inverse,width=width,height=height,
                                elapsed=elapsed,started=time.monotonic(),
                                poses=[(pose,pose[0],pose[1]) for pose in poses],
                                baseline=E.pose5(layer,self.w.pose(layer)),original=dict(layer))
        self.move_anchor(position)

    def move_anchor(self,position):
        drag = self.anchor_drag
        point = drag['inverse'].map(position)
        layer = drag['layer']
        layer['anchor'] = [max(0,min(1,point.x()/drag['width']+.5)),
                           max(0,min(1,point.y()/drag['height']+.5))]
        before = spun_pose(drag['original'],drag['baseline'],drag['elapsed'])
        after = spun_pose(layer,drag['baseline'],drag['elapsed'])
        dx,dy = before[0]-after[0],before[1]-after[1]
        for pose,x,y in drag['poses']:
            pose[0],pose[1] = x+dx,y+dy
        self.w.track.update()
        self.update()

    def mouseMoveEvent(self,e):
        if e.buttons():self.refine.start(130)
        if self.path_target is not None and self.stroke:
            if (self.stroke[-1]-e.position()).manhattanLength()>2:
                self.stroke.append(e.position())
                self.update()
            return
        if self.anchor_drag:
            self.move_anchor(e.position())
            return
        if self.last is None:return
        d=e.position()-self.last;self.last=e.position()
        if self.mode=='pan':
            self.pan_x += d.x();self.pan_y += d.y();self.update()
        elif self.mode=='rotate' and self.w.layer():
            angle=math.atan2(e.position().y()-self.rot_center.y(),e.position().x()-self.rot_center.x());self.rot_total-=math.degrees((angle-self.rot_angle+math.pi)%(2*math.pi)-math.pi);self.rot_angle=angle;v=max(-36000,min(36000,self.rot_total))
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:v=round(v/15)*15
            pose = self.w.edit_pose()
            before = list(pose)
            pose[4] = v
            retain_anchor(self.w.layer(),before,pose)
            self.w.fields();self.w.track.update();self.update()
        elif self.mode=='layer' and self.w.transform_target():
            v=self.w.edit_pose()
            child=self.w.layer()
            parent=M.parent_of(self.w.p,child) if child else None
            dx,dy=d.x()/self.s,-d.y()/self.s
            if parent:
                elapsed=self.spin_elapsed(child)
                current=M.pose(self.w.p,parent,*self.w.motion_time(),False,elapsed)
                _,tr=M.link_transform(parent,spun_pose(parent,current,elapsed),child['motion'])
                angle=math.radians(-tr[4])
                c,s=math.cos(angle)/tr[2],math.sin(angle)/tr[2]
                dx,dy=c*dx-s*dy,s*dx+c*dy
            self.raw_pose[0]+=dx
            self.raw_pose[1]+=dy
            v[:2]=self.raw_pose[:2]
            if not parent and self.w.snap.isChecked() and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                l=self.w.transform_target();hx,hy=MU.extents(l,v)
                guides=MU.snap_axes(self.w,(hx,hy)) if child else ([],[])
                for axis,limit,half in [(0,self.w.screen_size()[0],hx),(1,self.w.screen_size()[1],hy)]:
                    targets=[0,limit/2,limit,half,limit-half]
                    targets.extend(guides[axis])
                    nearest=min(targets,key=lambda t:abs(t-v[axis]))
                    if abs(nearest-v[axis])*self.s<8:v[axis]=nearest
            self.w.fields();self.w.track.update();self.update()

    def mouseReleaseEvent(self,e):
        if self.path_target is not None and self.stroke:
            if self.stroke[-1]!=e.position():
                self.stroke.append(e.position())
            MU.end_path(self,not self.w.busy and not self.w.view_only)
            return
        if self.anchor_drag:
            self.move_anchor(e.position())
            drag = self.anchor_drag
            layer_id = drag['layer']['id']
            self.spin_pause[layer_id] = self.spin_pause.get(layer_id,0)+time.monotonic()-drag['started']
            self.anchor_drag = None
            self.w.fields()
        self.last=None
        self.mode=None

    def wheelEvent(self,e):
        if self.w.view_only:self.zoom_by(1.12 if e.angleDelta().y()>0 else 1/1.12,e.position());return
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.12 if e.angleDelta().y()>0 else 1/1.12,e.position());return
        if self.w.transform_target() and not self.w.view_only:
            self.w.checkpoint()
            v=self.w.edit_pose()
            before=list(v)
            v[2]=max(.01,min(8,v[2]*(1.05 if e.angleDelta().y()>0 else 1/1.05)))
            retain_anchor(self.w.transform_target(),before,v)
            self.w.fields();self.w.track.update();self.update()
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
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.fillRect(self.rect(),themes.color('#191b24'));x0, span = self.ruler()
        divisions = max(2, min(10, int(span / 64)))
        for i in range(divisions + 1):
            x=x0+span*i/divisions;p.setPen(themes.color('#323440'));p.drawLine(QPointF(x,20),QPointF(x,self.height()));p.setPen(themes.color('#a8a6bb'));p.drawText(QRectF(x-46,0,92,20),Qt.AlignmentFlag.AlignCenter, f'{self.w.a.currentText().upper()} · 0' if i==0 else f'{self.w.b.currentText().upper()} · {self.w.p["duration"]:.2f}' if i==divisions else f'{self.w.p["duration"]*i/divisions:.2f}')
        rows=self.w.layers.visible_rows()
        first=max(0,(e.rect().top()-46+24)//25)
        end=min(len(rows),(e.rect().bottom()-23)//25+1)
        transition=self.w.transition()
        marker=themes.color('#c9b9ef')
        for row in range(first,end):
            item=rows[row]
            y = 34 + row*25
            index = item.data(0, LayerList.role)
            if isinstance(index,str):
                selected = index == self.w.selected_folder
                p.fillRect(QRectF(0,y-11,self.width(),24),themes.color('#352d45' if selected else '#282435'))
                l = self.w.p['layer_folders'][index]
                label = ('▾ ' if item.isExpanded() else '▸ ') + item.text(0)
                offset = 8
            else:
                if index == self.w.sel:
                    p.fillRect(QRectF(0,y-11,self.width(),24),themes.color('#352d45'))
                l = self.w.p['layers'][index]
                label = l['name']
                offset = 18 if item.parent() else 8
            if l.get('label_color'):
                p.fillRect(QRectF(1,y-9,4,18),QColor(l['label_color']))
            width = max(0,x0-offset-4)
            p.setPen(themes.color('#ded8eb'))
            p.drawText(QRectF(offset,y-11,width,24),Qt.AlignmentFlag.AlignVCenter,
                       p.fontMetrics().elidedText(label,Qt.TextElideMode.ElideRight,width))
            p.setPen(QPen(themes.color('#73628e'),3));p.drawLine(QPointF(x0,y),QPointF(x0+span,y))
            if l.get('motion'):
                delay = l['motion'].get('delay',0)
                p.fillRect(QRectF(x0+delay*span,y-3,span*(1-delay),6),QColor(l.get('label_color') or '#9983c6'))
            if l.get('frames'):
                length=len(l['frames'])/l.get('video_fps',12);fraction=min(1,length/self.w.p['duration']);p.fillRect(QRectF(x0,y-9,span*fraction,18),themes.color('#546986'));p.setPen(QColor('#fff'));p.drawText(QRectF(x0+8,y-9,max(0,span*fraction-16),18),Qt.AlignmentFlag.AlignCenter,f'VIDEO · {length:.2f} s')
            for t in [0,1]+[float(k) for k in l.get('keys',{}).get(transition,{})]:
                x=x0+t*span
                if x+6<e.rect().left() or x-6>e.rect().right():continue
                p.save();p.translate(x,y);p.rotate(45);p.fillRect(QRectF(-4,-4,8,8),marker);p.restore()
        p.setPen(QPen(themes.color('#e6d9ff'),2));x=x0+self.w.t*span;p.drawLine(QPointF(x,20),QPointF(x,self.height()));p.end()
    def ruler(self):
        label_width = min(145, max(64, self.width() // 4))
        return label_width, max(1, self.width() - label_width - 44)

    def mousePressEvent(self,e):
        row = int((e.position().y()-22)//25)
        rows = self.w.layers.visible_rows()
        item = rows[row] if 0 <= row < len(rows) else None
        index = item.data(0, LayerList.role) if item else None
        self.drag_key = None
        if isinstance(index,str) and e.position().x() < self.ruler()[0]:
            self.w.layers.setCurrentItem(item)
            item.setExpanded(not item.isExpanded())
            return
        if item is not None:
            self.w.layers.setCurrentItem(item)
        target = self.w.transform_target() if item is not None else None
        if not self.w.view_only and target:
            keys=target.get('keys',{}).get(self.w.transition(),{});x0,span=self.ruler()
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
        self.w.seek_time(value)

class Studio(QMainWindow):
    ffmpeg_path=staticmethod(ffmpeg_path)
    def __init__(self):
        super().__init__();self.p=fresh();self.sel=-1;self.t=0;self.preview=True;self.view_only=False;self.history=[];self.future=[];self.jobs=queue.Queue();self.busy=False;self.last_export='';self.pen_points=None;self.layer_icons={};self.selected_folder=None;self.open_folder=None
        self.setWindowTitle('Tendies Studio 9.2.3 Stable • Alive')
        self.resize(1280, 800)
        self.setDockOptions(QMainWindow.DockOption.AllowTabbedDocks |
                            QMainWindow.DockOption.AllowNestedDocks)
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.BottomDockWidgetArea)
        self.build_workspace()
        self.spin_epoch = time.monotonic()
        self.image_motion_timer = QTimer(self)
        self.image_motion_timer.setInterval(33)
        self.image_motion_timer.timeout.connect(self.canvas.update)
        self.job_progress = ('', 0, 0, '')
        self.progress_label = QLabel()
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(126)
        self.progress_bar.setAccessibleName(tr('Ход операции'))
        self.cancel_button = QPushButton(tr('Отмена'))
        self.cancel_button.clicked.connect(self.cancel_job)
        self.job_control = None
        self.close_after_job = False
        for widget in (self.progress_label, self.progress_bar, self.cancel_button):
            self.statusBar().addPermanentWidget(widget)
            widget.hide()
        self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.timeout.connect(self.tick);self.poller=QTimer(self);self.poller.timeout.connect(self.poll);self.poller.start(100);self.auto=QTimer(self);self.auto.timeout.connect(self.schedule_autosave);self.auto.start(60000)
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
        self.init_themes()
        UI.decorate(self)
        self.statusBar().showMessage(tr('Ctrl+Wheel = zoom, Alt+Drag = pan'))
        UI.install(self)
    def build_workspace(self):
        self.sections=[]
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
        self.search_button=QPushButton()
        project_bar.addWidget(self.search_button)
        self.wake_action=project_bar.addAction('Wake',lambda:wake_ui.edit(self))
        self.wake_action.setShortcut(QKeySequence('F9'))
        self.wake_action.setToolTip(MU.tx('Пробуждение экрана (F9)','Wake Animation (F9)'))
        self.puppet_action=project_bar.addAction('Puppet',lambda:puppet_ui.open_editor(self))
        self.puppet_action.setShortcut(QKeySequence('F8'))
        self.puppet_action.setToolTip(MU.tx('Деформация изображения (F8)','Puppet Tool (F8)'))
        self.camera_action=project_bar.addAction(MU.tx('Камера','Camera'),lambda:PU.camera(self))
        self.camera_action.setShortcut(QKeySequence('F7'))
        self.camera_action.setToolTip(MU.tx('Камера и фокус (F7)','Camera and focus (F7)'))
        phone = project_bar.addAction('iPhone', self.phone_preview)
        phone.setToolTip(tr('Интерактивный предпросмотр iPhone (F6)'))
        export = project_bar.addAction(tr('Экспорт .tendies'), self.export)
        project_bar.widgetForAction(export).setObjectName('primary')

        self.workspace_menu = self.menuBar().addMenu(tr('Окна'))
        layers_dock, layers_layout = self.workspace_dock('layersDock', 'Слои', Qt.DockWidgetArea.LeftDockWidgetArea)
        self.layers = LayerList(self)
        self.layers.setIconSize(QSize(26, 26))
        self.layers.setMinimumWidth(124)
        Parenting.install(self,layers_layout)
        layers_layout.addWidget(self.layers, 1)
        self.layers.currentItemChanged.connect(self.select_layer_item)
        self.layers.itemExpanded.connect(self.layer_folder_expanded)
        self.layers.itemCollapsed.connect(self.layer_folder_expanded)
        self.layers.itemDoubleClicked.connect(self.open_layer_folder)
        self.layers.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.layers.customContextMenuRequested.connect(self.layer_menu)
        self.btn(layers_layout, tr('＋ Импорт файлов'), self.choose_media)
        self.menu_button(layers_layout, 'Добавить слой', [
            ('＋ Изображение', self.add),
            ('＋ Видео / GIF', self.video), ('＋ Текст', self.text),
            ('＋ Фигура / градиент', self.shape), ('Импорт .tendies', self.import_tendies),
            ('Частицы', self.add_particles),
        ])
        group_button = self.btn(layers_layout, tr('Сгруппировать'), self.group_layers)
        group_button.setToolTip(tr('Выделите несколько слоёв: Ctrl или Shift'))
        group_shortcut = QAction(tr('Сгруппировать'), self.layers)
        group_shortcut.setShortcut(QKeySequence('Ctrl+G'))
        group_shortcut.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        group_shortcut.triggered.connect(self.group_layers)
        self.layers.addAction(group_shortcut)
        self.layers.itemSelectionChanged.connect(
            lambda: group_button.setEnabled(self.open_folder is None and len(self.layers.selected_layers()) >= 2))
        self.group_button = group_button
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
        self.theme_menu = view_menu.addMenu(tr('Тема оформления'))
        view_menu.addSeparator()
        self.addToolBarBreak()
        canvas_bar = self.workspace_toolbar('canvasToolbar', 'Холст')
        for attr, label, checked in [
            ('clock', 'Часы / Depth', True), ('show_overscan', 'Overscan', True),
            ('show_guides', 'Grid', True), ('show_safe', 'Safe', True),
            ('show_lock', 'Lock', True), ('show_cutout', 'Вырез', True),
            ('show_path', 'Motion path', False), ('show_map', 'Мини-карта', True),
            ('snap', 'Snap', True),
        ]:
            translated = {'Grid':'Сетка','Snap':'Привязка','Safe':'Границы','Motion path':'Траектория',
                          'Overscan':'За кадром','Lock':'Направляющие','Часы / Depth':'Часы'}
            action = view_menu.addAction(MU.tx(translated.get(label,tr(label)),tr(label)))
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

        self.composition_title = QLabel()
        self.composition_title.setObjectName('compositionTitle')
        self.composition_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        composition_bar = QHBoxLayout()
        self.parent_composition = self.btn(composition_bar,tr('← Главная композиция'),self.leave_layer_folder)
        self.parent_composition.hide()
        composition_bar.addWidget(self.composition_title,1)
        layout.addLayout(composition_bar)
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
        self.inspector_dock=properties
        self.inspector_scroll=scroll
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
        for group, label in zip(E.GROUPS, ('Фон за часами', 'Перед часами', 'Передний план')):
            self.group.addItem(tr(label), group)
        form.addRow(tr('Группа'), self.group)
        self.depth_button = self.btn(form, tr('Поместить перед часами'), self.place_in_front_of_clock)
        self.transform_properties, form = self.property_section(sections, 'Трансформация')
        self.spins = {}
        for key, label, lo, hi, step in [
            ('x', 'X', -5000, 5000, 1), ('y', 'Y', -5000, 5000, 1),
            ('scale', 'Масштаб', .01, 8, .05), ('opacity', MU.tx('Прозрачность','Opacity'), 0, 1, .05),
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
        form.addRow(MU.tx('Кривая','Easing'), self.ease)
        self.ease.currentTextChanged.connect(self.change_ease)
        self.btn(form, tr('Применить / Key'), self.apply).setObjectName('applyKey')
        self.layout_section,form=self.property_section(sections,MU.tx('Положение и размер','Placement'),False)
        self.anchor_button = self.btn(form,tr('Точка привязки'),self.toggle_anchor_tool)
        self.anchor_button.setCheckable(True)
        self.anchor_button.setText(tr('Точка привязки')+'    Y')
        anchor_action=QAction(self)
        anchor_action.setShortcut(QKeySequence('Y'))
        anchor_action.triggered.connect(lambda:self.anchor_button.click() if self.layer() and not self.busy else None)
        self.addAction(anchor_action)
        self.edit_buttons.append(anchor_action)
        self.anchor_button.setToolTip(tr('Укажите ось на изображении или перетащите перекрестие'))
        self.btn(form,tr('Вписать слой'),lambda:self.fit_layer(False))
        self.btn(form,tr('Заполнить экран'),lambda:self.fit_layer(True))
        self.btn(form,tr('Центр слоя'),self.center_layer)
        self.motion_section,form=self.property_section(sections,MU.tx('Анимация','Animation'))
        motion_button = self.btn(form,"Motion Studio…",lambda:MU.edit(self))
        motion_button.setToolTip(MU.tx('Эффекты, движение, привязка. ПКМ по слою → Motion для инструментов.',
                                       'Effects, timing and parent. Right-click a layer → Motion for tools.'))
        self.spin_button = self.btn(form,tr('Анимация изображения'),self.edit_image_spin)
        motion_button.setObjectName('motionLaunch')
        self.puppet_button=self.btn(form,'Puppet Tool · F8',lambda:puppet_ui.open_editor(self))
        self.btn(form,tr('График'),self.graph)
        self.btn(form,tr('Копировать позу'),self.copy_pose)
        self.media_section,form=self.property_section(sections,MU.tx('Изображение и эффекты','Media and effects'),False)
        self.photo_button = self.btn(form, tr('Редактор фото'), self.edit_photo)
        self.video_button = self.btn(form, tr('Монтаж видео'), self.edit_video)
        self.btn(form, tr('Эффекты'), self.edit_effects)
        self.mask_section,form=self.property_section(sections,MU.tx('Маски','Masks'),False)
        self.mask_button=self.btn(form,tr('Автомаска'),lambda:PU.ai(self))
        self.btn(form,tr('Перо: начать'),self.start_pen)
        self.btn(form,tr('Замкнуть'),self.finish_pen)
        self.btn(form,tr('Убрать маску'),self.clear_mask)
        self.layer_sections=[self.layout_section,self.motion_section,self.media_section,self.mask_section]
        self.edit_controls.extend(self.layer_sections)
        self.project_title=tr('Проект')
        project_section, form = self.property_section(sections, 'Проект', expanded=False)
        self.title = QLineEdit(self.p['name'])
        form.addRow(tr('Название'), self.title)
        self.title.editingFinished.connect(self.sync)
        self.params = {}
        for key, label, lo, hi in [
            ('duration', MU.tx('Длительность, с','Duration, s'), .05, 60), ('damping', MU.tx('Затухание','Damping'), .1, 1000),
            ('stiffness', MU.tx('Жёсткость','Stiffness'), .1, 5000),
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
        for button in inspector.findChildren(QPushButton):
            button.setProperty('inspector',True)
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
            button.setProperty("transport",hint)
            button.setToolTip(tr(hint))
            button.setAccessibleName(tr(hint))
        controls.addStretch()
        self.time_label = QLabel('0.00 s')
        controls.addWidget(self.time_label)
        self.loop = QCheckBox(MU.tx('Цикл','Loop'))
        controls.addWidget(self.loop)
        self.key_button = self.btn(controls, MU.tx('+ Ключ','+ Key'), self.apply)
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
            (MU.tx('− Ключ','− Key'), self.del_key), ('Отменить', self.undo), ('Повторить', self.redo),
        ]:
            self.edit_buttons.append(self.btn(timeline_tools, tr(label), callback))
        timeline_tools.addStretch()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.valueChanged.connect(self.scrub)
        self.slider.sliderReleased.connect(lambda:self.canvas.refine.start(1))
        bottom.addWidget(self.slider)
        self.track = Timeline(self)
        tracks = QScrollArea()
        tracks.setMinimumHeight(66)
        tracks.setWidgetResizable(True)
        tracks.setWidget(self.track)
        bottom.addWidget(tracks, 1)
        self.a.currentTextChanged.connect(self.transition_change)
        self.b.currentTextChanged.connect(self.transition_change)
        self.resizeDocks([layers_dock, properties], [180, 268], Qt.Orientation.Horizontal)
        self.resizeDocks([timeline], [182], Qt.Orientation.Vertical)

    def workspace_toolbar(self, name, title):
        bar = QToolBar(tr(title), self)
        bar.setObjectName(name)
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        bar.setIconSize(QSize(16,16))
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
        self.sections.append(section)
        section.toggle=toggle
        toggle.setProperty("section",True)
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

    def init_themes(self):
        self.theme_settings = QSettings('XSIBN', 'Tendies Studio')
        theme = self.theme_settings.value('workspace/theme', themes.DEFAULT, type=str)
        selected = themes.apply(QApplication.instance(), STYLE + UI.stylesheet(), theme)
        actions = QActionGroup(self.theme_menu)
        actions.setExclusive(True)
        for key,label in themes.THEMES.items():
            action = self.theme_menu.addAction(tr(label))
            action.setCheckable(True)
            action.setData(key)
            actions.addAction(action)
            action.setChecked(key == selected)
        actions.triggered.connect(self.change_theme)

    def change_theme(self,action):
        selected = themes.apply(QApplication.instance(), STYLE + UI.stylesheet(), action.data())
        self.theme_settings.setValue('workspace/theme',selected)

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
        if self.busy:
            event.ignore()
            self.close_after_job = True
            self.cancel_job()
            return
        super().closeEvent(event)
        if event.isAccepted():
            self.canvas.textures.close()
            if self._save_pool:
                self._save_pool.shutdown(wait=True)
                self._save_pool=None
                self.check_autosave()
            self.workspace_settings.setValue('workspace/geometry', self.saveGeometry())
            self.workspace_settings.setValue('workspace/docks', self.saveState(8))

    def phone_preview(self):
        self.sync()
        self.stop()
        dialog=PhoneDialog(self,self.p)
        try:dialog.exec()
        finally:dialog.deleteLater()
        self.update_device()
        self.canvas.update()
        self.dual.update()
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
        d=QMessageBox(self);d.setWindowTitle('Tendies Studio');d.setIconPixmap(QPixmap(str(ASSETS/'icon.png')).scaled(96,96,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));d.setText('Tendies Studio 9.2.3 Stable • Alive');d.setInformativeText('Publisher: XSIBN\nNative iOS export • Windows / Linux\nUnofficial editor; not affiliated with Apple.\nPython, Qt and FFmpeg are bundled in the Windows build.\nKnown issue: iOS dark/tinted appearance may flicker.');d.exec()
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
        self.tabifyDockWidget(self.findChild(QDockWidget,'layersDock'),self.asset_dock)
        self.asset_dock.hide()
    def choose_assets(self):
        paths,_=QFileDialog.getOpenFileNames(self,tr('Импорт ресурсов'),'',tr('Медиа (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.mp4 *.mov *.mkv *.webm *.gif *.avi *.m4v);;Все файлы (*)'))
        self.import_assets(paths)
    def choose_media(self):
        paths,_=QFileDialog.getOpenFileNames(self,tr('Добавить файлы в сцену'),'',tr('Медиа (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.mp4 *.mov *.mkv *.webm *.gif *.avi *.m4v);;Все файлы (*)'))
        self.import_assets(paths,direct=True)
    def video_quality(self,path,ffmpeg):
        from video_import import VideoImport
        if not ffmpeg:
            self.error(tr('FFmpeg не найден'))
            return None
        self.timer.stop()
        dialog=VideoImport(self,path,ffmpeg,D.spec(self.p)[2:4])
        try:
            if dialog.exec()==QDialog.DialogCode.Accepted:
                return dialog.options()
        finally:
            dialog.deleteLater()

    def import_assets(self,paths,direct=False):
        if self.busy or self.view_only:return
        files=R.collect(paths)
        if not files:
            self.statusBar().showMessage(tr('Нет поддерживаемых файлов'));return
        ff=ffmpeg_path();project=self.p
        quality={}
        for f in files:
            if f.suffix.lower() in R.VIDEOS:
                quality[f]=self.video_quality(f,ff)
                if quality[f] is None:return
        def work(control):
            assets=[];errors=[]
            total = len(files)
            for index, f in enumerate(files):
                control.check()
                self.report_progress('Импорт файлов…', index, total, f.name)
                try:
                    asset=R.load(f,ff,**quality.get(f,{}),checkpoint=control.check)
                    E.video_budget([*assets,asset])
                    assets.append(asset)
                except JobCancelled:
                    raise
                except Exception as e:errors.append(f'{f.name}: {e}')
            self.report_progress('Добавление слоёв…' if direct else 'Добавление ресурсов…')
            return project,assets,errors
        self.job('direct_assets' if direct else 'assets',work)
    def add_assets(self):
        if self.view_only or self.busy:return
        ids={i.data(Qt.ItemDataRole.UserRole) for i in self.asset_list.selectedItems()};assets=[a for a in self.p.get('assets',[]) if a['id'] in ids]
        if not assets:return
        self.checkpoint();had_video=any(l.get('frames') for l in self.p['layers']);new=[R.instantiate(a,self.screen_size()) for a in assets];self.add_new_layers(new)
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
        groups = [folder for folder in self.p.get('layer_folders',{}).values() if 'poses' in folder]
        if groups:
            E.sync_ios_inplace(dict(layers=groups,manual_ios_states=self.p.get('manual_ios_states',False)))
    def switch_mode(self,index):
        if self.canvas.path_target is not None:
            MU.end_path(self.canvas,False)
        self.view_only=bool(index);self.pen_points=None;self.canvas.last=None;self.canvas.mode=None
        self.timer.stop();self.preview=self.view_only or self.preview;self.canvas.fit_view()
        self.wake_action.setEnabled(not self.view_only)
        self.camera_action.setEnabled(not self.view_only)
        for w in self.edit_controls+self.edit_buttons:w.setEnabled(not self.view_only)

        self.fields();self.canvas.update();self.track.update()
        self.statusBar().showMessage(tr('Предпросмотр: монтаж заблокирован') if self.view_only else tr('Редактирование: состояния и ключевые кадры'))
    def layer_menu(self,pos):
        if self.view_only or self.busy:return
        item=self.layers.itemAt(pos)
        if item is None:return
        menu=QMenu(self)
        group_or_index = item.data(0, LayerList.role)
        if isinstance(group_or_index,str):
            menu.addAction(tr('Открыть группу'),lambda:self.open_layer_folder(item,0))
            menu.addAction(tr('Переименовать группу'),lambda:self.rename_layer_folder(group_or_index))
            menu.addAction(tr('Расформировать группу'),lambda:self.dissolve_layer_folder(group_or_index))
            menu.exec(self.layers.viewport().mapToGlobal(pos))
            return
        if item.isSelected():
            self.layers.setCurrentItem(item,0,QItemSelectionModel.SelectionFlag.NoUpdate)
        else:
            self.layers.setCurrentItem(item)
        indices = self.layers.selected_layers()
        menu.addAction(MU.tx('Привязка слоя…','Parent layer…'),lambda:Parenting.settings(self))
        if self.layer() and M.parent_of(self.p,self.layer()):
            menu.addAction(MU.tx('Отвязать','Unparent'),lambda:Parenting.apply(self,None))
        menu.addAction('Wake Animation · F9',lambda:wake_ui.edit(self))
        if puppet.supported(self.layer()):menu.addAction('Puppet Tool · F8',lambda:puppet_ui.open_editor(self))
        MU.tools(self,menu.addMenu('Motion'))
        if len(indices) >= 2 and self.open_folder is None:
            menu.addAction(tr('Сгруппировать'),self.group_layers)
        folders = self.p.get('layer_folders',{})
        if folders:
            submenu = menu.addMenu(tr('Переместить в группу'))
            for folder_id, folder in folders.items():
                submenu.addAction(folder['name'],lambda checked=False,gid=folder_id:self.set_layer_folder(indices,gid))
            if any(self.p['layers'][i].get('folder_id') for i in indices):
                menu.addAction(tr('Убрать из группы'),lambda:self.set_layer_folder(indices,None))
            menu.addSeparator()
        if self.layer() and self.layer().get('is_null'):
            menu.addAction(tr('Дублировать'),self.duplicate)
            menu.addAction(tr('Скрыть / показать'),self.hide)
            menu.addAction(tr('Удалить'),self.delete)
            menu.exec(self.layers.viewport().mapToGlobal(pos))
            return
        for text,fn in [(tr('Автомаска'),lambda:PU.ai(self)),(tr('Восстановить оригинал'),self.restore_mask_image),(tr('Дублировать'),self.duplicate),(tr('Скрыть / показать'),self.hide),(tr('Эффекты'),self.edit_effects),(tr('Удалить'),self.delete)]:menu.addAction(text,fn)
        if self.layer() and self.layer().get('frames'):menu.addAction(tr('Монтаж видео'),self.edit_video)
        elif self.layer() and self.layer().get('particles'):
            menu.addAction(tr('Генератор частиц'), self.add_particles)
        elif self.layer():
            menu.addAction(tr('Редактор фото'),self.edit_photo)
            if supports_spin(self.layer()):
                menu.addAction(tr('Анимация изображения'),self.edit_image_spin)
        if self.layer()['group'] != E.CLOCK_DEPTH_GROUP:
            menu.addAction(tr('Поместить перед часами'), self.place_in_front_of_clock)
        menu.exec(self.layers.viewport().mapToGlobal(pos))
    def restore_mask_image(self):
        l=self.layer()
        if self.busy or self.view_only or not l:return
        if l.get('original_frames'):
            self.checkpoint()
            l['frames'] = l.pop('original_frames')
            l['image'] = l['frames'][0]
        elif 'original_image' in l:
            self.checkpoint()
            l['image'] = l.pop('original_image')
            l.pop('photo_mask_result',None)
            l.pop('photo_mask_settings',None)
        else:
            return
        self.canvas.cache.clear()
        self.refresh()
    def edit_photo(self):
        if self.busy or self.view_only:return
        l=self.layer()
        if not l or l.get('is_null') or l.get('frames') or l.get('particles'):return self.error(tr('Выбери слой изображения'))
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
        originals = l.get('original_frames')
        if d.still_frame is not None:
            l['image'] = d.still_frame
            l.pop('frames',None)
            if originals:
                l['original_image'] = originals[d.still_index]
                l.pop('original_frames')
            l.pop('video_mask_settings', None)
        else:
            l['frames'],l['video_fps']=frames,fps;l['image']=frames[0]
            if originals:
                l['original_frames'] = [originals[i] for i in d.result_indices()]
            if d.match_duration.isChecked():self.params['duration'].setValue(len(frames)/fps)
        self.canvas.cache.clear();self.refresh()
        if l.get('frames') and QMessageBox.question(self,tr('Видео'),tr('Сохранить смонтированный клип отдельно в MP4?'))==QMessageBox.StandardButton.Yes:
            f=QFileDialog.getSaveFileName(self,tr('Экспорт видео'),l['name']+'.mp4','MP4 (*.mp4)')[0]
            if f:
                if not f.lower().endswith('.mp4'):f+='.mp4'
                ff=ffmpeg_path()
                if not ff:return self.error(tr('FFmpeg не найден'))
                frames=list(l['frames']);fps=l['video_fps']

                def work(control):
                    return control.export(f, lambda target: write_mp4(ff, frames, fps, target, checkpoint=control.check))

                self.job('clip', work)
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
        if self.busy or self.view_only:
            return
        l=self.layer();existing=l.get('particles') if l else None;d=ParticleDialog(self,existing)
        if d.exec():
            f=d.result_values()
            data = F.particle_image({'particles':f})
            if existing:self.checkpoint();l.update(particles=f,image=data);self.refresh()
            else:
                l=E.make_layer(base64.b64decode(data),f['kind'],self.screen_size());l['particles']=f;l['w'],l['h']=self.screen_size();l['group']='Foreground';l['poses']={k:[*[v/2 for v in self.screen_size()],1,1] for k in E.STATES};self.append(l)
    def edit_effects(self):
        l=self.layer()
        if not l:return self.error(tr('Выбери слой'))
        d=EffectDialog(self,l)
        def preview(*_):
            self.canvas.effect_preview=(l,d.result_values())
            self.canvas.refine.start(130)
            self.canvas.update()
        for field in d.values.values():field.valueChanged.connect(preview)
        d.invert.toggled.connect(preview)
        try:
            if d.exec():
                self.checkpoint()
                l['effects']=d.result_values()
                self.refresh()
        finally:
            self.canvas.effect_preview=None
            self.canvas.update()
            d.deleteLater()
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
        if self.canvas.path_target is not None:
            MU.end_path(self.canvas,False)
        self.pen_points=None;self.canvas.update()
    def clear_mask(self):
        self.pen_points=None
        if self.layer():self.checkpoint();self.layer().pop('mask',None);self.refresh()
    def btn(self,l,text,fn,primary=False):
        b=QPushButton(text);b.clicked.connect(fn);b.setObjectName('primary' if primary else '');l.addRow(b) if isinstance(l,QFormLayout) else l.addWidget(b);return b
    def update_zoom_label(self):
        if hasattr(self,'zoom_info'):self.zoom_info.setText(f'{int(round(self.canvas.zoom*100))}% Fit')
    def layer(self):return self.p['layers'][self.sel] if 0<=self.sel<len(self.p['layers']) else None
    def checkpoint(self):self.history.append(E.history_snapshot(self.p));self.history=self.history[-25:];self.future.clear()
    def restore(self,p,*,history=False):
        if not history:
            self.canvas.textures.reset()
            self.canvas.cache.clear()
            self.dual.cache.clear()
            self.dual.textures.reset()
        self.pen_points=None;self.p=p;self.selected_folder=None;self.open_folder=None;[E.normalize_rotation(l) for l in p['layers']];self.p.setdefault("device",D.DEFAULT);self.sync_states();self.update_device();self.sel=-1;self.preview=True;self.t=0;self.slider.blockSignals(True);self.slider.setValue(0);self.slider.blockSignals(False);self.timer.stop();self.reset_transition();self.title.setText(p['name']);[v.blockSignals(True) for v in self.params.values()];[v.setValue(p[k]) for k,v in self.params.items()];[v.blockSignals(False) for v in self.params.values()];self.refresh();self.update_zoom_label()
    def undo(self):
        if self.view_only:return
        if self.history:self.future.append(E.history_snapshot(self.p));self.restore(self.history.pop(),history=True)
    def redo(self):
        if self.view_only:return
        if self.future:self.history.append(E.history_snapshot(self.p));self.restore(self.future.pop(),history=True)
    def refresh(self):
        if self.canvas.path_target is not None:
            MU.end_path(self.canvas,False)
        folders = self.p.get('layer_folders',{})
        for folder_id,folder in folders.items():
            LG.initialize(folder,[layer for layer in self.p['layers'] if layer.get('folder_id') == folder_id])
        if self.open_folder not in folders:
            self.open_folder = None
        if self.selected_folder not in folders:
            self.selected_folder = None
        self.sync_states()
        if hasattr(self,"asset_list"):self.asset_list.reload()
        self.update_composition_title()
        self.layers.blockSignals(True)
        self.layers.clear()
        self.layers.items.clear()
        icons = {}
        folders = self.p.get('layer_folders',{})
        headers = {}
        for index,layer in enumerate(self.p['layers']):
            if not self.in_composition(layer):
                continue
            hidden = layer.get('hidden', False)
            item = QTreeWidgetItem([('○  ' if hidden else '●  ') + layer['name']])
            if layer.get('label_color'):
                item.setForeground(0,QColor(layer['label_color']))
            if layer.get('motion'):
                item.setText(0,'◇ '+item.text(0))
            item.setData(0, LayerList.role, index)
            item.setToolTip(0,f"{layer['name']} · {layer['group']}")
            parent=M.parent_of(self.p,layer)
            if parent:
                item.setText(0,item.text(0)+'  → '+parent['name'])
                item.setToolTip(0,item.toolTip(0)+'  → '+parent['name'])
            if layer.get('wake'):
                item.setToolTip(0,item.toolTip(0)+' · Wake')
            self.layers.items[index] = item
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
                item.setIcon(0,icon)
            folder_id = layer.get('folder_id')
            if self.open_folder is None and folder_id in folders:
                if folder_id not in headers:
                    folder = folders[folder_id]
                    header = QTreeWidgetItem([folder['name']])
                    header.setData(0,LayerList.role,folder_id)
                    header.setIcon(0,self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
                    self.layers.addTopLevelItem(header)
                    header.setExpanded(not folder.get('collapsed',False))
                    headers[folder_id] = header
                headers[folder_id].addChild(item)
            else:
                self.layers.addTopLevelItem(item)
        # Expansion may be reset while an empty header receives its first child.
        for folder_id,header in headers.items():
            header.setExpanded(not folders[folder_id].get('collapsed',False))
        self.layer_icons = icons
        if self.selected_folder in headers:
            self.layers.setCurrentItem(headers[self.selected_folder])
        else:
            self.layers.set_layer(self.sel)
        self.layers.blockSignals(False)
        self.group_button.setEnabled(self.open_folder is None and len(self.layers.selected_layers()) >= 2)
        self.update_layer_tracks()
        self.fields(synced=True)
        if any(self.in_composition(layer) and not layer.get('hidden') and spin_rpm(layer)
               for layer in self.p['layers']):
            if not self.image_motion_timer.isActive():
                self.image_motion_timer.start()
        else:
            self.image_motion_timer.stop()
        self.canvas.update()

    def update_composition_title(self):
        folders = self.p.get('layer_folders',{})
        title = f"{tr('Композиция')}  /  {self.p['name']}"
        if self.open_folder in folders:
            title += f"  /  {folders[self.open_folder]['name']}"
        self.parent_composition.setVisible(self.open_folder in folders)
        self.composition_title.setText(title)
        self.composition_title.setToolTip(title)

    def update_layer_tracks(self):
        self.track.setMinimumHeight(max(100,30+25*len(self.layers.visible_rows())))
        self.track.update()

    def select_layer_item(self,current,previous):
        index = current.data(0,LayerList.role) if current else None
        self.select(index if isinstance(index,int) else -1,
                    index if isinstance(index,str) else None)

    def in_composition(self,layer):
        return self.open_folder is None or layer.get('folder_id') == self.open_folder

    def open_layer_folder(self,item,column):
        if self.busy:
            return
        folder_id = item.data(0,LayerList.role)
        if not isinstance(folder_id,str):
            return
        self.open_folder = folder_id
        self.selected_folder = None
        self.sel = -1
        self.pen_points = None
        self.refresh()

    def leave_layer_folder(self):
        if self.busy:
            return
        folder_id,self.open_folder = self.open_folder,None
        self.select(-1,folder_id)
        self.refresh()

    def select_canvas_layer(self,index):
        layer = self.p['layers'][index]
        group = layer.get('folder_id')
        if self.open_folder is None and group in self.p.get('layer_folders',{}):
            for row in range(self.layers.topLevelItemCount()):
                header = self.layers.topLevelItem(row)
                if header.data(0,LayerList.role) == group:
                    self.layers.setCurrentItem(header)
                    return
        self.layers.set_layer(index)

    def layer_folder_expanded(self,item):
        folder_id = item.data(0,LayerList.role)
        if folder_id in self.p.get('layer_folders',{}):
            self.p['layer_folders'][folder_id]['collapsed'] = not item.isExpanded()
            current = self.layers.currentItem()
            if not item.isExpanded():
                for index in range(item.childCount()):
                    item.child(index).setSelected(False)
                if current is not None and current.parent() == item:
                    self.layers.setCurrentItem(item)
        self.update_layer_tracks()

    def group_layers(self):
        if self.busy or self.view_only or self.open_folder is not None:
            return
        indices = self.layers.selected_layers()
        if len(indices) < 2:
            return
        folders = self.p.get('layer_folders',{})
        name,ok = QInputDialog.getText(self,tr('Сгруппировать'),tr('Название'),
                                       text=f"{tr('Группа слоёв')} {len(folders)+1}")
        if ok and name.strip():
            self.set_layer_folder(indices,str(E.uuid.uuid4()),name.strip())

    def set_layer_folder(self,indices,folder_id,name=None):
        if not indices or self.busy or self.view_only:
            return
        self.checkpoint()
        moved={self.p['layers'][i]['id'] for i in indices}
        for child in self.p['layers']:
            parent=M.parent_of(self.p,child)
            if parent and (child['id'] in moved)!=(parent['id'] in moved) and child.get('folder_id')!=folder_id:
                M.bind(self.p,child,None,self.motion_time(),elapsed=self.canvas.spin_elapsed(child))
        if name is not None:
            self.p.setdefault('layer_folders',{})[folder_id] = {'name':name}
        for index in indices:
            layer = self.p['layers'][index]
            if layer.get('folder_id') != folder_id:
                layer = LG.bake_layer(layer,LG.parent(self.p,layer))
                self.p['layers'][index] = layer
            if folder_id is None:
                layer.pop('folder_id',None)
            else:
                layer['folder_id'] = folder_id
        if folder_id is not None:
            self.p['layer_folders'][folder_id]['collapsed'] = False
        self.sel = self.sel if self.sel in indices else indices[0]
        self.remove_empty_layer_folders()
        self.refresh()

    def rename_layer_folder(self,folder_id):
        folder = self.p['layer_folders'][folder_id]
        name,ok = QInputDialog.getText(self,tr('Переименовать группу'),tr('Название'),
                                       text=folder['name'])
        if ok and name.strip() and name.strip() != folder['name']:
            self.checkpoint()
            folder['name'] = name.strip()
            self.refresh()

    def dissolve_layer_folder(self,folder_id):
        indices = [i for i,layer in enumerate(self.p['layers']) if layer.get('folder_id') == folder_id]
        self.set_layer_folder(indices,None)

    def remove_empty_layer_folders(self):
        active = {layer.get('folder_id') for layer in self.p['layers']}
        folders = self.p.get('layer_folders',{})
        for key in folders.keys() - active:
            del folders[key]

    def select(self,i,folder=None):
        self.pen_points=None
        if i != self.sel or folder != self.selected_folder:
            if self.canvas.path_target is not None:
                MU.end_path(self.canvas,False)
            self.anchor_button.setChecked(False)
        self.sel,self.selected_folder=i,folder
        self.fields()
        self.canvas.update()
        self.track.update()

    def transform_target(self):
        if self.selected_folder is not None:
            return self.p.get('layer_folders',{}).get(self.selected_folder)
        return self.layer()

    def motion_time(self):
        if self.preview:
            return self.a.currentText(),self.b.currentText(),self.t
        state = self.state.currentText()
        if state in ('Home','Unlock'):
            return 'Lock',state,1.
        return state,'Home',0.

    def display_pose(self,layer,elapsed=None):
        if layer.get('motion') or self.p.get('camera_shake'):
            pose = M.pose(self.p,layer,*self.motion_time(),self.open_folder is None,self.canvas.spin_elapsed(layer) if elapsed is None else elapsed)
            return spun_pose(layer,pose,self.canvas.spin_elapsed(layer) if elapsed is None else elapsed)
        pose = E.pose5(layer,self.pose(layer))
        group = LG.parent(self.p,layer) if self.open_folder is None else None
        if group:
            pose = LG.combine(group['pivot'],self.pose(group),pose)
        return spun_pose(layer,pose,self.canvas.spin_elapsed(layer) if elapsed is None else elapsed)
    def pick_transition(self):
        d=QDialog(self);d.setWindowTitle(tr('Состояния перехода'));f=QFormLayout(d);a=QComboBox();b=QComboBox();a.addItems(E.STATES if self.p.get('manual_ios_states') else ['Lock','Home']);b.addItems(E.STATES if self.p.get('manual_ios_states') else ['Lock','Home']);a.setCurrentText(self.a.currentText());b.setCurrentText(self.b.currentText());f.addRow(tr('Начало'),a);f.addRow(tr('Конец'),b);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);f.addRow(buttons)
        if d.exec():
            if a.currentText()==b.currentText():return self.error(tr('Выбери два разных состояния'))
            self.a.setCurrentText(a.currentText());self.b.setCurrentText(b.currentText());self.transition_label.setText(a.currentText().upper()+' → '+b.currentText().upper());self.go_time(0)
    def go_time(self,v):
        self.timer.stop();self.seek_time(v)
    def graph(self):
        l=self.transform_target()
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
        l=self.transform_target()
        if not self.preview:return l['poses'][self.state.currentText()]
        if self.t<=0:return l['poses'][self.a.currentText()]
        if self.t>=1:return l['poses'][self.b.currentText()]
        v=list(self.pose(l));return l.setdefault('keys',{}).setdefault(self.transition(),{}).setdefault(str(round(self.t,3)),v)
    def fields(self,*,synced=False):
        if not synced:self.sync_states()
        l=self.layer()
        self.whip.setEnabled(bool(l))
        self.parent_button.setEnabled(bool(l))
        self.layer_properties.setVisible(bool(l))
        for section in self.layer_sections:section.setVisible(bool(l))
        target = self.transform_target()
        self.transform_properties.setVisible(bool(target))
        self.video_button.setVisible(bool(l and l.get('frames')))
        self.puppet_button.setVisible(puppet.supported(l))
        self.puppet_action.setEnabled(puppet.supported(l) and not self.view_only)
        self.photo_button.setVisible(bool(l and not l.get("is_null") and not l.get('frames') and not l.get('particles')))
        self.mask_button.setVisible(bool(l and not l.get("is_null") and not l.get('particles')))
        self.mask_button.setText(tr('Автомаска видео') if l and l.get('frames') else tr('Автомаска'))
        self.key_button.setEnabled(bool(target) and not self.view_only)
        self.time_label.setText(f"{self.t * self.p['duration']:.2f} s")
        if not target:
            return
        if l:
            self.depth_button.setEnabled(l['group'] != E.CLOCK_DEPTH_GROUP)
            self.spin_button.setVisible(supports_spin(l))
            rpm = spin_rpm(l)
            self.spin_button.setText(f"{tr('Анимация изображения')} · {rpm:+g} RPM"
                                     if rpm else tr('Анимация изображения'))
            self.name.setText(l['name'])
            self.group.setCurrentIndex(max(0,self.group.findData(l['group'])))
        self.ease.blockSignals(True)
        self.ease.setCurrentText(target.get('ease','smooth'))
        self.ease.blockSignals(False)
        for k,v in zip(('x','y','scale','opacity','rotation'),self.pose(target)):
            self.spins[k].setValue(v)
    def apply(self):
        if self.view_only:return
        l=self.transform_target()
        if not l:return
        self.checkpoint()
        v=[self.spins[k].value() for k in ('x','y','scale','opacity','rotation')]
        if self.selected_folder is None:
            l['name']=self.name.text()
            l['group']=self.group.currentData()
            retain_anchor(l,E.pose5(l,self.pose(l)),v)
        if self.preview and 0<self.t<1:l.setdefault('keys',{}).setdefault(self.transition(),{})[str(round(self.t,3))]=v
        else:l['poses'][self.a.currentText() if self.preview and self.t==0 else self.b.currentText() if self.preview else self.state.currentText()]=v
        self.refresh()
    def fit_layer(self,cover=False):
        l=self.layer()
        if not l or self.view_only:return
        self.checkpoint();v=self.edit_pose();w,h=self.screen_size();v[:3]=[w/2,h/2,min(8,max(.01,(max if cover else min)(w/l['w'],h/l['h'])))];self.fields();self.canvas.update()
    def toggle_anchor_tool(self,enabled):
        self.pen_points = None
        if enabled:
            self.statusBar().showMessage(tr('Укажите ось на изображении или перетащите перекрестие'))
        else:
            self.statusBar().clearMessage()
        self.canvas.update()

    def edit_image_spin(self):
        layer = self.layer()
        if self.busy or self.view_only or not supports_spin(layer):
            return
        current = int(spin_rpm(layer))
        rpm, accepted = QInputDialog.getInt(
            self,tr('Анимация изображения'),
            tr('Скорость, об/мин (+ по часовой, − против, 0 выключает)'),
            current or 30,-120,120,
        )
        if not accepted or rpm == current:
            return
        self.checkpoint()
        if rpm:
            layer['spin_rpm'] = rpm
        else:
            layer.pop('spin_rpm',None)
        self.refresh()

    def place_in_front_of_clock(self):
        layer = self.layer()
        if self.busy or self.view_only or not layer or layer['group'] == E.CLOCK_DEPTH_GROUP:
            return
        self.checkpoint()
        layer['group'] = E.CLOCK_DEPTH_GROUP
        self.refresh()

    def center_layer(self):
        l=self.layer()
        if not l or self.view_only:return
        self.checkpoint();self.edit_pose()[:2]=[v/2 for v in self.screen_size()];self.fields();self.canvas.update()
    def change_ease(self,v):
        target = self.transform_target()
        if target:
            self.checkpoint()
            target['ease']=v
            self.canvas.update()
    def sync(self, *_):
        self.p['name'] = self.title.text()
        self.update_composition_title()
        self.p.update({key: spin.value() for key, spin in self.params.items()})
        self.time_label.setText(f"{self.t * self.p['duration']:.2f} s")
        self.track.update()
    def state_change(self,*_):self.preview=False;self.timer.stop();self.fields();self.canvas.update()
    def transition_change(self,*_):self.scrub(self.slider.value())
    def scrub(self,v):
        self.t=v/1000
        self.preview=True
        self.canvas.refine.start(130)
        self.time_label.setText(f"{self.t * self.p['duration']:.2f} s")
        target=self.transform_target()
        if target:
            for k,value in zip(('x','y','scale','opacity','rotation'),self.pose(target)):
                self.spins[k].setValue(value)
        self.canvas.update()
        self.track.update()
    def seek_time(self,value):
        if self.slider.value()==value:self.scrub(value)
        else:self.slider.setValue(value)

    def step_frame(self,d):
        self.timer.stop();self.seek_time(max(0,min(1000,self.slider.value()+d*max(1,round(1000/(30*self.p['duration']))))))
    def play(self):self.mode_switch.setCurrentIndex(1);self.sync();self.start=time.monotonic();self.timer.start(16)
    def tick(self):
        t=min(1,(time.monotonic()-self.start)/self.p['duration']);self.slider.setValue(int(t*1000))
        if t>=1:
            if self.loop.isChecked():self.start=time.monotonic()
            else:self.timer.stop()
    def stop(self):self.timer.stop();self.mode_switch.setCurrentIndex(0);self.scrub(self.slider.value())
    def del_key(self):
        if self.view_only:return
        target = self.transform_target()
        if target:
            keys=target.get('keys',{}).get(self.transition(),{})
            if keys:self.checkpoint();del keys[min(keys,key=lambda k:abs(float(k)-self.t))];self.refresh()
    def copy_pose(self):
        if self.view_only:return
        target = self.transform_target()
        if target:
            self.checkpoint()
            v=list(self.pose(target))
            target['poses']={k:v.copy() for k in E.STATES}
            self.refresh()
    def error(self,e):QMessageBox.warning(self,tr('Ошибка'),str(e))
    def append(self,l):
        E.normalize_rotation(l)
        self.checkpoint()
        self.add_new_layers([l])
        self.refresh()

    def add_new_layers(self,layers):
        if self.open_folder:
            for layer in layers:
                layer['folder_id'] = self.open_folder
        self.p['layers'].extend(layers)
        self.sel = len(self.p['layers'])-1
        self.selected_folder = None
    def add_path(self,f):
        source, project, screen = Path(f), self.p, self.screen_size()

        def work(control):
            data = source.read_bytes()
            control.check()
            return project, E.make_layer(data, source.stem, screen)

        self.job('image', work)
    def add(self):
        if self.busy or self.view_only:
            return
        f=choose(self)
        if f:self.add_path(f)
    def duplicate(self):
        if self.layer():l=copy.deepcopy(self.layer());l['id']=str(E.uuid.uuid4()).upper();l['name']+=' copy';self.append(l)
    def hide(self):
        if self.layer():self.checkpoint();self.layer()['hidden']=not self.layer().get('hidden',False);self.refresh()
    def delete(self):
        if not self.layer() or self.busy or self.view_only:return
        self.checkpoint()
        for child in self.p['layers']:
            if M.parent_of(self.p,child) is self.layer():
                M.bind(self.p,child,None,self.motion_time(),elapsed=self.canvas.spin_elapsed(child))
        self.p['layers'].pop(self.sel)
        self.remove_empty_layer_folders()
        self.sel=min(self.sel,len(self.p['layers'])-1)
        self.refresh()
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
            try:p=read_project(f);p.setdefault("device",D.DEFAULT);assert all(k in p for k in fresh());self.checkpoint();self.restore(p)
            except Exception as e:self.error(e)
    def save(self):
        self.sync();self.sync_states();f=choose(self,True,'project',self.p['name']+'.xsibn')
        if f:
            try:write_project(f,self.p);self.statusBar().showMessage(tr('Сохранено: ')+f)
            except Exception as e:self.error(e)
    _save_pool=None
    _saving=None

    def schedule_autosave(self):
        self.autosave(background=True)

    def check_autosave(self):
        if self._saving is None or not self._saving.done():return
        task,self._saving=self._saving,None
        try:task.result()
        except Exception as e:
            self.statusBar().showMessage(tr('Автосохранение')+' · '+str(e))
            report_exception(*sys.exc_info())

    def autosave(self,*,background=False):
        if not (self.p['layers'] or self.p.get('assets')):return
        if self._saving and not self._saving.done():return
        self.check_autosave()
        try:
            self.sync_states()
            folder=data_dir()
            folder.mkdir(parents=True,exist_ok=True)
            target=folder/'autosave.xsibn'
            if background:
                from concurrent.futures import ThreadPoolExecutor
                if self._save_pool is None:
                    self._save_pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='autosave')
                # Only mutable project data is copied. Immutable frame strings are shared.
                self._saving=self._save_pool.submit(write_project,target,copy.deepcopy(self.p),background=True)
            else:
                write_project(target,self.p)
        except Exception as e:
            self.statusBar().showMessage(tr('Автосохранение')+' · '+type(e).__name__+' '+str(e))
            report_exception(*sys.exc_info())

    def import_tendies(self):
        if self.busy or self.view_only:
            return
        path = choose(self, kind='tendies')
        if not path:
            return
        current = self.p

        def work(control):
            project = fresh()
            layers = E.import_layers(path, checkpoint=control.check)
            project.update(name=Path(path).stem, layers=layers, device=E.import_device(path))
            # Preserve authored sleep geometry before restore() synchronizes aliases.
            if any(l['poses']['Sleep']!=l['poses']['Lock'] for l in layers):
                project['manual_ios_states']=True
            return current, project

        self.job('tendies_import', work)
    def video(self):
        if self.busy:return
        ffmpeg=ffmpeg_path()
        if not ffmpeg:self.error(tr('FFmpeg не найден. Установите FFmpeg или положите ffmpeg.exe рядом с программой.'));return
        f=choose(self,kind='video')
        if not f:return
        quality=self.video_quality(f,ffmpeg)
        if quality is None:return
        screen=self.screen_size()
        project = self.p

        def work(control):
            asset = R.load(f, ffmpeg, **quality, checkpoint=control.check)
            control.check()
            return project, R.instantiate(asset, screen)

        self.job('video',work)

    def report_progress(self, label, completed=0, total=0, filename=''):
        # The worker publishes the latest update. Only the GUI thread touches widgets.
        self.job_progress = label, completed, total, filename

    def show_job_progress(self):
        label, completed, total, filename = self.job_progress
        if self.job_control.cancelled:
            label, total, filename = 'Отмена операции…', 0, ''
        self.progress_label.setText(tr(label))
        self.progress_label.setToolTip(filename)
        self.progress_bar.setToolTip(filename)
        self.progress_bar.setRange(0, total)
        self.progress_bar.setTextVisible(bool(total))
        self.progress_bar.setFormat('%v / %m')
        if total:
            self.progress_bar.setValue(completed)

    def job(self,k,fn):
        if self.busy:
            return
        self.busy=True
        control = self.job_control = JobControl()
        labels = {
            'assets': 'Импорт файлов…', 'direct_assets': 'Импорт файлов…',
            'image': 'Импорт изображения…', 'video': 'Декодирование видео…',
            'tendies_import': 'Чтение .tendies…', 'export': 'Подготовка .tendies…',
            'clip': 'Экспорт MP4…', 'ai_video': 'Автомаска видео', 'ai': 'Автомаска',
        }
        self.report_progress(labels.get(k, 'Обработка…'))
        self.statusBar().clearMessage()
        self.show_job_progress()
        self.progress_label.show()
        self.progress_bar.show()
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()

        def worker():
            try:
                control.check()
                result = fn(control)
                control.check()
                self.jobs.put((k, result))
            except JobCancelled:
                self.jobs.put(('cancelled', None))
            except Exception as exc:
                self.jobs.put(('error', str(exc)))

        threading.Thread(target=worker,daemon=True).start()

    def cancel_job(self):
        if self.busy and self.job_control.cancel():
            self.cancel_button.setEnabled(False)
            self.show_job_progress()

    def poll(self):
        self.check_autosave()
        if self.busy:
            self.show_job_progress()
        try:k,v=self.jobs.get_nowait()
        except queue.Empty:return
        cancelled = k == 'cancelled' or self.job_control.cancelled
        self.busy = False
        self.job_control = None
        self.progress_label.hide()
        self.progress_bar.hide()
        self.cancel_button.hide()
        if self.close_after_job:
            self.close_after_job = False
            QTimer.singleShot(0, self.close)
        if cancelled:
            self.statusBar().showMessage(tr('Операция отменена'))
            return
        if k in ('assets','direct_assets'):
            project,assets,errors=v
            if project is not self.p:return
            existing={a['id'] for a in self.p.get('assets',[])};new=[]
            for a in assets:
                if a['id'] not in existing:new.append(a);existing.add(a['id'])
            if k=='direct_assets' and assets:
                layers=[R.instantiate(a,self.screen_size()) for a in assets]
                self.checkpoint();had_video=any(l.get('frames') for l in self.p['layers'])
                self.p.setdefault('assets',[]).extend(new);self.add_new_layers(layers)
                if not had_video and any(l.get('frames') for l in layers):self.params['duration'].setValue(max(len(l['frames'])/l['video_fps'] for l in layers if l.get('frames')))
                self.refresh();self.statusBar().showMessage(tr('Добавлено слоёв: ')+str(len(layers)))
            else:
                if new:self.checkpoint();self.p.setdefault('assets',[]).extend(new);self.asset_list.reload()
                self.statusBar().showMessage(tr('Импортировано ресурсов: ')+str(len(new)))
            if errors:self.error('\n'.join(errors))
        elif k=='error':self.error(v)
        elif k == 'ai_video':
            project,ident,current,source,frames,settings = v
            if project is not self.p:
                return
            for layer in self.p['layers']:
                if layer['id'] != ident or layer.get('frames') is not current:
                    continue
                try:
                    E.video_budget([dict(x,frames=frames) if x is layer else x for x in self.p['layers']])
                except ValueError as exc:
                    self.error(exc)
                    return
                self.checkpoint()
                layer.update(original_frames=source, frames=frames, image=frames[0], video_mask_settings=settings)
                self.canvas.cache.clear()
                self.refresh()
                self.statusBar().showMessage(tr('Автомаска готова'))
                break
        elif k=='ai':
            project,ident,current,source,data,settings=v
            if project is not self.p:return
            for l in self.p['layers']:
                if l['id']==ident and l['image']==current:
                    self.checkpoint()
                    l.update(original_image=source,image=data,photo_mask_settings=settings,
                             photo_mask_result=photo_edit.digest(data))
                    self.canvas.cache.clear()
                    self.refresh()
                    self.statusBar().showMessage(tr('Автомаска готова'))
                    break
        elif k=='clip':self.statusBar().showMessage(tr('MP4 сохранён: ')+v)
        elif k in ('image', 'video', 'tendies_import'):
            current, imported = v
            if current is not self.p:
                return
            if k == 'tendies_import':
                self.checkpoint()
                self.restore(imported)
                self.sel = 0 if self.p['layers'] else -1
                self.refresh()
                self.statusBar().showMessage(tr('Импорт PNG-слоёв; неизвестные эффекты не перенесены'))
            else:
                self.mode_switch.setCurrentIndex(0)
                self.append(imported)
                if k == 'video':
                    self.match_video()
                    self.go_time(0)
                self.statusBar().showMessage(tr('Добавлено слоёв: ') + '1')
        else:self.last_export=v;self.statusBar().showMessage(tr('Экспорт: ')+v)
    def export_project(self):
        project = copy.deepcopy(self.p)
        project['name'] = self.title.text()
        project.update({key: spin.value() for key, spin in self.params.items()})
        return project

    def export(self):
        if self.busy:
            return
        project = self.export_project()
        dialog = ExportDialog(self, project)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        mode, fps, scale = dialog.options()
        compact = dialog.compact.isChecked()
        nested_rotation = dialog.nested_rotation.isChecked()
        path = choose(self, True, 'tendies', project['name'] + '.tendies')
        if not path:
            return

        def work(control):
            if mode in ('motion','motion_loop'):
                def motion_write(target):
                    M.export_motion(project,target,fps,scale,control.check,self.report_progress,
                                    loop=mode=='motion_loop',compact=compact)
                return control.export(path,motion_write)
            flattened = LG.bake(project,endpoints_only=mode != 'advanced',checkpoint=control.check)

            def write(target):
                if mode in ('state', 'loop', 'pingpong', 'particle'):
                    self.report_progress('Подготовка видеотекстур…')
                    prepare_video(flattened, fps, scale, checkpoint=control.check)
                    self.report_progress('Сборка .tendies…')
                    E.export_video(flattened, target, autoreverse=mode == 'pingpong',
                                   state_driven=mode == 'state', checkpoint=control.check, nested_rotation=nested_rotation)
                else:
                    self.report_progress('Обработка слоёв…')
                    baked = F.baked_project(flattened, checkpoint=control.check)
                    self.report_progress('Сборка .tendies…')
                    E.export_v2(baked, target, mode == 'advanced', checkpoint=control.check, nested_rotation=nested_rotation)

            return control.export(path, write)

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
    sys.excepthook=report_exception
    app=QApplication(sys.argv);app.setApplicationName('Tendies Studio');app.setApplicationVersion('9.2.3');app.setOrganizationName('XSIBN');app.setStyle('Fusion');app.setWindowIcon(QIcon(str(ASSETS/'icon.png')));app.setStyleSheet(STYLE);w=Studio();w.show();sys.exit(app.exec())
