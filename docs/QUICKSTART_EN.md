# Tendies Studio 9.2 Stable — Quick start

### Animation in 9.2

1. Create a controller with + Null. Select layers and drag ◎ onto the controller in the same composition. Use Parent to choose which properties to inherit.
2. Press F7 to edit the camera. Set depth per layer and focus at Lock and Home. Increase blur strength to see depth of field. Editing motion or focus between endpoints creates a key.
3. Select a still image and press F8. Add anchor pins, then drag a position pin at your chosen time. Set amplitude and whole cycles for looping movement.
4. Export with Motion · Lock ↔ Home or Motion · Loop. Compact export keeps resolution and frame rate. Leave free disk space for temporary files.

1. Run the Windows setup EXE, then open Tendies Studio from Start. Python and FFmpeg are included in the compiled distribution; source builds require dependencies.
2. Select your iPhone model. Drag multiple images or videos from Explorer into Layers. PNG transparency is supported.
3. Select a layer and the beginning of the Lock → Home timeline. Move, scale or rotate it, then Apply / Key. Repeat at the end for Home. Play to preview.
4. Save the editable `.xsibn` project. Export `.tendies` with Advanced CAML unchecked for Native iOS mode.
5. Transfer the `.tendies` to your iPhone using a trusted file-transfer method. Import it with a compatible Tendies installer/restorer for your particular iOS version; follow that tool's instructions. Studio does not install wallpapers onto iOS itself. Compatibility is not guaranteed.
6. Select the installed wallpaper in iOS and test locking/unlocking. If dark or tinted appearance causes flicker, try light appearance.

Native export uses iOS timing and endpoint poses; intermediate keys and custom curves are preview-only. Video and particles are static in standard `.tendies` export. Advanced CAML is experimental. MP4 export is separate. AI background removal requires optional rembg in a source environment. Language changes take effect after restart. Save before closing.

## Auto Mask
Select a still-image layer and click Auto Mask. Processing takes place locally on CPU; the original is retained and can be restored via the layer context menu. Ctrl+Z undoes the result. The installer provisions the model automatically; no network is needed for inference. Fine details and anime subjects may need manual corrections. Video masks are not supported. Add layer and Tools menus contain the less frequently used controls.

## Motion Studio

Select one or more layers with Ctrl or Shift and open **Motion Studio** in Properties. Pause the preview to scrub. Search by English or Russian name. OK applies changed controls to the selection.

* Center several small images on the same depth plane and enable Carousel together to space their phases evenly. Perspective, scale and stacking simulate depth on flat artwork.
* Pick a Parent within the same folder and enable Orbit to revolve around it. Moving a child to another folder suspends the link.
* Echo and Motion Trail sample earlier positions. Add movement first. Phase and cycles control periodic effects. Delay compresses the remaining time. Ping-Pong plays both directions in one transition.
* Clock reveal and Clock burst move the layer behind the clock. Use a background layer for sparks. iOS supplies the clock.
* Right-click a layer → **Motion** to draw a path, copy or paste animation, randomize, shake the camera, label, align or stagger layers. A path overrides X/Y with offsets from the starting pose until removed. Esc cancels drawing. Hold Shift to bypass snapping.
* Paste replaces motion and keys while retaining the destination Lock position. Ctrl+Z undoes changes. Reset Motion keeps ordinary keys, camera settings and depth plane.

Save the editable .xsibn project. Choose **Motion · Lock ↔ Home** or **Motion · Loop** to bake all layers into textures per depth plane. Video and continuous motion are limited to the composition duration. Start at 12 FPS and 50%, reducing either for memory. Verify playback on iPhone. Legacy export modes omit Motion. MP4 contains no system clock.


### Export in 9.2 Stable

Motion enables **Trim textures losslessly** by default. The memory estimate uses full frames before trimming. Actual savings depend on motion and transparency. Processing needs temporary disk space for PNGs and may take longer. If seams or misalignment appear on your iPhone, disable trimming and export again at the same FPS and scale. The project remains unchanged.

