from pathlib import Path
import os

from PyInstaller.utils.hooks import (
    collect_all,
    collect_dynamic_libs,
    collect_submodules,
)


ROOT = Path(SPECPATH).resolve()
datas = [(str(ROOT / "ui" / "assets"), "ui/assets")]
binaries = []
hiddenimports = []

# Include service templates in every build. Sangam
# binaries and their dedicated manifest are optional for developer builds and
# are supplied by the release workflow.
ROBOT_RESOURCES = Path(
    os.environ.get(
        "MOCO_ROBOT_INSTALL_RESOURCES",
        ROOT / "resources" / "robot_install",
    )
)
robot_bundle = ROBOT_RESOURCES / "bundles" / "crl200s-armv7-musl"
for source, destination in (
    (
        ROBOT_RESOURCES / "templates" / "sangamio.toml",
        "resources/robot_install/templates",
    ),
    (
        ROBOT_RESOURCES / "templates" / "sangamio.init",
        "resources/robot_install/templates",
    ),
    (
        ROBOT_RESOURCES / "templates" / "sangam-discovery.init",
        "resources/robot_install/templates",
    ),
    (
        ROBOT_RESOURCES / "templates" / "adb_shell",
        "resources/robot_install/templates",
    ),
    (
        ROBOT_RESOURCES / "templates" / "wpa_supplicant.conf",
        "resources/robot_install/templates",
    ),
):
    if not source.is_file():
        raise FileNotFoundError(
            f"Required offline robot-install resource is missing: {source}"
        )
    datas.append((str(source), destination))

for source, destination in (
    (
        ROBOT_RESOURCES
        / "manifests"
        / "bundles"
        / "crl200s-armv7-musl.json",
        "resources/robot_install/manifests/bundles",
    ),
    (
        robot_bundle / "sangam-io",
        "resources/robot_install/bundles/crl200s-armv7-musl",
    ),
    (
        robot_bundle / "sangam-discovery",
        "resources/robot_install/bundles/crl200s-armv7-musl",
    ),
):
    if source.is_file():
        datas.append((str(source), destination))

# adb-shell USB support relies on libusb. Bundle its Python packages and the
# platform-specific shared library so the portable app has no runtime download.
for package in ("adb_shell", "usb1", "libusb_package"):
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas.extend(package_datas)
    binaries.extend(package_binaries)
    hiddenimports.extend(package_hiddenimports)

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
