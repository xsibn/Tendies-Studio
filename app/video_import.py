"""Source-range selection with cancellable, asynchronous FFmpeg previews."""
import re
from pathlib import Path
from PyQt6.QtCore import Qt,QProcess,QTimer,QTime
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QSlider,
    QPushButton,QTimeEdit,QCheckBox,QComboBox,QDialogButtonBox)
from motion_ui import tx
from resources import scale_filter,crop_filter
from video_crop import CropCanvas
import engine as E


class VideoImport(QDialog):
    def __init__(self,parent,path,ffmpeg,native):
        super().__init__(parent)
        self.path=str(path)
        self.ffmpeg=ffmpeg
        self.setWindowTitle(tx('Фрагмент видео','Video range')+' · '+Path(path).name)
        self.resize(680,590)
        self.sample=None
        self.generation=0
        self.closing=False
        self.length=86399999
        root=QVBoxLayout(self)
        self.info=QLabel(tx('Чтение видео…','Reading video…'))
        root.addWidget(self.info)
        self.picture=CropCanvas(native)
        self.full_frame=None
        root.addWidget(self.picture,1)
        tools=QHBoxLayout()
        root.addLayout(tools)
        self.crop_toggle=QCheckBox(tx('Кадр iPhone','iPhone crop')+' · %d × %d'%tuple(native))
        tools.addWidget(self.crop_toggle)
        self.crop_info=QLabel()
        tools.addWidget(self.crop_info,1)
        reset=QPushButton(tx('Сбросить рамку','Reset crop'))
        reset.setEnabled(False)
        self.track=None
        self.follow=QPushButton(tx('Следить','Track'))
        self.follow.setToolTip(tx('Выберите кадр внутри фрагмента и нажмите на контрастную деталь персонажа. Нажмите повторно для отключения.',
                                  'Choose a frame within the clip and click a distinctive detail. Toggle again to disable tracking.'))
        self.follow.setCheckable(True)
        self.follow.setAutoDefault(False)
        self.follow.setEnabled(False)
        self.follow.toggled.connect(self.toggle_tracking)
        self.picture.picked.connect(self.pick_target)
        tools.addWidget(self.follow)
        self.crop_toggle.toggled.connect(self.clear_tracking)
        reset.clicked.connect(self.clear_tracking)
        reset.clicked.connect(self.picture.reset)
        self.crop_toggle.toggled.connect(reset.setEnabled)
        self.crop_toggle.toggled.connect(self.picture.enable)
        self.picture.changed.connect(self.crop_changed)
        tools.addWidget(reset)
        self.seek=QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0,0)
        root.addWidget(self.seek)
        def row():
            line=QHBoxLayout()
            root.addLayout(line)
            return line
        def time_field(line,ms):
            field=QTimeEdit(QTime.fromMSecsSinceStartOfDay(ms))
            field.setDisplayFormat('HH:mm:ss.zzz')
            field.setMaximumTime(QTime(23,59,59,999))
            field.setKeyboardTracking(False)
            line.addWidget(field)
            return field
        line=row()
        self.cursor=time_field(line,0)
        for label,first in [(tx('Начало здесь','Set in'),True),(tx('Конец здесь','Set out'),False)]:
            button=QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(lambda _,a=first:self.mark(a))
            line.addWidget(button)
        line=row()
        line.addWidget(QLabel(tx('От','In')))
        self.start=time_field(line,0)
        line.addWidget(QLabel(tx('До','Out')))
        self.end=time_field(line,3000)
        line=row()
        self.frame_ms=100
        self.fps=QComboBox()
        self.fps.addItems(['8','12','15','24','30','60'])
        self.fps.setCurrentText('24')
        line.addWidget(QLabel('FPS'))
        line.addWidget(self.fps)
        self.res=QComboBox()
        for box in [(360,780),(540,1170),(720,1560),tuple(native)]:
            self.res.addItem('%d × %d'%box,box)
        self.res.setCurrentIndex(2)
        line.addWidget(QLabel(tx('Предел размера','Fit within')))
        line.addWidget(self.res)
        self.res.addItem(tx('Исходное (до 3000 px)','Source (up to 3000 px)'),(3000,3000))
        self.lossless=QCheckBox(tx('Сжатие PNG без потерь','Lossless PNG compression'))
        self.lossless.setChecked(True)
        self.lossless.setToolTip(tx('Сохраняет все пиксели и FPS. Импорт может занять больше времени.',
                                   'Keeps every pixel and FPS. Import may take longer.'))
        root.addWidget(self.lossless)
        self.summary=QLabel()
        self.summary.setMinimumHeight(44)
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.ok=buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText(tx('Импортировать','Import'))
        self.ok.setEnabled(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.preview)
        self.probe=QProcess(self)
        self.process=QProcess(self)
        self.probe.finished.connect(self.metadata)
        self.probe.errorOccurred.connect(lambda _:self.info.setText(tx('Ошибка FFmpeg','FFmpeg error')))
        self.process.finished.connect(self.frame_ready)
        self.seek.valueChanged.connect(lambda ms:self.cursor.setTime(QTime.fromMSecsSinceStartOfDay(ms)))
        self.cursor.timeChanged.connect(self.scrub)
        self.start.timeChanged.connect(lambda:self.boundary(True))
        self.end.timeChanged.connect(lambda:self.boundary(False))
        self.res.currentIndexChanged.connect(self.request)
        self.fps.currentIndexChanged.connect(self.clear_tracking)
        self.fps.currentIndexChanged.connect(self.estimate)
        self.probe.start(ffmpeg,['-nostdin','-hide_banner','-i',self.path])

    def metadata(self):
        if self.closing:
            return
        text=bytes(self.probe.readAllStandardError()).decode(errors='replace')
        match=re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)',text)
        if match:
            h,m,s=map(float,match.groups())
            self.length=min(self.length,round((3600*h+60*m+s)*1000))
        else:
            self.length=86399999
        self.seek.setMaximum(max(0,self.length-1) if match else 600000)
        for field in [self.cursor,self.start,self.end]:
            field.setMaximumTime(QTime.fromMSecsSinceStartOfDay(self.length))
        fps=re.search(r'([\d.]+) fps',text)
        if fps:
            rate=float(fps.group(1))
            if rate>0:
                self.frame_ms=max(1,round(1000/rate))
            if 1<=rate<=60:
                label=f'{rate:g}'
                if self.fps.findText(label)<0:
                    self.fps.addItem(label)
                self.fps.setCurrentText(label)
        self.info.setText((QTime.fromMSecsSinceStartOfDay(self.length).toString('HH:mm:ss.zzz')
            if match else tx('Длительность неизвестна','Unknown duration'))+
            (' · '+fps.group(1)+' FPS' if fps else '')+
            tx('   ·   Фрагмент от 0,1 до 10 с','   ·   Clip length 0.1–10 s'))
        self.cursor.setTime(QTime(0,0))
        self.request()

    def mark(self,first):
        ms=self.cursor.time().msecsSinceStartOfDay()
        if first:
            self.start.setTime(self.cursor.time())
        else:
            self.end.setTime(QTime.fromMSecsSinceStartOfDay(self.length if ms==self.length-1 else ms))

    def boundary(self,first):
        self.clear_tracking()
        a,b=[f.time().msecsSinceStartOfDay() for f in (self.start,self.end)]
        if first and (b<=a or b-a>10000) and a<self.length:
            self.end.setTime(QTime.fromMSecsSinceStartOfDay(min(self.length,a+3000)))
        elif not first and (b<=a or b-a>10000) and b>=100 and a<self.length:
            self.start.setTime(QTime.fromMSecsSinceStartOfDay(max(0,b-3000)))
        self.cursor.setTime(QTime.fromMSecsSinceStartOfDay(a if first else max(0,b-1)))
        self.estimate()

    def scrub(self):
        ms=self.cursor.time().msecsSinceStartOfDay()
        if self.picture.picking and not self.start.time()<=self.cursor.time()<self.end.time():
            self.clear_tracking()
        self.position_crop()
        self.seek.blockSignals(True)
        self.seek.setValue(ms)
        self.seek.blockSignals(False)
        self.request()

    def frame_index(self):
        return round((self.preview_time()-self.start.time().msecsSinceStartOfDay())*float(self.fps.currentText())/1000)

    def position_crop(self):
        if self.track:
            self.picture.offset=self.track[max(0,min(self.frame_index(),len(self.track)-1))]
        else:
            self.picture.offset=None
        self.picture.update()

    def clear_tracking(self):
        self.follow.setChecked(False)

    def toggle_tracking(self,on):
        self.track=None
        self.picture.picking=on
        self.picture.drag=None
        if on:
            self.picture.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.picture.unsetCursor()
        self.position_crop()
        self.crop_changed()

    def pick_target(self,point):
        if self.full_frame!=self.preview_time() or not self.picture.pix:
            return
        from video_tracking import run_dialog
        self.track=run_dialog(self,point)
        if not self.track:
            self.clear_tracking()
            return
        self.picture.picking=False
        self.picture.unsetCursor()
        self.position_crop()
        self.crop_changed()

    def crop_changed(self):
        crop=self.picture.crop()
        hint=tx('Тяните за угол','Drag a corner')
        if self.track:
            hint=tx('Слежение включено','Tracking active')
        elif self.picture.picking:
            hint=tx('Нажмите на лицо в рамке','Click a face inside the crop')
        self.crop_info.setText(('%d × %d · '%crop[2:]+hint) if crop else '')
        self.request()

    def preview_time(self):
        return min(self.cursor.time().msecsSinceStartOfDay(),max(0,self.length-self.frame_ms))

    def request(self):
        self.generation+=1
        self.sample=None
        self.estimate()
        self.delay.start(150)

    def preview(self):
        if self.closing:
            return
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.delay.start(60)
            return
        self.ticket=self.generation
        ms=self.preview_time()
        self.request_ms=ms
        self.full=ms!=self.full_frame
        vf=('showinfo,'+scale_filter((960,720)) if self.full else
            crop_filter(self.picture.crop())+scale_filter(self.res.currentData()))
        self.process.start(self.ffmpeg,['-nostdin','-v','info' if self.full else 'error','-ss',str(ms/1000),
            '-i',self.path,'-an','-frames:v','1','-vf',vf,
            '-threads','1','-c:v','png','-compression_level','6','-pred','mixed','-f','image2pipe','pipe:1'])

    def frame_ready(self):
        data=bytes(self.process.readAllStandardOutput())
        if self.closing or self.ticket!=self.generation:
            return
        pix=QPixmap()
        if pix.loadFromData(data):
            if self.full:
                log=bytes(self.process.readAllStandardError())
                match=re.search(rb'Parsed_showinfo[^\n]*? s:(\d+)x(\d+)',log)
                if not match:
                    self.picture.error=tx('Размер кадра недоступен','Frame size unavailable')
                    self.picture.update()
                    self.estimate()
                    return
                self.picture.source=tuple(map(int,match.groups()))
                self.picture.pix=pix
                self.full_frame=self.request_ms
                self.picture.update()
                self.crop_changed()
                self.delay.start(1)
                return
            self.sample=(pix.width(),pix.height(),len(data))
        else:
            if self.full:
                self.picture.pix=None
                self.full_frame=None
                self.picture.error=tx('Кадр недоступен','Frame unavailable')
                self.picture.update()
        self.estimate()

    def options(self):
        a,b=[f.time().msecsSinceStartOfDay() for f in (self.start,self.end)]
        options=dict(start=a/1000,duration=(b-a)/1000,fps=float(self.fps.currentText()),box=self.res.currentData(),lossless=self.lossless.isChecked())

        if self.picture.crop():
            options['crop']=self.picture.crop()
            if self.track:
                options['track']=self.track
                options['crop']=(*self.track[0],*options['crop'][2:])
        return options

    def estimate(self):
        opt=self.options()
        duration=opt['duration']
        count=max(1,round(opt['fps']*duration))
        valid=.1<=duration<=10 and self.probe.state()==QProcess.ProcessState.NotRunning
        msg=tx('Выберите от 0,1 до 10 секунд','Select 0.1–10 seconds')
        if valid:
            msg=f'{duration:.3f} s · {count} '+tx('кадр.','frames')
            if self.sample:
                w,h,n=self.sample
                rgba=w*h*4*count
                valid=rgba<=E.VIDEO_MAX_RGBA_BYTES
                msg+=f' · {w} × {h} · {rgba/2**20:.1f} MiB RGBA'
                msg+=tx('\nPNG до оптимизации по текущему кадру','\nPNG before optimization, based on current frame')+f' ≈ {n*count/2**20:.1f} MiB'
                if not valid or n*count>E.VIDEO_MAX_PNG_BYTES:
                    msg+=tx(' · Снизьте FPS или размер',' · Lower FPS or resolution')
        self.summary.setText(msg)
        inside=self.start.time()<=self.cursor.time()<self.end.time()
        self.follow.setEnabled(self.follow.isChecked() or bool(inside and self.picture.pix and
            self.full_frame==self.preview_time() and opt.get('crop') and .1<=duration<=10))
        self.ok.setEnabled(valid and not self.picture.picking and (not self.picture.active or self.sample is not None))

    def done(self,result):
        self.closing=True
        self.delay.stop()
        for process in (self.probe,self.process):
            if process.state()!=QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(1000)
        super().done(result)
