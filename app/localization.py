"""UI strings, independent of stored project state names."""
import os
from pathlib import Path
SETTINGS = Path(os.environ.get("LOCALAPPDATA") or Path.home()/".config") / "XSIBN" / "language.txt"
try: LANGUAGE = SETTINGS.read_text(encoding="utf-8").strip()
except OSError: LANGUAGE = "en"
if LANGUAGE not in ("en", "ru"): LANGUAGE = "en"
def set_language(value):
    if value not in ("en", "ru"): raise ValueError(value)
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(value, encoding="utf-8")
def tr(text):
    return TRANSLATIONS.get(text, text) if LANGUAGE == "en" else text
TRANSLATIONS = {'Advanced CAML (эксп.)': 'Advanced CAML (experimental)', 'Advanced CAML: возможны мерцание и сбросы анимации. Режим экспериментальный.': 'Advanced CAML: flicker and animation resets are possible. Experimental mode.', 'Ctrl+Wheel: zoom · Alt+Drag: pan · круглая ручка: поворот · Shift: шаг 15°': 'Ctrl+Wheel: zoom · Alt+Drag: pan · round handle: rotate · Shift: 15° snap', 'FFmpeg не найден': 'FFmpeg not found', 'FFmpeg не найден. Установите FFmpeg или положите ffmpeg.exe рядом с программой.': 'FFmpeg not found. Install FFmpeg or place ffmpeg.exe next to the app.', 'MP4 сохранён: ': 'MP4 saved: ', 'Native iOS (Test D): Locked/Sleep = Lock; Unlock = Home. Тайминг управляется iOS.': 'Native iOS (Test D): Locked/Sleep = Lock; Unlock = Home. Timing is controlled by iOS.', 'Видео': 'Video', 'Видео → длительность': 'Video → duration', 'Видео: длительность сцены синхронизирована; экспорт .tendies — первый кадр': 'Video: scene duration synchronized; .tendies exports the first frame', 'Вписать слой': 'Fit layer', 'Все файлы (*)': 'All files (*)', 'Выбери два разных состояния': 'Select two different states', 'Выбери слой': 'Select a layer', 'Выбери слой видео / GIF': 'Select a video / GIF layer', 'Выбери слой, поставь точки контура на холсте, затем Замкнуть': 'Select a layer, place outline points on the canvas, then Close path', 'Выбран другой слой': 'A different layer is selected', 'Выбрать файл': 'Select file', 'Готово  •  Перетащи изображение на холст  •  Ctrl+Wheel = zoom, Alt+Drag = pan': 'Ready  •  Drop images onto canvas  •  Ctrl+Wheel = zoom, Alt+Drag = pan', 'Группа': 'Group', 'Два экрана': 'Dual preview', 'Длительность предпросмотра, сек': 'Preview duration, sec', 'Добавить выбранные в сцену': 'Add selected to scene', 'Добавить файлы в сцену': 'Add files to scene', 'Добавлено слоёв: ': 'Layers added: ', 'Другой переход': 'Transition', 'Дублировать': 'Duplicate', 'Замена': 'Replace', 'Замкнуть': 'Close path', 'Заполнить экран': 'Fill screen', 'ИНСПЕКТОР  /  PROPERTIES': 'PROPERTIES', 'Импорт .tendies': 'Import .tendies', 'Импорт PNG-слоёв; неизвестные эффекты не перенесены': 'PNG layers imported; unsupported effects omitted', 'Импорт ресурсов': 'Import assets', 'Импортировано ресурсов: ': 'Assets imported: ', 'Имя устройства Puffdrop': 'Puffdrop device name', 'КОМПОЗИЦИЯ   /   УСТРОЙСТВО': 'COMPOSITION / DEVICE', 'Конец': 'End', 'Конец ': ' →|End | →', 'Конечные углы экспортируются; вращение и полные обороты на iPhone не проверены.': 'Endpoint angles are exported; rotation and full turns on iPhone are unverified.', 'Копировать позу': 'Copy pose', 'Масштаб': 'Scale', 'Медиа (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.mp4 *.mov *.mkv *.webm *.gif *.avi *.m4v);;Все файлы (*)': 'Media (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.mp4 *.mov *.mkv *.webm *.gif *.avi *.m4v);;All files (*)', 'Мини-карта': 'Minimap', 'Монтаж видео': 'Edit clip', 'Надпись': 'Caption', 'Название': 'Name', 'Начало': 'Start', 'Начало ': ' 0|Start | 0', 'Не удалось открыть папку': 'Could not open folder', 'Неразрушающие эффекты выбранного слоя': 'Non-destructive effects for selected layer', 'Нет кадров': 'No frames', 'Нет поддерживаемых файлов': 'No supported files', 'Новый': 'New', 'Новый проект': 'New project', 'Нужно минимум три точки': 'At least three points required', 'Обработка…': 'Processing…', 'Ограничения': 'Limitations', 'Окна': 'Windows', 'Открыть': 'Open', 'Отправка запущена': 'Transfer started', 'Очистить текущий проект?': 'Clear current project?', 'Ошибка': 'Error', 'ПРЕДПРОСМОТР · без редактирования': 'PREVIEW · read only', 'ПРОЕКТ / SPRING': 'PROJECT / SPRING', 'Перезаписать ': 'Overwrite ', 'Перетащи сюда файлы или папки': 'Drop files or folders here', 'Перо: кликай по контуру слоя, затем нажми Замкнуть': 'Pen: click the layer outline, then Close path', 'Перо: начать': 'Pen: start', 'Поворот °': 'Rotation °', 'Показать файл': 'Show file', 'Предпросмотр: монтаж заблокирован': 'Preview: editing disabled', 'Применить / Key': 'Apply / Key', 'Промежуточные ключи и собственные кривые не экспортируются в Native iOS. Для них явно включите Advanced CAML.': 'Intermediate keys and custom curves are not exported in Native iOS. Enable Advanced CAML to experiment with them.', 'Редактирование: состояния и ключевые кадры': 'Edit: states and keyframes', 'Ресурсы • перетащи файлы сюда': 'Assets • drop files here', 'Ручные состояния игнорируются в Native iOS.': 'Manual states are ignored in Native iOS.', 'СЛОИ  /  LAYERS': 'LAYERS', 'Секунды': 'Seconds', 'Скрыть / показать': 'Hide / show', 'Слой': 'Layer', 'Состояния перехода': 'Transition states', 'Сохранено: ': 'Saved: ', 'Сохранить': 'Save', 'Сохранить смонтированный клип отдельно в MP4?': 'Save edited clip as a separate MP4?', 'Сохранить файл': 'Save file', 'ТАЙМЛАЙН  /  MOTION': 'TIMELINE / MOTION', 'Текст': 'Text', 'Тип': 'Type', 'Убрать маску': 'Clear mask', 'Удалить': 'Delete', 'Удалить из ресурсов': 'Remove from assets', 'Фигура': 'Shape', 'Цвет фона': 'Background color', 'Центр слоя': 'Center layer', 'Частицы': 'Particles', 'Часы / Depth': 'Clock / Depth', 'Экспорт .tendies': 'Export .tendies', 'Экспорт видео': 'Export video', 'Экспорт: ': 'Export: ', 'Эффекты': 'Effects', '▶ Предпросмотр': '▶ Preview', '✎ Редактирование': '✎ Edit', '＋ Видео / GIF': '＋ Video / GIF', '＋ Изображение': '＋ Image', '＋ Импорт нескольких файлов': '＋ Import files', '＋ Импорт файлов': '＋ Import files', '＋ Текст': '＋ Text', '＋ Фигура / градиент': '＋ Shape / gradient', ' слоёв': ' layers', '6.5 Native iOS. Автоматический сервер обновлений пока не настроен.': '6.6 Community Edition. Automatic updates are not available.', 'AI пока поддерживает только изображения': 'AI currently supports images only', 'AI: удалить фон': 'AI: remove background', 'Lock → Home: синхронизировать состояния (рекомендуется)': 'Lock → Home: synchronize states (recommended)', 'Motion blur: число сэмплов': 'Motion blur: samples', 'NVIDIA NVENC (с резервом CPU)': 'NVIDIA NVENC (CPU fallback)', 'Восстановить выбранное': 'Restore selected', 'Выбрать слой': 'Select layer', 'Глубина выбранного слоя': 'Selected layer depth', 'Горячие клавиши': 'Shortcuts', 'График': 'Graph', 'Графики отдельных свойств': 'Per-property curves', 'Действие': 'Action', 'До 48 кадров, сведённая композиция, без глубины. Совместимость с iPhone не подтверждена. Продолжить?': 'Up to 48 flattened frames, no depth. iPhone compatibility is unverified. Continue?', 'Имя': 'Name', 'История': 'History', 'История проекта': 'Project history', 'Камера / глубина': 'Camera / depth', 'Камера / псевдо-3D': 'Camera / pseudo-3D', 'Ключ эффекта': 'Effect key', 'Независимые дополнительные состояния будут заменены на Lock/Home. Продолжить?': 'Independent extra states will be replaced by Lock/Home. Continue?', 'Независимые пять состояний (экспертный режим)': 'Five independent states (expert mode)', 'Нет известных ограничений. Проверка на iPhone необходима.': 'No known limitations. Test on iPhone.', 'Об обновлениях': 'Updates', 'Обновления': 'Updates', 'Повторяющиеся клавиши': 'Duplicate shortcuts', 'Половина разрешения': 'Half resolution', 'Пресет': 'Preset', 'Пресеты': 'Presets', 'При редактировании и экспорте:': 'Editing and export:', 'Приближение (дельта)': 'Zoom (delta)', 'Проверка совместимости': 'Compatibility check', 'Режим состояний iOS': 'iOS state mode', 'Ресурсы': 'Assets', 'Ресурсы проекта': 'Project assets', 'Свойство': 'Property', 'Сдвиг X': 'Offset X', 'Сдвиг Y': 'Offset Y', 'Синхронизация': 'Synchronization', 'Совместимость': 'Compatibility', 'Сохранить текущий': 'Save current', 'Установи в окружение студии rembg[cpu] (или rembg[gpu] при совместимом CUDA). Модель скачивается при первом запуске.': 'Install rembg[cpu] in the studio environment (or rembg[gpu] with compatible CUDA). The model downloads on first use.', 'Файл (*': 'File (*', 'Эксп. покадровый .tendies': 'Experimental frame-sequence .tendies', 'Эксперимент': 'Experiment', 'Экспорт': 'Export', 'Экспорт композиции': 'Export composition', 'Экспорт композиции MP4': 'Export composition MP4', 'Эффект': 'Effect', 'Генератор частиц': 'Particle generator', 'Движение — предпросмотр; экспорт — статичный слой.': 'Motion in preview; export is a static layer.', 'Инвертировать маску': 'Invert mask', 'Количество': 'Count', 'Контраст': 'Contrast', 'Насыщенность': 'Saturation', 'Размер': 'Size', 'Размытие': 'Blur', 'Растушёвка маски': 'Mask feather', 'Свечение': 'Glow', 'Скорость': 'Speed', 'Эффекты слоя': 'Layer effects', 'Яркость': 'Brightness', 'Время →': 'Time →', 'Кривая прогресса между ключами • перетаскивай две ручки': 'Progress curve between keys • drag both handles', 'Прогресс': 'Progress', ' с': ' s', 'Видеомонтаж / Clip editor': 'Clip editor', 'Кадр ': 'Frame ', 'Конец (не включительно)': 'End (exclusive)', 'Конец здесь': 'Set end here', 'Начало здесь': 'Set start here', 'Обратное воспроизведение': 'Reverse playback', 'Обрезка клипа • скорость • обратное воспроизведение • стоп-кадр': 'Trim • speed • reverse • freeze frame', 'Первый кадр (с 0)': 'First frame (from 0)', 'Скорость ×': 'Speed ×', 'Стоп-кадр': 'Freeze frame', '  • Видео': '  • Video', 'Конец | →': 'End | →', 'Начало | 0': 'Start | 0'}

