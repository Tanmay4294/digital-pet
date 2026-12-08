# PyInstaller onedir build for Windows. Run from the repository root:
# python -m PyInstaller --noconfirm CubePet.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH)
datas = [(str(root / 'assets' / 'icon.png'), 'assets'), (str(root / 'assets' / 'icon.ico'), 'assets')]
binaries = []
hiddenimports = []
for package in ('pycaw', 'soundcard'):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden
hiddenimports += [
    'comtypes', 'comtypes.client', 'comtypes.gen', 'pynput.keyboard._win32',
    'pynput._util.win32', 'win32timezone',
]

# PyInstaller's Qt hooks collect the Qt modules and platform plugins the app uses.

a = Analysis(
    ['app/main.py'],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='CubePet',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon=str(root / 'assets' / 'icon.ico'),
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=True, name='CubePet')
