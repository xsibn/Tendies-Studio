# 9.2 Stable — Alive

- Link selected layers with the pick whip, set inheritance per channel and animate invisible null controllers.
- Animate camera movement and focus across layers with F7. Use F8 to animate still artwork with position, anchor and rotation pins.
- Motion export chooses lossless PNG encodings per frame. Compositing in strips, a bounded image cache and temporary files for transformed frames reduce peak memory on large projects. Allow extra time and disk space for export.
- Select Motion for these features. Native iOS and Advanced CAML do not reproduce the new animation tools.

# 9.1 Stable

- Select a video range and an iPhone crop before import. Click a detail to track it forward and backward through the clip.
- Compress PNG frames losslessly. Scrub to check framing before importing, especially around cuts and occlusions.
- Compare photo masks before and after adjusting strength and edge softness.
- Updated workspace controls and keyboard shortcuts.

# 9.0 Stable

- Motion Studio adds perspective, animation, lighting and lock screen effects with preview and multiselection.
- Draw paths, animate linked layers, copy motion, stagger layers, label and align artwork.
- Motion export supports state-driven TimeOffset and looping per depth plane. The default compact mode removes transparent borders, separates fixed opaque regions and keeps constant planes static. Repeated PNGs share a file while retaining every sample.
- The exporter uses temporary disk space to reduce peak memory. Full-frame Motion remains available. Native iOS and Advanced CAML omit Motion effects.
- Save editable projects as .xsibn. Existing 8.0 projects can be opened directly. Keep separate copies when using older versions.

# 6.6 Community Edition

See RELEASE_CHECKLIST.md for build and publication gates, QUICKSTART_EN.md or QUICKSTART_RU.md for usage, and THIRD_PARTY_NOTICES.md for licensing. English default; Language menu switches after restart.

Historical notes below refer to older versions.

# Tendies Studio 3.3 — Qt Lavender Pro
Install: bash install.sh. Launch from GNOME menu or /usr/bin/python3 ~/.local/share/xsibn-tendies-studio-3/studio.py. Previous versions remain installed. Uses PyQt6 and Zenity GTK file chooser; Qt fallback if Zenity is missing or fails. Cancellation may be indistinguishable from a Zenity failure depending on version. This is not the Nautilus file manager itself. Existing .xsibn projects retain the same schema. Stable exporter retained; experimental CAML keyframes not verified on iPhone. Video preview only; first frame exported. Unknown imported CAML effects not preserved. Qt runtime unavailable in build environment, so GUI not run here. Engine tests: python3 -m unittest test_engine. Syntax: python3 -m py_compile studio.py engine.py. Autosave in ~/.local/share/xsibn-tendies-studio-3/autosave.xsibn (open manually).


## 3.1 update

- Added an overscan editing canvas around the iPhone frame.
- Off-screen layers remain visible outside the display bounds.
- The device frame stays visible as a guide, so unlock animations are easier to stage.


## 3.2 update

- Canvas zoom controls added: Ctrl+Wheel, Ctrl+=, Ctrl+-, 100%, Fit, Center.
- Canvas panning added: Alt+Drag or middle mouse drag.
- Overscan preview can be toggled on/off.
- Grid guide toggle added.
- Safe-area guides added.
- Lock-screen guides added for Dynamic Island / top and bottom lock regions.
- Zoom percentage indicator added.
- Helpful interaction hint is shown at the bottom of the canvas.

## 3.3 — Motion workspace
- Fixed Fit callback initialization and zoom anchor when panned.
- Overscan off clips artwork to the device; outline and guides are painted above artwork.
- Minimap: click to navigate. Rectangles approximate layer bounds (rotation not represented).
- Click layers on canvas; Snap aligns centers and unrotated edges, Shift temporarily bypasses snapping.
- Fit/cover/center selected layer in current state; exit timeline preview first.
- Motion path displays interpolated trajectory of selected layer for current transition.
- Loop preview, approximate 30 fps frame stepping, drag intermediate timeline keys.
- 1:1 displays one logical project point per Qt logical pixel; zoom label is relative to Fit.
- Engine unchanged; 4 engine tests pass. GUI requires local PyQt6 test; no claim of device parity. Guides are approximate. Video export still first frame, intermediate CAML experimental.

