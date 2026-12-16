# Tendies Studio 9.2.1 Stable · Alive

## Русский

Обновление исправляет поворот слоёв при свайпе между экраном блокировки и домашним экраном iPhone.

- В Native iOS, видео по жесту, циклах, режиме «Туда-обратно» и анимированных частицах плавный поворот включается автоматически для проектов с вращением. Учитывается поворот группы. Видео по жесту сохраняет управление через TimeOffset.
- В Advanced CAML вложенные слои сохраняют авторские ключи. Для полного оборота или промежуточных углов используйте этот режим. В системном режиме iOS управляет временем и траекторией переходов.
- Исправлено сохранение проектов с Unicode в названиях. Большие проекты записываются частями. Предыдущий файл заменяется только после успешной записи.
- Снижено потребление памяти при просмотре большого числа слоёв. Случайный ключ размытия можно удалить через «Анимация → Удалить ключ эффекта…».

**Windows x64** · Для обычной установки выберите Setup.exe. Для запуска без установки распакуйте Portable.zip целиком. Устанавливать Python отдельно не нужно.

На iPhone проверен способ поворота с зацикленным видео. Другие режимы проверены автоматическими тестами. Работа обоев может отличаться в зависимости от версии iOS.

## English

This patch fixes layer rotation when swiping between the iPhone Lock Screen and Home Screen.

- Smooth swipe rotation is enabled automatically for rotating layers and groups in Native iOS, gesture-driven video, loops, ping-pong and animated particles. Gesture video retains TimeOffset playback.
- Advanced CAML preserves authored keys inside nested layers. Use it for full turns or intermediate angles. In native mode, iOS controls transition timing and paths.
- Unicode names are supported when saving projects. Large projects are written incrementally, and the previous file is replaced only after a successful write.
- Preview memory usage is reduced for scenes with many layers. Remove an accidental blur key under Animation → Delete effect key.

**Windows x64** · Use Setup.exe to install or extract the entire Portable.zip to run without installation. Python is bundled.

The rotation method was tested on an iPhone with looping video. Other modes were covered by automated tests. Playback can vary by iOS version.