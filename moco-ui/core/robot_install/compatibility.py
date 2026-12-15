"""Read-only model and firmware checks for the CRL-200S install bundle."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .adb_client import AdbShellClient
from .constants import RobotModel


MODEL_PROBE = r"""
printf 'MOCO_UNAME='; uname -m 2>/dev/null || true
printf 'MOCO_UID='; id -u 2>/dev/null || true
for release_file in /etc/openwrt_release /etc/os-release; do
  if [ -r "$release_file" ]; then
    grep -E '^(DISTRIB_ID|DISTRIB_RELEASE|DISTRIB_REVISION|DISTRIB_TARGET|DISTRIB_DESCRIPTION|ID|VERSION_ID)=' "$release_file" 2>/dev/null
  fi
done
for model_file in /mnt/UDISK/config/device_config.ini /etc/miio/device.conf /etc/miio/device.token; do
  if [ -r "$model_file" ]; then
    grep -iE 'viomi\.vacuum\.|crl[-_ ]?200s|conga[ _-]?3290|proscenic[ _-]?m6' "$model_file" 2>/dev/null
  fi
done
grep -R -I -h -o -E 'viomi\.vacuum\.[A-Za-z0-9._-]+' /etc 2>/dev/null | sort -u | head -n 30
for path in /dev/ttyS3 /dev/ttyS1; do
  if [ -e "$path" ]; then printf 'MOCO_DEVICE_PRESENT=%s\n' "$path"; fi
done
for path in /usr/sbin/AuxCtrl /usr/sbin/AuxCtrl.bak /etc/init.d/robotManager; do
  if [ -e "$path" ] || [ -L "$path" ]; then printf 'MOCO_PATH_PRESENT=%s\n' "$path"; fi
done
""".strip()

_KNOWN_MODELS = (
    (RobotModel.VIOMI_V6, "Viomi V6"),
    (RobotModel.VIOMI_V7, "Viomi V7"),
    (RobotModel.VIOMI_V8, "Viomi V8"),
)


@dataclass(frozen=True)
class CompatibilityReport:
    model_id: str | None
    model_name: str
    architecture: str
    firmware: str
    is_root: bool
    gd32_present: bool
    lidar_present: bool
    auxctrl_present: bool
    auxctrl_backup_present: bool
    robot_manager_present: bool
    compatible: bool
    blockers: tuple[str, ...]
    warnings: tuple[str, ...]
    evidence: tuple[str, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def inspect_robot(client: AdbShellClient) -> CompatibilityReport:
    """Read model, firmware, permissions, and CRL-200S hardware evidence."""
    output, _status = client.run(MODEL_PROBE, check=False)
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    raw = "\n".join(lines)

    architecture_match = re.search(r"^MOCO_UNAME=(.*)$", raw, re.MULTILINE)
    architecture = architecture_match.group(1).strip() if architecture_match else "desconocida"
    uid_match = re.search(r"^MOCO_UID=(.*)$", raw, re.MULTILINE)
    is_root = bool(uid_match and uid_match.group(1).strip() == "0")

    firmware_values = re.findall(
        r"^(?:DISTRIB_ID|DISTRIB_RELEASE|DISTRIB_REVISION|DISTRIB_TARGET|DISTRIB_DESCRIPTION|VERSION_ID)=(.*)$",
        raw,
        re.MULTILINE,
    )
    firmware = "; ".join(value.strip().strip('"').strip("'") for value in firmware_values) or "desconocido"
    model_id = None
    model_name = "Modelo/firmware sin identificar"
    evidence: list[str] = []
    lowered = raw.casefold()
    for identifier, label in _KNOWN_MODELS:
        if identifier in lowered:
            model_id, model_name = identifier, label
            evidence.append(f"Identificador de modelo detectado: {identifier}")
            break
    dustbuilder_v6 = bool(
        re.search(r"^DISTRIB_ID=['\"]?tina\.robotics\.20201125\.083844", raw, re.MULTILINE)
        and re.search(r"^DISTRIB_RELEASE=['\"]?Neptune['\"]?$", raw, re.MULTILINE)
        and re.search(r"^DISTRIB_TARGET=['\"]?astar-parrot/generic['\"]?$", raw, re.MULTILINE)
        and re.search(r"^DISTRIB_DESCRIPTION=.*\b2\.0\.0['\"]?$", raw, re.MULTILINE)
    )
    if model_id is None and dustbuilder_v6:
        model_id = "dustbuilder.v6-downgrade"
        model_name = "V6 DustBuilder (downgrade V7/V8 a V6)"
        evidence.append("Imagen V6 DustBuilder reconocida por su firma TinaLinux 2.0.0")
    # Compare complete paths: substring checks confuse AuxCtrl.bak with AuxCtrl.
    reported_devices = {
        line.partition("=")[2]
        for line in lines
        if line.startswith("MOCO_DEVICE_PRESENT=")
    }
    reported_paths = {
        line.partition("=")[2]
        for line in lines
        if line.startswith("MOCO_PATH_PRESENT=")
    }
    gd32_present = "/dev/ttyS3" in reported_devices
    lidar_present = "/dev/ttyS1" in reported_devices
    auxctrl_present = "/usr/sbin/AuxCtrl" in reported_paths
    auxctrl_backup_present = "/usr/sbin/AuxCtrl.bak" in reported_paths
    robot_manager_present = "/etc/init.d/robotManager" in reported_paths

    if architecture.casefold() in {"armv7l", "armv7", "armv8l"}:
        evidence.append(f"Arquitectura ARM compatible: {architecture}")
    if gd32_present:
        evidence.append("Controlador GD32 encontrado en /dev/ttyS3")
    if lidar_present:
        evidence.append("Lidar encontrado en /dev/ttyS1")
    if is_root:
        evidence.append("La sesión ADB tiene UID 0")

    if robot_manager_present:
        evidence.append("Servicio de inicio /etc/init.d/robotManager encontrado")

    blockers: list[str] = []
    warnings: list[str] = []
    if model_id == "viomi.vacuum.v8":
        blockers.append(
            "Viomi V8 está bloqueado: procesos del firmware pueden interferir con el puerto /dev/ttyS3."
        )
        warnings.append(
            "Se recomienda hacer downgrade a V6 usando el firmware DustBuilder."
        )
    elif model_id not in {
        "viomi.vacuum.v6",
        "viomi.vacuum.v7",
        "dustbuilder.v6-downgrade",
    }:
        blockers.append(
            f"{model_name} no es compatible. Solo se admiten firmware Viomi V6, V7 o la imagen V6 DustBuilder de downgrade."
        )
    if architecture.casefold() not in {"armv7l", "armv7", "armv8l"}:
        blockers.append(f"Arquitectura no admitida por el bundle ARMv7 musl: {architecture}.")
    if not gd32_present or not lidar_present:
        blockers.append("Faltan los dispositivos serie /dev/ttyS3 o /dev/ttyS1 esperados.")
    if not robot_manager_present:
        blockers.append("No se encontró el servicio /etc/init.d/robotManager.")
    if not is_root:
        warnings.append("La sesión ADB aún no es root; completa el paso de acceso root antes de instalar.")
    return CompatibilityReport(
        model_id=model_id,
        model_name=model_name,
        architecture=architecture,
        firmware=firmware,
        is_root=is_root,
        gd32_present=gd32_present,
        lidar_present=lidar_present,
        auxctrl_present=auxctrl_present,
        auxctrl_backup_present=auxctrl_backup_present,
        robot_manager_present=robot_manager_present,
        compatible=not blockers,
        blockers=tuple(blockers),
        warnings=tuple(warnings),
        evidence=tuple(evidence),
    )
