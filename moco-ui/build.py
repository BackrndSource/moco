"""Build and zip a platform-specific, offline Moco UI bundle."""

import argparse
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from core.robot_install.bundle_manifest import BUNDLE_ID, generate_manifest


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


def build(robot_bundle_dir: Path | None = None):
    platform_tag = _platform_tag()
    platform_output = ROOT / "dist" / platform_tag
    work_dir = ROOT / "build" / platform_tag
    archive_path = ROOT / "dist" / f"{ARCHIVE_PREFIX}-{platform_tag}.zip"
    source_resources = ROOT / "resources" / "robot_install"

    with tempfile.TemporaryDirectory(prefix="moco-robot-resources-") as temporary:
        staged_resources = Path(temporary) / "robot_install"
        shutil.copytree(source_resources, staged_resources)

        if robot_bundle_dir is not None:
            input_bundle = Path(robot_bundle_dir).expanduser().resolve()
            if not input_bundle.is_dir():
                raise FileNotFoundError(f"Robot bundle directory not found: {input_bundle}")
            destination_bundle = staged_resources / "bundles" / BUNDLE_ID
            destination_bundle.mkdir(parents=True, exist_ok=True)
            for binary_name in ("sangam-io", "sangam-discovery", "sangam-health"):
                (destination_bundle / binary_name).unlink(missing_ok=True)
                source_binary = input_bundle / binary_name
                if source_binary.is_file():
                    shutil.copy2(source_binary, destination_bundle / binary_name)

        generate_manifest(staged_resources)

        environment = dict(os.environ)
        environment["MOCO_ROBOT_INSTALL_RESOURCES"] = str(staged_resources)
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
            env=environment,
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--robot-bundle-dir",
        type=Path,
        help=(
            "Directorio opcional con sangam-io, sangam-discovery y/o sangam-health. "
            "Si no se indica, usa los builds locales de resources/robot_install."
        ),
    )
    arguments = parser.parse_args()
    build(arguments.robot_bundle_dir)
