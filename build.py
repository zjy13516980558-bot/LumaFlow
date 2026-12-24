"""Reproducible build order. Run from a dedicated Windows Python 3.12 venv."""
from pathlib import Path
import subprocess,sys,os,shutil,hashlib
os.chdir(Path(__file__).parent)
PY=sys.executable
def run(*args):
    print('Building',args[-1],flush=True)
    result=subprocess.run([PY,'-I',*args])
    if result.returncode:raise SystemExit(result.returncode)
def build(name,entry,*extra):
    run('-m','PyInstaller','--noconfirm','--windowed','--name',name,'--paths','backend','--paths','backend/g610',
        '--collect-submodules','comtypes.gen','--icon','assets/app.ico','--version-file','assets/version.txt','--add-data','backend/panel/lamps.json;panel',
        '--add-data','backend/panel/palettes.json;panel',*extra,'backend/'+entry)
def seal():
    run('-B','seal_build.py',str(Path('dist/MADE90-Lighting.exe').absolute()))
def engines():
    build('MADE90-Lighting','desktop_runtime.py','--onefile')
    # Only the explicit game-mode action requests runas. An accidental
    # double-click of the helper exits quietly before the renderer loads.
    build('MADE90-Game','game_entry.py','--onedir')
    seal()
def g610():
    build('G610-Lighting','g610/g610_live.py','--onefile','--add-data','backend/g610/panel/lamps.json;g610/panel')
def panel():
    seal()
    run('-B','tools/notices.py')
    run('-m','PyInstaller','--noconfirm','desktop.spec')
    dest=Path('dist/Lighting')
    for name in ['G610-Lighting.exe','MADE90-Lighting.exe']:shutil.copy2(Path('dist')/name,dest/name)
    shutil.copytree('dist/MADE90-Game',dest/'MADE90-Game',dirs_exist_ok=True)
    for name in ('LICENSE','THIRD_PARTY_NOTICES.md','AI-API.md','UPSTREAM.md','使用说明.md','build-requirements.txt'):
        if Path(name).exists():shutil.copy2(name,dest/name)
    if Path('notices').is_dir():shutil.copytree('notices',dest/'notices',dirs_exist_ok=True)
    if Path('docs').is_dir():shutil.copytree('docs',dest/'帮助',dirs_exist_ok=True)
    print('Release folder',dest.absolute())
if __name__=='__main__':
    jobs=sys.argv[1:] or ['icon','engines','g610','panel']
    for job in jobs:
        if job=='icon':run('tools/icon.py')
        else:{'engines':engines,'g610':g610,'panel':panel,'seal':seal}[job]()
