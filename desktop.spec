# Local GPL-3.0 desktop and JSON control interface using one copy of the runtime.
from PyInstaller.utils.hooks import collect_all,collect_submodules
from pathlib import Path
import os
d,b,h=collect_all('winrt')
h+=collect_submodules('comtypes.gen')
root=Path(SPECPATH)
datas=d+[(str(root/'ui'),'ui'),(str(root/'assets'/'app.ico'),'assets'),
 (str(root/'backend'/'panel'/'lamps.json'),'panel'),(str(root/'backend'/'panel'/'palettes.json'),'panel'),
 (str(root/'backend'/'g610'/'panel'/'lamps.json'),'g610/panel')]
a=Analysis([str(root/'backend'/'desktop_entry.py')],pathex=[str(root/'backend'),str(root/'backend'/'g610')],
 binaries=b,datas=datas,hiddenimports=h,hookspath=[],hooksconfig={},runtime_hooks=[],excludes=[],noarchive=False,optimize=0)
pyz=PYZ(a.pure)
def exe(name,console):
    return EXE(pyz,a.scripts,[],exclude_binaries=True,name=name,debug=False,bootloader_ignore_signals=False,strip=False,upx=False,
               console=console,uac_admin=False,disable_windowed_traceback=False,argv_emulation=False,target_arch=None,codesign_identity=None,
               entitlements_file=None,icon=str(root/'assets'/'app.ico'),version=str(root/'assets'/'version.txt'))
main=exe('LumaFlow',False)
command=exe('LightingCtl',True)
coll=COLLECT(main,command,a.binaries,a.datas,strip=False,upx=False,upx_exclude=[],name='Lighting')
