"""Settings and compatibility summary for .tendies export."""
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QPlainTextEdit,
    QVBoxLayout,
)

import engine as E
import wake
import motion as M
from motion_ui import tx
import effects as F
import professional as P
import layer_groups as LG
from image_motion import spin_rpm
from export_options import frame_plan
from localization import tr


class ExportDialog(QDialog):
    def __init__(self, parent, project):
        super().__init__(parent)
        self.setWindowTitle(tr('Параметры экспорта .tendies'))
        self.resize(540, 420)
        self.project = project
        self.video_layers = [layer for layer in project['layers']
                             if layer.get('frames') and not layer.get('hidden')]
        self.particle_layers = [
            layer for layer in project['layers']
            if not layer.get('hidden') and F.particle_mode(layer) != 'static'
        ]
        self.source_costs = None

        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)

        self.mode = QComboBox()
        if M.active(project):
            self.mode.addItem('Motion · Lock ↔ Home','motion')
            self.mode.addItem(tx('Motion · Цикл','Motion · Loop'),'motion_loop')
        if self.video_layers:
            self.mode.addItem(tr('По состоянию iPhone (Lock ↔ Home)'), 'state')
            self.mode.addItem(tr('Зацикливание'), 'loop')
            self.mode.addItem(tr('Туда-обратно'), 'pingpong')
        elif self.particle_layers:
            self.mode.addItem(tr('Анимированные частицы'), 'particle')
        has_animation = self.video_layers or self.particle_layers
        self.mode.addItem(tr('Native iOS · первый кадр') if has_animation else 'Native iOS', 'native')
        self.mode.addItem(tr('Advanced CAML · первый кадр') if has_animation else 'Advanced CAML', 'advanced')
        custom_sleep=project.get('manual_ios_states') and any(
            l['poses']['Sleep']!=l['poses']['Lock'] for l in project['layers'])
        if wake.active(project) and self.video_layers and not M.active(project):
            self.mode.setCurrentIndex(self.mode.findData('loop'))
        elif wake.active(project) or (custom_sleep and not has_animation and not M.active(project)):
            self.mode.setCurrentIndex(self.mode.findData('advanced'))
        form.addRow(tr('Режим'), self.mode)

        self.fps = QComboBox()
        self.fps.addItem(tr('Как в источнике'), 0)
        for fps in (60, 30, 24, 15, 12, 8):
            self.fps.addItem(str(fps), fps)
        form.addRow(tr('Максимальный FPS'), self.fps)

        self.scale = QComboBox()
        for scale in (100, 75, 50, 25):
            self.scale.addItem(f'{scale}%', scale / 100)
        form.addRow(tr('Размер видеотекстур'), self.scale)

        if M.active(project):
            self.fps.setCurrentText('12')
            self.scale.setCurrentIndex(2)
        self.compact = QCheckBox(tx('Сократить текстуры без потери качества','Trim textures losslessly'))
        self.compact.setChecked(True)
        self.compact.toggled.connect(self.update_summary)
        form.addRow(self.compact)
        self.nested_rotation=QCheckBox(tx('Плавный поворот при свайпе · iOS','Smooth swipe rotation · iOS'))
        self.nested_rotation.setChecked(True)
        self.nested_rotation.toggled.connect(self.update_summary)
        form.addRow(self.nested_rotation)
        self.estimate = QLabel()
        self.estimate.setWordWrap(True)
        layout.addWidget(self.estimate)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName(tr('Совместимость'))
        self.details.setMinimumHeight(96)
        layout.addWidget(self.details, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        self.export_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.export_button.setText(tr('Экспорт…'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.mode.currentIndexChanged.connect(self.update_summary)
        self.fps.currentIndexChanged.connect(self.update_summary)
        self.scale.currentIndexChanged.connect(self.update_summary)
        self.update_summary()

    def options(self):
        return self.mode.currentData(), self.fps.currentData(), self.scale.currentData()

    def update_summary(self):
        mode, fps, scale = self.options()
        motion = mode in ('motion','motion_loop')
        animated = motion or mode in ('state', 'loop', 'pingpong', 'particle')
        self.fps.setEnabled(animated)
        self.scale.setEnabled(animated)
        self.export_button.setEnabled(True)
        self.estimate.setVisible(animated)
        self.compact.setVisible(motion)
        supports_rotation=not motion and E.has_swipe_rotation(
            LG.bake(self.project,endpoints_only=True) if self.project.get('layer_folders') else self.project)
        self.nested_rotation.setText(tx('Вложенные слои для поворота','Nested layers for rotation') if mode=='advanced'
                                     else tx('Плавный поворот при свайпе · iOS','Smooth swipe rotation · iOS'))
        self.nested_rotation.setVisible(supports_rotation)

        if motion:
            size,groups,count,cost,valid = M.plan(self.project,fps,scale)
            prefix = tx('До оптимизации · ','Before optimization · ') if self.compact.isChecked() else ''
            self.estimate.setText(prefix+f'{size[0]} × {size[1]} · {count} × {len(groups)} · {cost/2**20:.1f} MiB RGBA')
            self.export_button.setEnabled(valid)
            notes = [tx('Слои сведены по планам глубины. Переход Lock → Home, все эффекты Motion. Проверка на iPhone необходима.',
                        'Renders Lock → Home with Motion effects by depth plane. Test on iPhone.')]
            if self.compact.isChecked():
                notes.append(tx('Неизменные области и пустые поля исключаются из анимации. Для обработки используется временное место на диске. Отключите для полноэкранных кадров RC1.',
                                'Trims constant and transparent areas using temporary disk space. Disable for full-frame RC1 tracks.'))
            if not valid or cost>256*2**20:
                notes.append(tx('Уменьшите FPS или размер текстур.','Lower FPS or texture size.'))
        elif animated:
            try:
                notes = self.video_summary(mode, fps, scale)
            except (ValueError, OSError) as exc:
                self.estimate.setText(tr('Не удалось оценить видеотекстуры.'))
                notes = [str(exc)]
                self.export_button.setEnabled(False)
        else:
            notes = P.compatibility(self.project)
            if mode == 'advanced':
                notes.append(tr('Advanced CAML: возможны мерцание и сбросы анимации. Режим экспериментальный.'))
            else:
                notes.append(tr('Native iOS (Test D): Locked/Sleep = Lock; Unlock = Home. Тайминг управляется iOS.'))
                if self.project.get('manual_ios_states'):
                    notes.append(tr('Ручные состояния игнорируются в Native iOS.'))
                if any(layer.get('keys') or layer.get('curves') or layer.get('ease') == 'bezier'
                       for layer in self.project['layers']) or any(
                           folder.get('keys') for folder in self.project.get('layer_folders',{}).values()):
                    notes.append(tr('Промежуточные ключи и собственные кривые не экспортируются в Native iOS. Для них явно включите Advanced CAML.'))
                if any(E.dynamic_rotation(layer) for layer in self.project['layers']):
                    notes.append(tr('Конечные углы экспортируются; вращение и полные обороты на iPhone не проверены.'))
        if any(not layer.get('hidden') and spin_rpm(layer) for layer in self.project['layers']):
            notes.append(tr('Непрерывное вращение изображений использует анимацию CAML. Проверьте воспроизведение на iPhone.'))
        if M.active(self.project) and not motion:
            notes.insert(0,tx('Этот режим не включает Motion. Выберите Motion выше.',
                              'Motion effects omitted. Choose Motion above to include them.'))
        if wake.active(self.project):
            notes.insert(0,tx('Wake · Sleep → Lock включён. Проверьте пробуждение на iPhone.',
                              'Wake · Sleep → Lock included. Test on iPhone.') if mode in ('advanced','loop','pingpong','particle') or (supports_rotation and self.nested_rotation.isChecked()) else
                         tx('Wake отключён. Выберите зацикливание для видео или Advanced CAML для первого кадра.',
                            'Wake disabled. Use video loop or Advanced CAML for the first frame.'))
        if supports_rotation and self.nested_rotation.isChecked() and mode=='advanced':
            notes.insert(0,tx('Вложенные слои сохраняют ключи Advanced CAML. Для системного поворота выберите Native iOS.',
                              'Nested layers retain Advanced CAML keys. Choose Native iOS for system rotation.'))
        elif supports_rotation and self.nested_rotation.isChecked():
            notes.insert(0,tx('Поворотом и переходами управляет iOS. Поза Sleep сохраняется. Задержка, длительность и траектория Wake не применяются.',
                              'iOS controls rotation and timing. The Sleep pose is preserved. Custom Wake delay, duration and path are omitted.'))
        elif mode in ('loop','pingpong','particle') and any(E.dynamic_rotation(l) for l in self.project['layers']):
            notes.append(tx('Поворот Lock ↔ Home записывается ключами CAML. Проверьте свайп на iPhone.',
                            'Lock ↔ Home rotation uses CAML keyframes. Test the swipe on iPhone.'))
        self.details.setPlainText('\n\n'.join(notes))

    def video_summary(self, mode, fps, scale):
        if self.source_costs is None:
            self.source_costs = [
                [E.texture_cost(frame) for frame in layer['frames']] for layer in self.video_layers
            ]
        plans = [frame_plan(costs, layer.get('video_fps', 12), fps)[0]
                 for layer, costs in zip(self.video_layers, self.source_costs)]
        particle_counts = [len(frame_plan(F.particle_frames(layer), F.PARTICLE_FPS, fps)[0])
                           for layer in self.particle_layers]
        count = sum(map(len, plans)) + sum(particle_counts)
        encoded = sum(png for plan in plans for png, _ in plan)
        width, height = F.PARTICLE_SIZE
        particle_rgba = sum(particle_counts) * width * height * 4
        rgba = (particle_rgba + sum(size for plan in plans for _, size in plan)) * scale ** 2
        mib = 1024 ** 2
        self.estimate.setText(tr('{count} текстур · ≈ {rgba:.0f} МиБ RGBA').format(
            count=count, rgba=rgba / mib))
        notes = []
        if self.video_layers:
            notes.append(tr('Разблокировка запускает видео вперёд, блокировка — назад.') if mode == 'state'
                         else tr('Видео воспроизводится независимо от блокировки.'))
        if self.particle_layers:
            notes.append(tr('Каждый слой частиц сохраняет свой режим: цикл или Lock ↔ Home.'))
        notes.append(tr('Без звука. Размер текстур указан до обработки эффектов и поворота.'))
        if scale == 1 and not self.particle_layers:
            notes.append(tr('PNG выбранных исходных кадров: ≈ {size:.0f} МиБ.').format(size=encoded / mib))
        else:
            notes.append(tr('Размер PNG станет известен после перекодирования.'))
        if count > 240 or rgba > 256 * mib or (scale == 1 and encoded > 64 * mib):
            notes.append(tr('На iPhone возможны рывки. Снизьте FPS или размер видеотекстур.'))
        if (count > E.VIDEO_MAX_TOTAL_FRAMES or
                any(len(plan) > E.VIDEO_MAX_LAYER_FRAMES for plan in plans) or
                (scale == 1 and (encoded > E.VIDEO_MAX_PNG_BYTES or rgba > E.VIDEO_MAX_RGBA_BYTES))):
            self.export_button.setEnabled(False)
            notes.append(tr('Превышен лимит видеотекстур. Снизьте FPS или размер перед экспортом.'))
        if any(layer.get('keys') or layer.get('curves') or layer.get('effect_keys') or layer.get('particles')
               for layer in self.project['layers']):
            notes.append(tr('При видеоэкспорте используются конечные позы и статические эффекты.'))
        if any(LG.authored(folder) for folder in self.project.get('layer_folders',{}).values()):
            notes.append(tr('В видеоэкспорте сохраняются конечные положения группы.'))
        if P.camera_active(self.project):
            notes.append(tx('Для камеры выберите Motion.','Choose Motion for camera effects.'))
        return notes
