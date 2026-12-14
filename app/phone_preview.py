"""Interactive preview of exported poses; system chrome is simulated, never exported."""
import copy,time,math,base64
import themes
import motion as M
import motion_ui as MU
from PyQt6.QtCore import Qt,QTimer,QRectF,QPointF
from PyQt6.QtGui import QPainter,QPainterPath,QColor,QPixmap,QFont,QPen
from PyQt6.QtWidgets import QDialog,QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QCheckBox,QLabel,QPushButton
import engine as E, effects as F, devices as D, professional as P
from phone_model import PROFILES,default_profile,PhoneState,home_fraction,cutout_geometry,profiles_for_device
from localization import LANGUAGE
import layer_groups as LG
from image_motion import spun_pose, spin_rpm

def native_scene(project):
    p=LG.bake(copy.deepcopy(project),endpoints_only=True);p['manual_ios_states']=False
    scene=E.stable_project(E.synchronize_ios_states(F.baked_project(p)))
    original={l['id']:l for l in p['layers']}
    for l in scene['layers']:
        src=original[l['id']]
        if src.get('frames'):
            angle=E.pose5(src,src['poses']['Lock'])[4] if not E.caml_rotation(src) else 0
            frames=[F.layer_image(src,f) for f in src['frames']]
            if angle:frames=[base64.b64encode(E.png(E.decode(f).rotate(angle,E.Image.Resampling.BICUBIC,expand=True))).decode() for f in frames]
            l['frames']=frames
        elif F.particle_mode(src) != 'static':
            l['particle_rotation'] = E.pose5(src,src['poses']['Lock'])[4] if not E.caml_rotation(src) else 0
    return scene
def pose(l,t):
    a=E.pose5(l,l['poses']['Lock']);b=E.pose5(l,l['poses']['Home']);return [x+(y-x)*t for x,y in zip(a,b)]