## 4.0 Windows preview
Extract to a permanent folder. Install Python 3.12 or 3.13 x64 from python.org with the launcher. Run install-windows.cmd, then start-windows.cmd. Internet is required for pip. For video install FFmpeg on PATH or put ffmpeg.exe next to studio.py. Optional build-exe.cmd creates a Windows onedir distribution locally; keep the entire dist folder. Windows uses native file dialogs and system fonts; autosave is in %LOCALAPPDATA%/XSIBN/TendiesStudio. The transfer button opens the export folder, not AirDrop. Linux retains the existing install.sh and Puffdrop. Project schema and engine unchanged. Video export still uses first frame; experimental CAML not verified on iPhone. Windows GUI and EXE build not tested in this Linux environment.

# 5.0 Motion Studio
Windows: run install-windows.cmd then start-windows.cmd, or install Inno Setup 6 and run build-installer.cmd to build installer/Tendies-Studio-Setup.exe. Requires Python 3.12/3.13 x64 and internet for build dependencies. Setup includes the PyInstaller app folder; end users of the compiled setup do not need Python. FFmpeg is optional; place ffmpeg.exe alongside build script before building to bundle it (respect its license when redistributing). Installer is unsigned and has not been built/tested on Windows here. Linux: bash install.sh.

- Two screens: toggles side-by-side Lock/Home endpoint preview; click again to return to editing.
- Particles: choose Snow/Rain/Stars/Embers, count, seed, speed, size; select the particle layer and reopen to edit. Motion appears when playing the timeline; export bakes time zero into PNG (layer transitions still work).
- Pen: select layer, click Pen, click polygon vertices, click Close. Escape cancels. Clear mask removes mask. No Bezier handles yet. Feather and inverse in Effects. Original image stays intact.
- Effects: brightness, contrast, saturation, blur, lavender glow, mask feather/invert. Apply with OK; reset restores defaults. Raster effects baked into the export, not independently animated. Glow is constrained to original image bounds.
- Existing project format and CAML exporter retained. Preview approximate. Video export still first frame; intermediate CAML keyframes experimental. No native dynamic particle export.
- Tests: python -m unittest test_engine test_effects. GUI not tested in this environment (PyQt6 unavailable).


## 5.1 — Device presets and bundled FFmpeg
- Select iPhone model above the canvas. Pixel and logical point sizes are displayed. Old projects default to the 13 Pro size. Changing device scales positions, keys and layer sizes relative to display width; undo is supported. Lock/safe guides remain approximate. Imported files with identical screen classes cannot distinguish device models (e.g. mini vs X).
- CAML root size, screen class, archive paths and wallpaper metadata are updated for different device sizes. Only the original 390×844 template has prior physical iPhone validation; other classes are experimental.
- Windows install automatically downloads the pinned imageio-ffmpeg wheel containing FFmpeg. Build scripts verify the executable and bundle the wheel resources in the PyInstaller distribution, included by Inno Setup. Build requires internet access; the resulting installer does not require separate FFmpeg or Python. Windows build has not been run here.
- FFmpeg binary licensing/source: https://github.com/imageio/imageio-ffmpeg/tree/v0.6.0 and https://ffmpeg.org/legal.html ; if distributing compiled installers, provide applicable FFmpeg license notices and corresponding source for the binary and linked libraries. This source archive does not contain FFmpeg binaries.
- Tests: python -m unittest test_engine test_effects test_devices. Video export still uses the first frame; particle export remains static.

## 5.2
- Explicit Edit / Preview selector. Play enters read-only preview; Stop returns to editing. Scrubbing in Edit allows keyframe editing. Preview clips to phone bounds and hides editing guides.
- Selected layer has a circular rotation handle above its bounds; Shift snaps to 15 degrees. Rotation remains global per layer (not keyframed), baked by the existing exporter.
- Select a video/GIF layer and click Монтаж видео to trim decoded frames, reverse, change playback speed, extract a still or export the edited clip as a separate silent MP4. Original imported clips are limited to 10 seconds, 12 fps proxy frames. MP4 export uses proxy frames, not the full composition. .tendies still exports a static first frame. Trim changes are undoable in the current session.
- GUI and Windows installer not executed in this environment. Python syntax and engine/FFmpeg tests run on Linux.