TRANSLATIONS.update({'Видео: стабильный .tendies содержит первый кадр; покадровый экспорт экспериментальный.': 'Video: stable .tendies contains the first frame; frame-sequence export is experimental.', 'Частицы и анимированные эффекты: динамика доступна в MP4; .tendies — статический слой.': 'Particles and animated effects: motion is available in MP4; .tendies uses a static layer.', 'Камера: MP4 и экспериментальный покадровый .tendies; обычный экспорт не включает её.': 'Camera: available in MP4 and experimental frame-sequence .tendies, not standard export.', 'Кривые и ключи CAML требуют проверки на iPhone.': 'CAML curves and keys require iPhone testing.', 'Выбранная модель iPhone требует проверки на устройстве.': 'Selected iPhone model requires device testing.'})

TRANSLATIONS.update({'Вырез':'Cutout','▶ iPhone Preview':'▶ iPhone Preview','Интерактивный предпросмотр iPhone (F6)':'Interactive iPhone preview (F6)','Точная модель iPhone':'Exact iPhone model'})

TRANSLATIONS.update({'Автомаска':'Auto Mask','Автомаска готова':'Auto Mask complete','Восстановить оригинал':'Restore original','Добавить слой':'Add layer','Инструменты':'Tools'})

TRANSLATIONS.update({'кадров':'frames','Обрезка':'Trim','Первый кадр':'First frame','Последний кадр':'Last frame','Повтор предпросмотра':'Loop preview','Разделить':'Split','Удалить фрагмент':'Delete segment','Отменить':'Undo','Повторить':'Redo','Тяни края фрагмента для обрезки • кликай по дорожке для перемотки • S — разделить':'Drag clip edges to trim • click timeline to seek • S — split','Подогнать длительность проекта под клип':'Match project duration to clip','Применить монтаж':'Apply edits'})

