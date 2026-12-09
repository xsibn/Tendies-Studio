"""Settings and compatibility summary for .tendies export."""
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QPlainTextEdit,
    QVBoxLayout,
)

import engine as E
import professional as P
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
        self.source_costs = None

        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)

        self.mode = QComboBox()
        if self.video_layers:
            self.mode.addItem(tr('По состоянию iPhone (Lock ↔ Home)'), 'state')
            self.mode.addItem(tr('Зацикливание'), 'loop')
            self.mode.addItem(tr('Туда-обратно'), 'pingpong')
        self.mode.addItem(tr('Native iOS · первый кадр') if self.video_layers else 'Native iOS', 'native')
        self.mode.addItem(tr('Advanced CAML · первый кадр') if self.video_layers else 'Advanced CAML', 'advanced')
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
        animated = mode in ('state', 'loop', 'pingpong')
        self.fps.setEnabled(animated)
        self.scale.setEnabled(animated)
        self.export_button.setEnabled(True)
        self.estimate.setVisible(animated)

        if animated:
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
                       for layer in self.project['layers']):
                    notes.append(tr('Промежуточные ключи и собственные кривые не экспортируются в Native iOS. Для них явно включите Advanced CAML.'))
                if any(E.dynamic_rotation(layer) for layer in self.project['layers']):
                    notes.append(tr('Конечные углы экспортируются; вращение и полные обороты на iPhone не проверены.'))
        self.details.setPlainText('\n\n'.join(notes))

    def video_summary(self, mode, fps, scale):
        if self.source_costs is None:
            self.source_costs = [
                [E.texture_cost(frame) for frame in layer['frames']] for layer in self.video_layers
            ]
        plans = [frame_plan(costs, layer.get('video_fps', 12), fps)[0]
                 for layer, costs in zip(self.video_layers, self.source_costs)]
        count = sum(map(len, plans))
        encoded = sum(png for plan in plans for png, _ in plan)
        rgba = sum(size for plan in plans for _, size in plan) * scale ** 2
        mib = 1024 ** 2
        self.estimate.setText(tr('{count} текстур · ≈ {rgba:.0f} МиБ RGBA').format(
            count=count, rgba=rgba / mib))
        notes = [tr('Разблокировка запускает видео вперёд, блокировка — назад.') if mode == 'state'
                 else tr('Видео воспроизводится независимо от блокировки.')]
        notes.append(tr('Без звука. Размер текстур указан до обработки эффектов и поворота.'))
        if scale == 1:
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
        if self.project.get('camera'):
            notes.append(tr('Камера не входит в видеоэкспорт.'))
        return notes