## 5.3 — Animated rotation
Rotation is now the fifth pose component in degrees. Old projects migrate their global angle into every state and existing keyframe. In Edit mode select Lock and apply an angle, select Home and apply another, or scrub the transition and add a key. Positive angles rotate counterclockwise in the canvas. Multiple turns are supported. Stop keeps the playhead for editing; selecting a state exits timeline editing. Dynamic rotation automatically exports experimental CAML transform.rotation.z in radians, including intermediate rotation keys; enable experimental CAML for intermediate keys of other properties. Static angles retain the previous raster export. Apple runtime compatibility is unverified. Imported CAML restores supported endpoint angles but not intermediate keyframes.

## 5.4 — Unified Timeline
Default timeline is Lock → Home. Click either end or scrub to edit that pose; intermediate edits create keys. Other transitions are available in a dialog. Video import sets transition duration to the imported proxy duration; select a video and use the duration button to resync after trimming. The blue strip shows clip duration (clipped to scene duration). Graph Editor edits one cubic Bezier progress curve per layer, applied to each key interval and all transform properties. Bezier export uses experimental sampled CAML, automatically enabled. Video still exports as a single first frame in .tendies. GUI and iPhone playback not verified in build environment.

## 6.0 Professional Preview
Studio Pro menu: whole-composition silent MP4 (CPU composition, optional NVENC encoding with CPU fallback), temporal supersampling motion blur, per-property easing curves, effect keys, basic camera/depth simulation, resource browser, undo history thumbnails, user presets, configurable shortcuts, compatibility notes. Camera preview is applied in Preview mode, not the editing canvas. Experimental flattened .tendies sequence uses up to 48 raster layers and opacity animations; not verified on iPhone, no depth separation. Normal .tendies keeps the previous exporter and does not include camera or animated raster effects. AI image background removal is optional: install `rembg[cpu]` in the Python environment (GPU requires compatible ONNX/CUDA); model download required, not tested here. Video AI, GPU canvas rendering, actual update server and automatic updates are not implemented. Windows installer must be built locally; Qt GUI not tested in this environment. MP4 contains the wallpaper composition without simulated iOS UI/audio, at source proxy quality for video. Full native resolution or half resolution, 12–60 FPS. Per-property curves share existing key times. Presets retain absolute coordinates; use on same device size for best results.

## 6.1 — iOS state synchronization fix
Normal export now copies Lock into Locked and Sleep, and Home into Unlock, without modifying the source project. Authored Lock/Home transition keys are copied to corresponding cross-family state pairs in experimental export. This follows the state pattern in the original working sample. For deliberately independent states or other transition keys choose Studio Pro → Режим состояний iOS → independent five states. Normal export warns about this mapping. The old spring animation syntax is retained; physical iPhone playback and GUI on Windows must still be verified. No changes to video export support in this release. Tests: python -m unittest discover (26 tests).

## 6.2 Resource Workflow
Normal editing synchronizes Lock/Locked/Sleep and Home/Unlock in memory, on open/save and export. Expert mode preserves independent states. Resources dock supports multi-file selection and dropping files or folders (one level). Imported images and video proxies are embedded in projects; adding resources to the scene is a separate action. Videos use up to 10 seconds at 12 FPS; full original video is not embedded. Duplicate files are detected by SHA-256. Removing a resource does not remove existing layers. GUI runtime not tested in build environment.

## 6.3 — export identity fix
Every export receives a fresh four-digit wallpaper ID and descriptor UUID. IDs are tracked in a local SQLite database across restarts; collisions with wallpapers from other applications cannot be ruled out. The numeric ID is updated in the descriptor, Wallpaper.plist, suggestion metadata, userInfo and archive paths. Stable export omits constant wildcard spring transitions while retaining state values; experimental keyframe tracks are left untouched. State synchronization from 6.2 is retained. The ID repair was confirmed by the user's two device tests; this packaged build has not yet been tested on iOS or Windows.