TRANSLATIONS.update({'Редактор фото': 'Edit photo', 'Показать оригинал': 'Show original', 'Скругление углов (%)': 'Corner radius (%)', 'Температура': 'Temperature', 'Оттенок': 'Tint', 'Резкость': 'Sharpness', 'Размытие (px)': 'Blur (px)', 'Сбросить фото': 'Reset photo', 'Применить фото': 'Apply photo', 'Выбери слой изображения': 'Select an image layer', 'Отмена': 'Cancel'})
TRANSLATIONS.update({
    'Файл': 'File', 'Вид': 'View', 'Слои': 'Layers', 'Свойства': 'Properties',
    'Трансформация': 'Transform', 'Проект': 'Project', 'Устройство': 'Device',
    'Таймлайн': 'Timeline', 'Выше': 'Move up', 'Ниже': 'Move down',
    'Редактирование': 'Edit', 'Предпросмотр': 'Preview',
    'Холст': 'Canvas', 'По центру': 'Center',
    'Сбросить рабочее пространство': 'Reset workspace',
})

TRANSLATIONS.update({
    'Параметры экспорта .tendies': '.tendies export settings',
    'По состоянию iPhone (Lock ↔ Home)': 'iPhone state (Lock ↔ Home)',
    'Зацикливание': 'Loop', 'Туда-обратно': 'Ping-pong',
    'Native iOS · первый кадр': 'Native iOS · first frame',
    'Advanced CAML · первый кадр': 'Advanced CAML · first frame',
    'Режим': 'Mode', 'Как в источнике': 'Source FPS', 'Максимальный FPS': 'Maximum FPS',
    'Размер видеотекстур': 'Video texture size', 'Экспорт…': 'Export…',
    'Не удалось оценить видеотекстуры.': 'Could not estimate video textures.',
    '{count} текстур · ≈ {rgba:.0f} МиБ RGBA': '{count} textures · ≈ {rgba:.0f} MiB RGBA',
    'Разблокировка запускает видео вперёд, блокировка — назад.': 'Unlock plays the clip forward. Lock plays it in reverse.',
    'Видео воспроизводится независимо от блокировки.': 'Video plays independently of the lock state.',
    'Без звука. Размер текстур указан до обработки эффектов и поворота.': 'No audio. Texture estimates exclude effects and rotation.',
    'PNG выбранных исходных кадров: ≈ {size:.0f} МиБ.': 'Selected source PNGs: ≈ {size:.0f} MiB.',
    'Размер PNG станет известен после перекодирования.': 'PNG size depends on re-encoding.',
    'На iPhone возможны рывки. Снизьте FPS или размер видеотекстур.': 'Playback on iPhone may stutter. Try a lower FPS or smaller textures.',
    'Превышен лимит видеотекстур. Снизьте FPS или размер перед экспортом.': 'Video texture limit exceeded. Lower the FPS or texture size before exporting.',
    'При видеоэкспорте используются конечные позы и статические эффекты.': 'Video export uses endpoint poses and static effects.',
    'Камера не входит в видеоэкспорт.': 'Video export omits camera motion.',
})

