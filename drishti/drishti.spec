from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules


ROOT = Path(SPECPATH).resolve()
datas = [(str(ROOT / "ui" / "assets"), "ui/assets")]
binaries = []
hiddenimports = []

# These packages use runtime imports and ship non-Python resources or libraries.
for package in ("sdl2", "sdl2dll"):
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas.extend(package_datas)
    binaries.extend(package_binaries)
    hiddenimports.extend(package_hiddenimports)

# Collect only the OpenGL rendering modules used by the 3D view. Collecting all
# of PyOpenGL also probes unrelated GLES and Tk integrations during the build.
hiddenimports.extend(collect_submodules("pyqtgraph.opengl"))
hiddenimports.extend(collect_submodules("OpenGL.GL"))
hiddenimports.extend(collect_submodules("OpenGL.raw.GL"))
hiddenimports.extend(collect_submodules("OpenGL.platform"))

analysis = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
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
python_archive = PYZ(analysis.pure)
application = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="Drishti",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
bundle = COLLECT(
    application,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="Drishti",
)
