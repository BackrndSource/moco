from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules


ROOT = Path(SPECPATH).resolve()
datas = [(str(ROOT / "ui" / "assets"), "ui/assets")]
binaries = []
hiddenimports = []

# PySDL2 is Python code. The sdl2dll package supplies SDL's native libraries.
# Keep those libraries under their package path so they do not collide with
# the Python `sdl2` package directory in PyInstaller's _internal folder.
hiddenimports.extend(collect_submodules("sdl2"))
hiddenimports.append("sdl2dll")
binaries.extend(collect_dynamic_libs("sdl2dll"))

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
    name="MocoUI",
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
    name="MocoUI",
)