TRANSLATIONS.update({
    'Автомаска фото': 'Photo Auto Mask',
    'Сила маски': 'Mask strength',
    'Применить к фото': 'Apply to photo',
    '100% полностью применяет маску, 0% сохраняет исходник.': '100% applies the full mask, 0% preserves the original.',
    'Автомаска видео': 'Video Auto Mask',
    'Выбрать текстуру': 'Choose texture',
    'Заменить текстуру': 'Replace texture',
})

TRANSLATIONS.update({
    'Ход операции': 'Operation progress',
    'Импорт файлов…': 'Importing files…',
    'Импорт изображения…': 'Importing image…',
    'Декодирование видео…': 'Decoding video…',
    'Чтение .tendies…': 'Reading .tendies…',
    'Подготовка .tendies…': 'Preparing .tendies…',
    'Экспорт MP4…': 'Exporting MP4…',
    'Добавление слоёв…': 'Adding layers…',
    'Добавление ресурсов…': 'Adding assets…',
    'Подготовка видеотекстур…': 'Preparing video textures…',
    'Обработка слоёв…': 'Processing layers…',
    'Сборка .tendies…': 'Packaging .tendies…',
})

TRANSLATIONS.update({
    'До': 'Before', 'После': 'After',
    'Сглаживание между кадрами': 'Frame smoothing',
    'Мягкость края': 'Edge softness',
    'Подготовка предпросмотра…': 'Preparing preview…',
    'Применить к видео': 'Apply to video',
})

