# Third-party notices and release requirements
Tendies Studio is unofficial and is not affiliated with Apple.

- Python: PSF license — https://docs.python.org/3/license.html
- PyQt6: GPL v3 or Riverbank commercial license — https://www.riverbankcomputing.com/software/pyqt/license
- Qt: applicable LGPL/GPL/commercial terms — https://www.qt.io/licensing/
- Pillow: HPND — https://github.com/python-pillow/Pillow/blob/main/LICENSE
- imageio-ffmpeg: BSD-2-Clause — https://github.com/imageio/imageio-ffmpeg/tree/v0.6.0
- FFmpeg: LGPL or GPL depending on actual binary configuration and linked libraries — https://ffmpeg.org/legal.html
- PyInstaller: GPL with bootloader exception — https://pyinstaller.org/en/stable/license.html
- Inno Setup: https://jrsoftware.org/files/is/license.txt

The build collects installed distribution notices and FFmpeg build configuration into the application directory. This is not a legal clearance or a complete corresponding-source bundle. Before public distribution, choose a compatible license for your application (PyQt GPL requires GPL-compatible distribution and corresponding source unless commercially licensed), provide exact corresponding source and required notices for Qt/FFmpeg and linked components, and satisfy their applicable terms. FFmpeg source must correspond to the actual wheel binary, not just an arbitrary upstream release. Review all bundled template metadata rights and third-party assets. The original bitmap in the template was replaced with a transparent placeholder, but the template metadata provenance and redistribution rights remain unverified. Do not publish until these matters are resolved. No third-party license is replaced by this notice. No application license has been assigned on the owner's behalf.

## Auto Mask (7.2)
Local inference uses ONNX Runtime (MIT), NumPy (BSD-3-Clause), and U²-Net small (U2NETP). Model obtained at build/install time from https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx (checksum from rembg's U2netpSession). Original project: https://github.com/xuebinqin/U-2-Net (Apache-2.0). Verify redistribution rights for the particular converted model weights before public release. The app does not upload images. The model is not included in the source ZIP; it is provisioned at build/install time.