class PhoneCanvas(QWidget):
    def __init__(self,project,profile):
        super().__init__();self.project=copy.deepcopy(project);self.scene=native_scene(project);self.profile=profile;self.machine=PhoneState(profile.aod);self.value=0.;self.drag=None;self.anim=None;self.target=None;self.progress=0.;self.dark=False;self.chrome=True;self.full=True;self.frames=0;self.fps=0.;self.last=time.monotonic();self.cache={};self.surface=None;self.surface_key=None;self.playback_mode="State-driven";self.playback_start=time.monotonic();self.spin_epoch=self.playback_start;self.has_spin=any(spin_rpm(layer) for layer in self.scene['layers']);self.setMinimumSize(240,260);self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.timeout.connect(self.tick);self.timer.start(round(1000/profile.fps))
    def set_profile(self,p):
        self.profile=p;self.machine=PhoneState(p.aod);self.value=0;self.anim=None;self.drag=None;self.surface_key=None;self.timer.setInterval(round(1000/p.fps));self.update()
    def animate(self,state):
        self.anim=(time.monotonic(),self.value,home_fraction(state));self.update()
    def set_playback_mode(self,mode):
        self.playback_mode=mode;self.playback_start=time.monotonic();self.surface_key=None;self.update()
    def tick(self):
        if (self.has_spin or self.playback_mode in ("Loop","Ping-pong") or
                any(F.particle_mode(layer) == 'loop' for layer in self.scene['layers'])):
            self.update()
        if self.anim:
            start,a,b=self.anim;t=min(1,(time.monotonic()-start)/max(.05,float(self.project.get("duration",.55))));self.value=a+(b-a)*(1-(1-t)**3)
            if t>=1:self.anim=None
            self.update()
        now=time.monotonic()
        if now-self.last>=1:self.fps=self.frames/(now-self.last);self.frames=0;self.last=now;self.update()
    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton:return
        if self.power.contains(e.position()):self.machine.power();self.animate(self.machine.state);return
        if not self.screen.contains(e.position()):return
        if self.machine.state in ('Off','AOD'):self.machine.tap();self.animate(self.machine.state);return
        self.anim=None;self.drag=(e.position(),time.monotonic(),self.value);self.target=None;self.progress=0
    def mouseMoveEvent(self,e):
        if self.drag is None:return
        start,_,initial=self.drag;x=(start.x()-self.screen.x())/self.screen.width();y=(start.y()-self.screen.y())/self.screen.height();dx=(e.position().x()-start.x())/self.screen.width();dy=(e.position().y()-start.y())/self.screen.height()
        self.target=self.machine.gesture(x,y,dx,dy);self.progress=min(1,max(abs(dx),abs(dy))/.68) if self.target else 0
        self.value=initial+(home_fraction(self.target)-initial)*self.progress if self.target else initial;self.update()
    def mouseReleaseEvent(self,e):
        if self.drag is None:return
        _,start,_=self.drag;self.machine.commit(self.target,self.progress,self.progress/max(.01,time.monotonic()-start));self.drag=None;self.animate(self.machine.state)
    def paintEvent(self,e):
        self.frames+=1;p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);p.fillRect(self.rect(),themes.color('#101117'));w,h,pw,ph,_=self.profile.size;s=min((self.width()-82)/w,(self.height()-52)/h);self.screen=QRectF((self.width()-w*s)/2,14,w*s,h*s);r=self.screen;self.power=QRectF(r.right()+5,r.top()+h*s*.22,15,66*s+20)
        p.setPen(QPen(themes.color('#777483'),1));p.setBrush(themes.color('#292a32'));p.drawRoundedRect(r.adjusted(-7,-7,7,7),36*s,36*s);p.setBrush(themes.color('#9e91ba'));p.drawRoundedRect(self.power,4,4)
        p.save();clip=QPainterPath();clip.addRoundedRect(r,31*s if self.profile.cutout!='none' else 4,31*s if self.profile.cutout!='none' else 4);p.setClipPath(clip);p.translate(r.topLeft());p.scale(s,s)
        state=self.machine.state;sw,sh=D.size(self.scene);p.fillRect(QRectF(0,0,w,h),QColor(self.scene['bg']))
        if state!='Off':
            # Render wallpaper to actual device-pixel backing surface, then scale only for presentation.
            shade = 155 if state == 'AOD' else 42 if self.dark else 0
            rw,rh=(pw,ph) if self.full else (max(1,pw//2),max(1,ph//2));elapsed=time.monotonic()-self.playback_start
            indices = {}
            for layer in self.scene['layers']:
                if F.particle_mode(layer) != 'static':
                    indices[layer['id']] = F.particle_index(layer, elapsed, self.value)
                elif layer.get('frames'):
                    indices[layer['id']] = E.playback_frame_index(len(layer['frames']), self.value,
                        self.playback_mode, elapsed, layer.get('video_fps',12))
            spin_time = int((time.monotonic()-self.spin_epoch)*30)/30 if self.has_spin else 0
            self.motion_progress = self.value
            if M.active(self.project) and self.playback_mode != 'State-driven':
                steps = max(2,round(self.project['duration']*30))
                self.motion_progress = E.playback_frame_index(steps,self.value,self.playback_mode,elapsed,30)/(steps-1)
            key=(rw,rh,self.value,shade,tuple(indices.items()),spin_time,self.motion_progress)
            if key!=self.surface_key:
                self.surface = (
                    self.render_groups(rw, rh, sw, sh, E.GROUPS[:1], indices, shade, spin_time),
                    self.render_groups(rw, rh, sw, sh, E.GROUPS[1:], indices, shade, spin_time),
                )
                self.surface_key = key
            background, above_clock = self.surface
            target = QRectF(0,0,w,h)
            p.drawPixmap(target, background, QRectF(background.rect()))
            if self.chrome:
                self.draw_clock(p,w,h,state)
            p.drawPixmap(target, above_clock, QRectF(above_clock.rect()))
            if self.chrome:
                self.draw_chrome(p,w,h,state)
        else:p.fillRect(QRectF(0,0,w,h),QColor('black'))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('black'))
        geometry=cutout_geometry(self.profile,w)
        if geometry:
            x,y,cw,ch,radius=geometry;p.drawRoundedRect(QRectF(x,y,cw,ch),radius,radius)
        p.restore();p.setPen(themes.color('#b4a7d6'));p.setFont(QFont('Sans Serif',10));p.drawText(QRectF(0,r.bottom()+10,self.width(),30),Qt.AlignmentFlag.AlignCenter,f'{state} • {self.fps:.0f} paint / {self.profile.fps} FPS • {pw} × {ph}')
    def render_groups(self, rw, rh, sw, sh, groups, indices, shade, spin_time):
        surface = QPixmap(rw, rh)
        surface.fill(QColor(self.scene['bg']) if 'Background' in groups else Qt.GlobalColor.transparent)
        q = QPainter(surface)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        q.scale(rw/sw, rh/sh)
        if M.active(self.project):
            for group in groups:
                for _,layer in M.ordered(self.project,group,self.motion_progress):
                    MU.draw_sprites(q,self.project,layer,'Lock','Home',self.motion_progress,rw/sw,True,True,None)
            groups = ()
        for group in groups:
            for layer in self.scene['layers']:
                if layer['group'] != group:
                    continue
                x,y,z,o,rot = spun_pose(layer,pose(layer,self.value),spin_time)
                frames = layer.get('frames')
                index = indices.get(layer['id'], -1)
                cache_key = layer['id'],index
                pixmap = self.cache.get(cache_key)
                if pixmap is None:
                    pixmap = QPixmap()
                    if F.particle_mode(layer) != 'static':
                        data = F.layer_image(layer, F.particle_frame(layer,index))
                        angle = layer.get('particle_rotation',0)
                        if angle:
                            image = E.decode(data).rotate(angle,E.Image.Resampling.BICUBIC,expand=True)
                            data = base64.b64encode(E.png(image))
                    else:
                        data = frames[index] if frames else layer['image']
                    pixmap.loadFromData(base64.b64decode(data))
                    E.cache_pixmap(self.cache,cache_key,pixmap)
                q.save()
                q.translate(x,sh-y)
                q.rotate(-rot)
                q.setOpacity(max(0,min(1,o)))
                width,height = layer['w']*z,layer['h']*z
                q.drawPixmap(QRectF(-width/2,-height/2,width,height),pixmap,QRectF(pixmap.rect()))
                q.restore()
        if shade:
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
            q.fillRect(QRectF(0,0,sw,sh),QColor(0,0,0,shade))
        q.end()
        return surface

    def draw_clock(self,p,w,h,state):
        if state in ('Lock','Notifications','AOD') or (self.drag and self.target in ('Lock','Notifications')):
            p.save()
            p.setPen(QColor('white'))
            p.setOpacity((1-self.value) if state!='AOD' else .65)
            p.setFont(QFont('Sans Serif',18));p.drawText(QRectF(0,65,w,35),Qt.AlignmentFlag.AlignCenter,time.strftime('%A, %d %B'))
            p.setFont(QFont('Sans Serif',72,QFont.Weight.Bold));p.drawText(QRectF(0,100,w,112),Qt.AlignmentFlag.AlignCenter,'9:41')
            p.restore()

    def draw_chrome(self,p,w,h,state):
        p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',12));p.drawText(QRectF(16,12,100,30),Qt.AlignmentFlag.AlignCenter,'9:41');p.drawText(QRectF(w-88,12,78,30),Qt.AlignmentFlag.AlignCenter,'▮▮▮  ▰')
        if state in ('Lock','Notifications','AOD') or (self.drag and self.target in ('Lock','Notifications')):
            if state=='Notifications':p.setFont(QFont('Sans Serif',16));p.drawText(QRectF(0,240,w,60),Qt.AlignmentFlag.AlignCenter,'Notification Center')
            if state=='Lock':
                p.setBrush(QColor(0,0,0,95));p.setPen(Qt.PenStyle.NoPen)
                for x in (45,w-45):p.drawEllipse(QPointF(x,h-75),24,24)
                p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',12));p.drawText(QRectF(0,h-42,w,28),Qt.AlignmentFlag.AlignCenter,'Swipe up to unlock')
        if state=='Home' or self.value>0 and state not in ('AOD','Off','Control','Camera','Widgets'):
            p.setOpacity(self.value);p.setPen(Qt.PenStyle.NoPen)
            for i in range(24):
                x=20+(i%4)*(w-40)/4;y=82+(i//4)*83;p.setBrush(QColor.fromHsv((i*39)%360,100,190,215));p.drawRoundedRect(QRectF(x,y,57,57),14,14)
            p.setBrush(QColor(255,255,255,55));p.drawRoundedRect(QRectF(12,h-104,w-24,82),24,24);p.setOpacity(1)
        if state in ('Control','Widgets','Camera'):
            p.fillRect(QRectF(0,0,w,h),QColor(15,18,26,190));p.setPen(QColor('white'));p.setFont(QFont('Sans Serif',24));p.drawText(QRectF(0,75,w,90),Qt.AlignmentFlag.AlignCenter,{'Control':'Control Center','Widgets':'Widgets','Camera':'Camera'}[state])
            if state=='Control':
                p.setBrush(QColor(110,115,140,190));p.setPen(Qt.PenStyle.NoPen)
                for i in range(8):p.drawRoundedRect(QRectF(25+i%2*(w/2),180+i//2*105,w/2-40,85),20,20)
        p.setBrush(QColor('white'));p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(QRectF(w/2-65,h-10,130,4),2,2)
class PhoneDialog(QDialog):
    def __init__(self,parent,project):
        super().__init__(parent);self.setWindowTitle('Interactive iPhone Preview');self.resize(660,660);layout=QVBoxLayout(self);row=QHBoxLayout();layout.addLayout(row);self.phone=PhoneCanvas(project,default_profile(project));models=QComboBox();models.addItems([v.name for v in profiles_for_device(project.get("device",D.DEFAULT))]);models.setCurrentText(self.phone.profile.name);models.currentTextChanged.connect(lambda n:(project.__setitem__('preview_model',n),self.phone.set_profile(PROFILES[n])));row.addWidget(models,1)
        options = QHBoxLayout()
        layout.addLayout(options)
        for label,attr,checked in [('Dark','dark',False),('iOS UI','chrome',True),('Native pixels','full',True)]:
            c=QCheckBox(label);c.setChecked(checked);c.toggled.connect(lambda v,a=attr:(setattr(self.phone,a,v),self.phone.update()));options.addWidget(c)
        if M.active(project) or any(l.get('frames') for l in project['layers']):
            playback=QComboBox();playback.addItems(['State-driven','Loop','Ping-pong','Still']);playback.currentTextChanged.connect(self.phone.set_playback_mode);row.addWidget(playback)
        b=QPushButton('Full screen');b.clicked.connect(lambda:self.showNormal() if self.isFullScreen() else self.showFullScreen());row.addWidget(b);layout.addWidget(self.phone,1);hint=QLabel('Свайп снизу ↑ • сверху слева ↓ уведомления • справа ↓ управление • боковая кнопка' if LANGUAGE=='ru' else 'Drag up to unlock • top-left down: notifications • top-right down: controls • side button: power');hint.setWordWrap(True);layout.addWidget(hint);note=QLabel('Native export poses • simulated iOS UI/timing • actual device FPS may vary');note.setWordWrap(True);layout.addWidget(note)
    def done(self,result):self.phone.timer.stop();super().done(result)
