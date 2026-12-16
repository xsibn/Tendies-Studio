from localization import tr
from PyQt6.QtWidgets import *
from PyQt6.QtGui import QAction,QPixmap,QIcon,QKeySequence
from PyQt6.QtCore import Qt
import copy,json,base64,sys
from pathlib import Path
import professional as P
import engine as E
from graph_ui import GraphDialog

def tools(w):
    from motion_ui import tx
    project=w.menuBar().addMenu(tr('Проект'))
    project.addAction(tr('Ресурсы'),lambda:w.asset_dock.show())
    project.addAction(tr('История'),lambda:history(w))
    project.addAction(tr('Режим состояний iOS'),lambda:state_mode(w))
    project.addSeparator()
    project.addAction(tr('Горячие клавиши'),lambda:shortcuts(w))
    project.addAction(tr('Об обновлениях'),lambda:QMessageBox.information(w,tr('Обновления'),
        tx('Автоматическое обновление пока недоступно.','Automatic updates are currently unavailable.')))
    animation=w.menuBar().addMenu(tx('Анимация','Animation'))
    import motion_ui
    animation.addAction(w.wake_action)
    animation.addAction('Motion Studio…',lambda:motion_ui.edit(w))
    animation.addAction(tr('Графики отдельных свойств'),lambda:curves(w))
    animation.addAction(tr('Ключ эффекта'),lambda:effect(w))
    animation.addAction(tx('Удалить ключ эффекта…','Delete effect key…'),lambda:delete_effect_key(w))
    animation.addAction(tr('Камера / глубина'),lambda:camera(w))
    animation.addAction(tr('Пресеты'),lambda:presets(w))
    media=w.menuBar().addMenu(tx('Слой','Layer'))
    media.addAction(tr('AI: удалить фон'),lambda:ai(w))
    media.addAction(tr('Эффекты'),lambda:w.edit_effects() if w.layer() else None)
    media.addAction(tr('Дублировать'),lambda:w.duplicate() if w.layer() else None)
    media.addAction(tr('Сгруппировать'),w.group_layers)
    w.edit_controls.extend([media,animation])
    export=w.menuBar().addMenu(tr('Экспорт'))
    export.addAction(tr('Экспорт .tendies'),w.export)
    export.addAction(tr('Экспорт композиции MP4'),lambda:mp4(w))
    export.addAction(tr('Проверка совместимости'),lambda:QMessageBox.information(
        w,tr('Совместимость'),'\n'.join(P.compatibility(w.p)) or tr('Нет известных ограничений. Проверка на iPhone необходима.')))
    export.addSeparator()
    export.addAction(tr('Эксп. покадровый .tendies'),lambda:sequence(w))

def state_mode(w):
    if w.view_only or w.busy:return
    choices=[tr('Lock → Home: синхронизировать состояния (рекомендуется)'),tr('Независимые пять состояний (экспертный режим)')]
    choice,ok=QInputDialog.getItem(w,tr('Режим состояний iOS'),tr('При редактировании и экспорте:'),choices,int(w.p.get('manual_ios_states',False)),False)
    if ok:
        if w.p.get('manual_ios_states') and choice==choices[0] and QMessageBox.question(w,tr('Синхронизация'),tr('Независимые дополнительные состояния будут заменены на Lock/Home. Продолжить?'))!=QMessageBox.StandardButton.Yes:return
        w.checkpoint();w.p['manual_ios_states']=choice==choices[1];w.reset_transition();w.refresh()

def savepath(w,ext):
    return QFileDialog.getSaveFileName(w,tr('Экспорт'),w.p['name']+ext,tr('Файл (*')+ext+')')[0]
def mp4(w):
    if w.busy:return
    ff=w.ffmpeg_path()
    if not ff:return w.error(tr('FFmpeg не найден'))
    d=QDialog(w);d.setWindowTitle(tr('Экспорт композиции'));f=QFormLayout(d);fps=QSpinBox();fps.setRange(12,60);fps.setValue(30);half=QCheckBox(tr('Половина разрешения'));gpu=QCheckBox(tr('NVIDIA NVENC (с резервом CPU)'));gpu.setChecked(True);blur=QSpinBox();blur.setRange(1,8);blur.setValue(1);f.addRow('FPS',fps);f.addRow(half);f.addRow(gpu);f.addRow(tr('Motion blur: число сэмплов'),blur);buttons(d,f)
    if not d.exec():return
    path=savepath(w,'.mp4')
    if path:
        p=w.export_project();a,b=w.a.currentText(),w.b.currentText();opts=(fps.value(),half.isChecked(),blur.value(),gpu.isChecked())
        def work(control):
            return control.export(path, lambda target: P.export_mp4(p,target,ff,a,b,*opts,checkpoint=control.check))
        w.job('clip',work)
