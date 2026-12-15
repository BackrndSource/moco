"""Generate and load SHA-256 metadata for the optional Sangam binaries."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .constants import RobotInstallComponent as Component


BUNDLE_ID = "crl200s-armv7-musl"
BINARY_NAMES = Component.INSTALLABLE


class BundleManifestError(RuntimeError):
    """The local Sangam bundle or its checksum manifest is missing or invalid."""


def manifest_path(resource_root: Path) -> Path:
    return resource_root / "manifests" / "bundles" / f"{BUNDLE_ID}.json"


def generate_manifest(resource_root: Path) -> dict:
    """Hash the binaries currently present and write their dedicated manifest."""
    bundle_directory = resource_root / "bundles" / BUNDLE_ID
    binaries = {}
    for binary_name in BINARY_NAMES:
        binary_path = bundle_directory / binary_name
        if not binary_path.is_file():
            continue
        digest = hashlib.sha256()
        with binary_path.open("rb") as binary_file:
            for block in iter(lambda: binary_file.read(1024 * 1024), b""):
                digest.update(block)
        binaries[binary_name] = digest.hexdigest()

    output_path = manifest_path(resource_root)
    if not binaries:
        output_path.unlink(missing_ok=True)
        return {}

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(binaries, indent=2) + "\n", encoding="utf-8")
    return binaries


def load_manifest(resource_root: Path, *, generate_if_missing: bool) -> dict:
    """Read the bundle manifest, optionally creating it for source checkouts."""
    path = manifest_path(resource_root)
    if not path.is_file():
        if generate_if_missing:
            manifest = generate_manifest(resource_root)
            if manifest:
                return manifest
        else:
            raise BundleManifestError(
                f"El paquete portable esta incompleto: falta el manifiesto "
                f"{path}. Vuelve a compilar la aplicacion."
            )
        raise BundleManifestError(
            f"Bundle manifest {path} is missing, and there are no local binaries "
            "from which to generate it. Add the required Sangam binaries to "
            f"{resource_root / 'bundles' / BUNDLE_ID} and retry."
        )

    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BundleManifestError(
            f"Bundle manifest cannot be read: {path} ({error})"
        ) from error
    if not isinstance(manifest, dict):
        raise BundleManifestError(f"Bundle manifest is invalid: {path}")
    return manifest
