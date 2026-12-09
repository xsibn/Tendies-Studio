from pathlib import Path
from importlib.metadata import distributions
import shutil,subprocess,sys
root=Path('dist/Tendies-Studio'); out=root/'ThirdPartyLicenses';out.mkdir(parents=True,exist_ok=True)
versions=[]
for d in distributions():
 name=d.metadata['Name']; versions.append(f'{name}=={d.version}')
 for f in d.files or []:
  if f.name.lower().startswith(('license','copying','notice','copyright')) or '/licenses/' in str(f).lower():
   src=d.locate_file(f)
   if src.is_file():
    dst=out/name/str(f).replace('..','_');dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
(out/'versions.txt').write_text('\n'.join(sorted(versions)),encoding='utf-8')
for name in ('LICENSE.txt','LICENSE'):
 src=Path(sys.base_prefix)/name
 if src.is_file():shutil.copyfile(src,out/('Python-'+name))
ff=list(root.rglob('ffmpeg*.exe'))
if not ff:raise SystemExit('Missing bundled FFmpeg')
with (out/'FFmpeg-build.txt').open('wb') as f:
 for arg in ('-version','-buildconf','-L'):subprocess.run([str(ff[0].resolve()),arg],stdout=f,stderr=subprocess.STDOUT,check=True)
shutil.copyfile('docs/THIRD_PARTY_NOTICES.md',out/'README.md')
shutil.copyfile('LICENSE',root/'LICENSE')
shutil.copytree("docs/licenses",out/"ReferenceLicenseTexts",dirs_exist_ok=True)
