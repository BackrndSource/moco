# Manual installation and builds (advanced guide)

**Languages:** English · [Español](advanced-installation.es.md) · [Italiano](advanced-installation.it.md)

Optional SSH maintenance is covered separately in the [Dropbear SSH access guide](optional-ssh-access.md) ([ES](optional-ssh-access.es.md) · [IT](optional-ssh-access.it.md)). SSH is not required by MOCO-ui.

This guide covers firmware/root preparation, local ARMv7 musl builds, and manual deployment when MOCO-ui cannot complete installation. It assumes familiarity with Linux, ADB/USB, networking, Rust, and FEL recovery. For the standard process, see the [user installation guide](robot-installation.md).

## Research and development references

These are technical references, not substitutes for this project's procedures or proof of compatibility. Some older procedures install components MOCO no longer uses; inspect third-party scripts before running them.

- [DustBuilder for Viomi and Mi Robot Vacuum-Mop P](https://dustbuilder.dontvacuum.me/_viomi_v7.html): firmware image generation, including V6 conversion.
- [codetiger/VacuumRobot](https://github.com/codetiger/VacuumRobot/): CRL-200S hardware and protocol research.
- [rumpeltux/viomi-rooting](https://github.com/rumpeltux/viomi-rooting/): historical root automation for V7 and experimental V8; reference only, do not run its script as part of this guide.
- [Rooting the Xiaomi STYJ02YM](https://itooktheredpill.irgendwo.org/2020/rooting-xiaomi-vacuum-robot/): USB port, brief ADB boot window, and `robotManager` persistence background.
- [codetiger/VacuumTiger](https://github.com/codetiger/VacuumTiger): open firmware development including SangamIO, sensors, controllers, and protocol work.

## Scope and compatibility

Installation has only been tested on the Xiaomi Mi Robot Vacuum-Mop P (CRL-200S), with V7, V8, and after downgrading V7/V8 to DustBuilder V6. This does not establish compatibility with other models or variants. MOCO-ui blocks V8 because other processes may interfere with `/dev/ttyS3`; V6 downgrade is recommended. Roborock S5 Max is not in the bundle.

## Firmware, FEL, and root access

Generate the CRL-200S V6 conversion image with [DustBuilder](https://dustbuilder.dontvacuum.me/_viomi_v7.html), use the Allwinner FEL driver and PhoenixSuit on Windows, enter FEL by holding the service button while connecting USB and for a few seconds afterward, then flash the complete image. See the [user installation guide](robot-installation.md) for the full button, port, and flashing procedure.

If V6 already has root ADB, MOCO-ui can check it without changing startup. To force root, the app replaces `/bin/adb_shell` and removes `/etc/rc.d/S90robotManager`. This disables `robotManager` during maintenance. **Re-enable it before returning the robot to service** using its MOCO-ui component row or `/etc/init.d/robotManager enable`; verify it is enabled.

## Build the Rust binaries

Install Rust/Cargo, the `armv7-unknown-linux-musleabihf` target, `cargo-zigbuild`, Zig/Python linker support, and `protoc` as required by the projects. See [ARMv7 musl build instructions](rust-armv7-build.md).

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo install cargo-zigbuild
```

In each project directory (`sangam-discovery`, `sangam-io`, and `sangam-health`), build with:

```sh
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

The binaries are in `target/armv7-unknown-linux-musleabihf/release/`. Strip each ARM binary and verify its architecture before deployment. For MOCO-ui, place them in `moco-ui/resources/robot_install/bundles/crl200s-armv7-musl/` with names `sangam-discovery`, `sangam-io`, and `sangam-health`. The startup templates are under `resources/robot_install/templates/`.

From `moco-ui`, regenerate the local SHA manifest:

```sh
python -c "from pathlib import Path; from core.robot_install.bundle_manifest import generate_manifest; print(generate_manifest(Path('resources/robot_install')))"
```

Keep the manifest with the exact binaries it hashes. Do not edit hashes to conceal a mismatch.

## Manual SSH deployment

Use only with stable root access and the tested CRL-200S variants above. Back up Wi-Fi and local configuration first. Copy the binaries and matching service templates to the paths used by MOCO-ui, set permissions, then use each service's `enable` and `start` commands. Do not run two processes that control `/dev/ttyS3` simultaneously.

SangamIO uses TCP for commands and unicast UDP for telemetry. The Unix socket `/var/run/sangamio-control.sock` is a general local command gateway, not emergency-only.

When installing SangamIO, active AuxCtrl is removed. If `AuxCtrl.bak` does not exist, the original is moved there; an existing backup is preserved. Uninstalling SangamIO restores AuxCtrl from the backup without deleting it.

## Uninstallation and restoration

Stop and disable only the component being removed, then delete its binary/configuration/service files. Restore AuxCtrl from `AuxCtrl.bak` when present and keep the backup. After any installation or removal, verify that `robotManager` is enabled; this service is needed for the robot's built-in functions.


