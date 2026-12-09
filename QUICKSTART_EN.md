# Tendies Studio 6.6 — Quick start
1. Run the Windows setup EXE, then open Tendies Studio from Start. Python and FFmpeg are included in the compiled distribution; source builds require dependencies.
2. Select your iPhone model. Drag multiple images or videos from Explorer into Layers. PNG transparency is supported.
3. Select a layer and the beginning of the Lock → Home timeline. Move, scale or rotate it, then Apply / Key. Repeat at the end for Home. Play to preview.
4. Save the editable `.xsibn` project. Export `.tendies` with Advanced CAML unchecked for Native iOS mode.
5. Transfer the `.tendies` to your iPhone using a trusted file-transfer method. Import it with a compatible Tendies installer/restorer for your particular iOS version; follow that tool's instructions. Studio does not install wallpapers onto iOS itself. Compatibility is not guaranteed.
6. Select the installed wallpaper in iOS and test locking/unlocking. If dark or tinted appearance causes flicker, try light appearance.

Native export uses iOS timing and endpoint poses; intermediate keys and custom curves are preview-only. Video and particles are static in standard `.tendies` export. Advanced CAML is experimental. MP4 export is separate. AI background removal requires optional rembg in a source environment. Language changes take effect after restart. Save before closing.

## Auto Mask
Select a still-image layer and click Auto Mask. Processing takes place locally on CPU; the original is retained and can be restored via the layer context menu. Ctrl+Z undoes the result. The installer provisions the model automatically; no network is needed for inference. Fine details and anime subjects may need manual corrections. Video masks are not supported. Add layer and Tools menus contain the less frequently used controls.
