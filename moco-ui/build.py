"""Build and zip a platform-specific, offline Moco UI bundle."""

import platform
import struct
import subprocess
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
APPLICATION_NAME = "MocoUI"
ARCHIVE_PREFIX = "moco-ui"


def _platform_tag() -> str:
    system = platform.system().lower()
    if system == "darwin":
        system = "macos"
    machine = platform.machine().lower().replace(" ", "_")
    if system == "windows":
        architecture = "x86" if struct.calcsize("P") == 4 else "x64"
    elif machine in {"x86_64", "amd64"}:
        architecture = "x64"
    elif machine in {"aarch64", "arm64"}:
        architecture = "arm64"
    else:
        architecture = machine
    return f"{system}-{architecture}"


def build():
    platform_tag = _platform_tag()
    platform_output = ROOT / "dist" / platform_tag
    work_dir = ROOT / "build" / platform_tag
    archive_path = ROOT / "dist" / f"{ARCHIVE_PREFIX}-{platform_tag}.zip"

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--distpath",
            str(platform_output),
            "--workpath",
            str(work_dir),
            str(ROOT / "moco-ui.spec"),
        ],
        cwd=ROOT,
        check=True,
    )

    application_dir = platform_output / APPLICATION_NAME
    if not application_dir.is_dir():
        raise FileNotFoundError(f"PyInstaller output not found: {application_dir}")

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in application_dir.rglob("*"):
            if file_path.is_file():
                archive.write(file_path, file_path.relative_to(platform_output))

    print(f"Created {archive_path}")


if __name__ == "__main__":
    build()
