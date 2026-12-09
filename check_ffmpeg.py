import subprocess, sys
from pathlib import Path
import imageio_ffmpeg
path=Path(imageio_ffmpeg.__file__).parent/'binaries'
files=list(path.glob('ffmpeg*.exe'))
if len(files)!=1: raise SystemExit('Bundled Windows FFmpeg not found')
subprocess.run([str(files[0]),'-version'],check=True)
print('Bundled FFmpeg ready:',files[0].name)