def buttons(d,f):
    b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);b.accepted.connect(d.accept);b.rejected.connect(d.reject);f.addRow(b)
def sequence(w):
    if w.busy:return
    if QMessageBox.question(w,tr('Эксперимент'),tr('До 48 кадров, сведённая композиция, без глубины. Совместимость с iPhone не подтверждена. Продолжить?'))!=QMessageBox.StandardButton.Yes:return
    path=savepath(w,'.tendies')
    if path:
        p=w.export_project();a,b=w.a.currentText(),w.b.currentText()

        def work(control):
            q = P.frame_project(p,a,b,checkpoint=control.check)
            q['manual_ios_states'] = (a,b) != ('Lock','Home') or p.get('manual_ios_states',False)
            return control.export(path, lambda target: E.export_v2(q,target,True,checkpoint=control.check))
        w.job('export',work)
def curves(w):
    l=w.layer()
    if not l or w.view_only:return
    k,ok=QInputDialog.getItem(w,tr('График'),tr('Свойство'),P.PROPS,0,False)
    if not ok:return
    d=GraphDialog(w,dict(l,bezier=l.get('curves',{}).get(k,l.get('bezier',[.42,0,.58,1]))))
    if d.exec():w.checkpoint();l.setdefault('curves',{})[k]=list(d.curve.points);w.refresh()
def effect(w):
    l=w.layer()
    if not l or w.view_only:return
    k,ok=QInputDialog.getItem(w,tr('Ключ эффекта'),tr('Эффект'),list(P.DEFAULTS),0,False)
    if not ok:return
    v,ok=QInputDialog.getDouble(w,tr('Ключ эффекта'),f'{k} @ {w.t*w.p["duration"]:.2f}s',P.effects_at(l,w.t).get(k,P.DEFAULTS[k]),0,3 if k in ('brightness','contrast','saturation') else 80,2)
    if ok:w.checkpoint();l.setdefault('effect_keys',{}).setdefault(k,{})[str(w.t)]=v;w.refresh()
def delete_effect_key(w):
    from motion_ui import tx
    layer=w.layer()
    if not layer or w.view_only or w.busy:return
    keys=layer.get('effect_keys',{})
    choices=[(name,t) for name,track in keys.items() for t in sorted(track,key=float)]
    title=tx('Удалить ключ эффекта','Delete effect key')
    if not choices:
        QMessageBox.information(w,title,tx('У слоя нет ключей эффектов.','No effect keys on this layer.'))
        return
    labels=[f"{i+1}. {name}  ·  {float(t)*w.p['duration']:.3f} s  ·  {keys[name][t]}"
            for i,(name,t) in enumerate(choices)]
    nearest=min(range(len(choices)),key=lambda i:abs(float(choices[i][1])-w.t))
    label,ok=QInputDialog.getItem(w,title,layer['name'],labels,nearest,False)
    if not ok:return
    name,t=choices[labels.index(label)]
    w.checkpoint()
    del keys[name][t]
    if not keys[name]:del keys[name]
    if not keys:layer.pop('effect_keys')
    w.canvas.cache.clear()
    w.refresh()


def camera(w):
    from camera_ui import CameraDialog
    if w.view_only or w.busy:return
    w.timer.stop()
    dialog=CameraDialog(w)
    if dialog.exec():
        dialog.commit()
    dialog.deleteLater()

def resources(w):
    d=QDialog(w);d.setWindowTitle(tr('Ресурсы проекта'));d.resize(520,440);f=QVBoxLayout(d);lst=QListWidget();f.addWidget(lst)
    for l in w.p['layers']:
        pix=QPixmap();pix.loadFromData(base64.b64decode(l['image']));item=QListWidgetItem(QIcon(pix),f'{l["name"]} · {len(l.get("frames",[]))} frames · {pix.width()} × {pix.height()}');lst.addItem(item)
    b=QPushButton(tr('Выбрать слой'));f.addWidget(b);b.clicked.connect(lambda:(w.layers.set_layer(lst.currentRow()),d.accept()) if lst.currentRow()>=0 else None);d.exec()
