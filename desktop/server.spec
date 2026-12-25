# PyInstaller recipe: python -m PyInstaller --distpath desktop/bundle --workpath desktop/work desktop/server.spec
import os
from PyInstaller.utils.hooks import collect_submodules
root = os.path.dirname(SPECPATH)
a = Analysis([os.path.join(SPECPATH, 'server.py')], pathex=[os.path.join(root, 'backend')],
             hiddenimports=collect_submodules('uvicorn') + ['websockets', 'argon2'],
             datas=[(os.path.join(root, 'backend/app/content'), 'app/content')],
             excludes=['tkinter', 'numpy', 'PIL', 'playwright', 'pytest'])
exe = EXE(PYZ(a.pure), a.scripts, [('X utf8=1', None, 'OPTION')], exclude_binaries=True, name='tabiya-server', console=True)
COLLECT(exe, a.binaries, a.datas, name='tabiya-server')
