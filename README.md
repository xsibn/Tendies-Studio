<p align="center">
  <img src="assets/icon.png" width="72" height="72" alt="Tendies Studio icon">
</p>

<h1 align="center">Tendies Studio 9.2.3 Stable</h1>

<p align="center">
  A desktop editor for animated iPhone wallpapers.<br>
  Build a layered scene, animate Lock and Home, and export a <code>.tendies</code> package.
</p>

<p align="center">
  <a href="https://github.com/xsibn/Tendies-Studio/releases"><strong>Releases</strong></a>
  · <a href="docs/QUICKSTART_EN.md">Quick start</a>
  · <a href="docs/QUICKSTART_RU.md">Инструкция на русском</a>
</p>

**9.2.3** · Faster timeline, undo, video preview and layer editing. [Release notes](RELEASE-9.2.3.md)

**9.2.2** · Faster canvas playback, live effect previews and background autosaves. [Release notes](RELEASE-9.2.2.md)

**9.2.1 bug fixes** · Smoother swipe rotation and safer autosaves. [Release notes](RELEASE-9.2.1.md)

**New in 9.2 — Alive** · Link layers to null objects, animate a camera with parallax and focus, and deform still images with Puppet Tool. [Release notes](docs/CHANGELOG.md)

![Tendies Studio 8.0 with the Night Orbit demo open in the canvas, layers and properties beside it, and motion keyframes on the timeline](docs/workspace.png)

*The 8.0 workspace with a sample Lock → Home animation.*

## What you can make

- **Layered wallpapers.** Arrange photos, video, GIFs, text and shapes. Set separate Lock and Home poses and edit motion on the timeline.
- **Edited media.** Trim, split, reverse or freeze video clips. Adjust photo color, round corners, or remove image backgrounds.
- **Interactive previews.** Compare Lock and Home side by side or try gestures in iPhone Preview before exporting.
- **Export for your scene.** Save editable projects as `.xsibn`. Export `.tendies` with state-driven video, loop, ping-pong or a still frame, or render the composition as MP4. The export dialog lets you cap FPS and scale video textures without changing the project.

## Get started

| Platform | Run from source |
| --- | --- |
| Windows | Install Python 3.12 or 3.13 (64-bit), run `.\scripts\install-windows.cmd`, then `.\scripts\start-windows.cmd`. |
| Linux | Run `bash scripts/install.sh`. |

On first launch, drop media onto the canvas or into **Layers**, set your Lock and Home poses, then click **iPhone** to preview or **Export .tendies** to create the wallpaper package.

## Compatibility

Tendies Studio runs on Windows and Linux. Playback of exported wallpapers depends on the iPhone model, iOS version and texture size. See [video export modes and limits](docs/VIDEO_EXPORT.md) and [what iPhone Preview simulates](docs/INTERACTIVE_PREVIEW.md).

## Repository layout

| Folder | Contents |
| --- | --- |
| [app](app/) | Desktop editor and export code |
| [assets](assets/) | App icons, wallpaper template and segmentation model |
| [docs](docs/) | Guides, release history and screenshots |
| [scripts](scripts/) | Installers and build scripts |
| [tests](tests/) | Automated tests |

Run the tests from the project root with `python -m unittest discover` after installing the dependencies.

## Project resources

[Changelog](docs/CHANGELOG.md) · [Build and release checklist](docs/RELEASE_CHECKLIST.md) · [Build from Linux](docs/BUILD_FROM_LINUX.md) · [Third-party notices](docs/THIRD_PARTY_NOTICES.md) · [Report an issue](https://github.com/xsibn/Tendies-Studio/issues)