TRANSLATIONS.update({
    'Отмена операции…': 'Cancelling…',
    'Операция отменена': 'Operation cancelled',
})

TRANSLATIONS.update({
    'Фон за часами': 'Background behind clock',
    'Перед часами': 'In front of clock',
    'Передний план': 'Foreground',
    'Поместить перед часами': 'Place in front of clock',
})

TRANSLATIONS.update({
    'Статичный экспорт': 'Still export',
    'Непрерывный цикл': 'Continuous loop',
    'По жесту Lock ↔ Home': 'Follow Lock ↔ Home gesture',
    'Воспроизведение': 'Playback',
    'Длина анимации': 'Animation length',
    'Анимированные частицы': 'Animated particles',
    'Каждый слой частиц сохраняет свой режим: цикл или Lock ↔ Home.': 'Each particle layer keeps its own playback mode: loop or Lock ↔ Home.',
})

TRANSLATIONS.update({
    'Композиция': 'Composition',
    'Сгруппировать': 'Group layers',
    'Выделите несколько слоёв: Ctrl или Shift': 'Select multiple layers with Ctrl or Shift',
    'Группа слоёв': 'Layer group',
    'Переименовать группу': 'Rename group',
    'Расформировать группу': 'Ungroup',
    'Переместить в группу': 'Move to group',
    'Убрать из группы': 'Remove from group',
})

TRANSLATIONS.update({
    'Открыть группу': 'Open group',
    '← Главная композиция': '← Main composition',
})

TRANSLATIONS.update({
    'В видеоэкспорте сохраняются конечные положения группы.': 'Video export uses group endpoint poses.',
})

TRANSLATIONS.update({
    'Тема оформления': 'Theme',
    'Лавандовая': 'Lavender', 'Графит': 'Graphite',
    'Океан': 'Ocean', 'Янтарь': 'Amber',
})

TRANSLATIONS.update({
    'Анимация изображения': 'Image animation',
    'Скорость, об/мин (+ по часовой, − против, 0 выключает)': 'Speed in RPM (+ clockwise, − counterclockwise, 0 off)',
    'Непрерывное вращение изображений использует анимацию CAML. Проверьте воспроизведение на iPhone.': 'Continuous image rotation uses CAML animation. Test playback on iPhone.',
})

TRANSLATIONS.update({
    'Точка привязки': 'Anchor point',
    'Укажите ось на изображении или перетащите перекрестие': 'Click the image to set the pivot, or drag the crosshair',
})