## 6.4 — direct layer import
Drop multiple media files or folders directly into Layers or Canvas. Every supported file becomes a layer; batch import is one undo operation. The old resource dock is hidden by default and remains available for existing asset libraries. Video proxy limitations unchanged.

## 6.5 — Native iOS (Test D)
Default export uses three states (Locked, Unlock, Sleep), Home as base, and six empty wildcard transitions per group. No explicit spring/keyframe animations are emitted unless Advanced CAML is explicitly enabled. Intermediate keys, easing, timing and full rotations are not guaranteed in native mode; the UI warns before export. Endpoint rotation and opacity changes require device verification. Manual states apply only to Advanced CAML. Native archives can be reimported with Locked/Unlock mapped back to Lock/Home. Windows GUI and iPhone playback of this build not tested here. Previous README sections describe historical releases.

## 7.4 — Texture playback beta
Video export now offers independent looping PNG texture animation, ping-pong, or still fallback. See VIDEO_EXPORT.md. Device playback is not verified; the native still export remains unchanged.

## 7.4.1 — Ping-pong fix
Ping-pong now repeats an explicit forward/reverse texture sequence without relying on CAML autoreverses. No duplicate PNG assets. Device verification pending.

## 7.7 High Quality Video
See VIDEO_EXPORT.md for current import options, texture budgets, and limitations; the older version-specific limits above are historical. Reimport source clips for higher resolution/FPS. Existing projects are preserved.

## 7.8 Visual Clip Editor
Select a video/GIF layer and click Edit clip (or right-click the layer). The clip editor works on already imported frames. Click or drag the filmstrip to seek, drag the selected segment edges to trim, use S to split at the playhead, delete unwanted segments and use the arrow buttons to reorder them. Space toggles playback, Ctrl+Z and Ctrl+Shift+Z undo/redo segment edits. Use the speed and reverse controls to change the whole clip. Apply commits the resulting frame sequence to the selected layer; Cancel leaves the project unchanged. Project Undo can restore the previous sequence. Optional Match project duration changes the duration of the entire wallpaper transition, not just this layer. In State-driven mode iOS still maps the entire edited clip to the transition duration. This is a single-layer clip editor, not a multitrack NLE. MP4 export uses the existing FFmpeg path and does not retain alpha; .tendies retains RGBA frames. No new dependencies. GUI execution and device playback require testing.

## 7.9 Photo Editor
Select an image layer and choose **Edit photo** in the composition toolbar or layer context menu. Adjust corner radius (percentage of shorter image side), brightness, contrast, saturation, temperature, tint, sharpness and blur. Show original compares the unedited source; Reset restores all adjustment values. Apply commits a lossless RGBA PNG at original imported dimensions with existing layer positions and animation preserved. Reopening retains the original photo and settings until another tool changes its raster. Cancel leaves the project unchanged. Project Undo/Redo also works. The photo editor does not process video clips; the existing Clip Editor remains separate. Preview is downsampled for responsiveness; final render uses full source size. No new dependencies. GUI and device testing remain required.

## 8.0 Workspace Redesign

- The project toolbar has New, Open, Save, iPhone preview and export. The
  second toolbar has canvas overlays, snapping and view controls.
- Open Windows to show Layers, Properties, Timeline or Assets. Drag a dock's
  title bar to move it. Dock layout and window geometry are restored on launch.
  Windows > Reset workspace restores the dock arrangement.
- Expand Project in Properties for duration, spring and background.
  Select a layer to show its transform and editing tools. The timeline toolbar
  includes the graph editor, key removal, undo and redo.
- The existing project format and TimeOffset export engine continue to be used.
- Export .tendies opens a settings dialog for playback mode, maximum FPS and
  video texture size. It shows the expected texture count and decoded memory
  before effects and rotation. Native iOS and Advanced CAML can export the first
  frame of video layers. Export quality adjustments apply only to the exported file.