def history(w):
    if w.view_only:return
    d=QDialog(w);d.setWindowTitle(tr('История проекта'));f=QVBoxLayout(d);lst=QListWidget();f.addWidget(lst)
    for i,p in enumerate(w.history):
        pix=QPixmap();pix.loadFromData(base64.b64decode(p['layers'][-1]['image'])) if p['layers'] else None;lst.addItem(QListWidgetItem(QIcon(pix),f'{i+1}: {p["name"]} · {len(p["layers"])}'+tr(' слоёв')))
    b=QPushButton(tr('Восстановить выбранное'));f.addWidget(b);b.clicked.connect(d.accept)
    if d.exec() and lst.currentRow()>=0:p=copy.deepcopy(w.history[lst.currentRow()]);w.checkpoint();w.restore(p)
def presets(w):
    l=w.layer()
    if not l or w.view_only:return
    path=Path.home()/'.xsibn-presets.json'
    try:db=json.loads(path.read_text())
    except (OSError,ValueError):db={}
    k,ok=QInputDialog.getItem(w,tr('Пресеты'),tr('Действие'),[tr('Сохранить текущий')]+list(db),0,False)
    if not ok:return
    if k==tr('Сохранить текущий'):
        name,ok=QInputDialog.getText(w,tr('Пресет'),tr('Имя'))
        if ok and name:db[name]={k:copy.deepcopy(l[k]) for k in ('poses','keys','ease','curves','bezier','effects','effect_keys') if k in l};path.write_text(json.dumps(db,ensure_ascii=False))
    else:
        w.checkpoint();l.update(copy.deepcopy(db[k]));w.refresh()
def ai(w):
    l=w.layer()
    if l and l.get('is_null'):return
    if not l or w.busy or w.view_only or l.get('particles'):return
    if l.get('frames'):
        project, ident, current = w.p, l['id'], l['frames']
        source = l.get('original_frames', current)

        from video_mask_ui import VideoMaskDialog
        dialog = VideoMaskDialog(w, source, l.get('video_mask_settings', {}))
        if not dialog.exec():
            return
        settings = dialog.settings()

        def work(control):
            from automask import remove_video_background

            def progress(done, total):
                w.report_progress('Автомаска видео', done, total)

            frames = remove_video_background(source, progress, checkpoint=control.check, **settings)
            return project, ident, current, source, frames, settings

        w.job('ai_video', work)
        return
    data=l['image'];ident=l['id'];project=w.p
    from video_mask_ui import VideoMaskDialog
    from photo_edit import digest
    from automask import mask_photo_frame, encode_frame
    source=l['original_image'] if 'original_image' in l and l.get('photo_mask_result')==digest(data) else data
    dialog=VideoMaskDialog(w,[source],l.get('photo_mask_settings',{}),photo=True)
    if not dialog.exec():
        return
    settings=dialog.settings()
    def apply_photo(control):
        control.check()
        result=encode_frame(mask_photo_frame(source,**settings)[1]) if settings['strength'] else source
        control.check()
        return project,ident,data,source,result,settings
    w.job('ai',apply_photo)

def shortcuts(w):
    actions=[a for a in w.actions() if a.property("shortcut_name")];d=QDialog(w);d.setWindowTitle(tr('Горячие клавиши'))
    d.resize(475,500)
    outer=QVBoxLayout(d)
    scroll=QScrollArea()
    scroll.setWidgetResizable(True)
    body=QWidget()
    scroll.setWidget(body)
    outer.addWidget(scroll)
    f=QFormLayout(body)
    ed=[]
    for a in actions:
        v=QKeySequenceEdit(a.shortcut());f.addRow(a.property('shortcut_name') or a.shortcut().toString(),v);ed.append(v)
    bottom=QFormLayout();outer.addLayout(bottom);buttons(d,bottom)
    if d.exec():
        vals=[v.keySequence().toString() for v in ed]
        if set(vals).intersection({'Y','Ctrl+G','F6'}) or len(set(x for x in vals if x))!=len([x for x in vals if x]):return w.error(tr('Повторяющиеся клавиши'))
        for a,v in zip(actions,ed):a.setShortcut(v.keySequence())
        (Path.home()/'.xsibn-shortcuts.json').write_text(json.dumps(vals))
