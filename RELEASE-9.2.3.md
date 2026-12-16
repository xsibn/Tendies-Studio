# Tendies Studio 9.2.3 Stable · Alive

## Русский

В 9.2.3 ускорили работу с многослойными проектами и видео. В релиз вошли и изменения 9.2.2.

- Предпросмотр телефона открывается без обработки всего ролика. Редактор готовит ближайшие кадры в фоне и повторно использует статичные части сцены.
- Таймлайн отрисовывает только видимые строки. Обновление свойств и привязка объектов при перетаскивании требуют меньше вычислений.
- История правок занимает меньше памяти. При отмене и повторе действий редактор повторно использует готовые изображения.
- Эффекты можно оценить прямо на холсте. Во время воспроизведения детализация тяжёлых слоёв временно снижается и восстанавливается после остановки. Качество экспорта не меняется.
- В редакторе Wake (F9) можно задать каждому слою стартовую позицию и задержку появления при переходе Sleep → Lock.
- Автосохранение работает в фоне.

**Windows** · Setup обновляет стабильную версию. Для запуска без установки распакуйте Portable целиком и откройте Tendies-Studio.exe. Python устанавливать отдельно не нужно.

При резкой перемотке видео с тяжёлыми эффектами возможны краткие задержки.

## English

9.2.3 improves responsiveness in projects with many layers and video clips. It also includes the changes from 9.2.2.

- Phone preview opens without processing the entire clip. The editor prepares nearby frames in the background and reuses static parts of the scene.
- The timeline draws only visible rows. Property updates and snapping during drags require less work.
- Edit history uses less memory. Undo and redo reuse cached images.
- Preview effects directly on the canvas. During playback, demanding layers temporarily render at lower detail. Full detail returns when playback stops. Export quality stays unchanged.
- In the Wake editor (F9), set a separate starting position and delay for each layer during the Sleep → Lock transition.
- Autosave runs in the background.

**Windows** · Setup updates the stable installation. To run without installing, extract the entire Portable archive and open Tendies-Studio.exe. Python is bundled.

Rapid scrubbing through video with demanding effects can still cause brief pauses.
