# MOCO-ui

MOCO-ui is a Python/PyQt desktop application for discovering, monitoring, and controlling supported robot vacuums. SangamIO must be installed and running on the robot for network control and telemetry.

## User documentation

See the [MOCO-ui user guide](../docs/moco-ui-user-guide.md) for discovery, managed robots, controllers, Wi-Fi management, and troubleshooting. The [robot installation guide](../docs/robot-installation.md) describes offline component installation over USB.

## Development

Requirements: Python 3.11 or 3.13, Windows/macOS/Linux, and the dependencies listed in `requirements.txt`.

```bash
python -m venv .venv
```

Activate the environment (`.venv/Scripts/Activate.ps1` in Windows PowerShell, or `source .venv/bin/activate` on macOS/Linux), then run:

```bash
python -m pip install -r requirements.txt
python app.py
```

For debug logging, use `python app.py --verbose`. Build portable packages with:

```bash
python -m pip install -r requirements-build.txt
python build.py
```

The build is native to the host operating system and architecture. See the [ARMv7 musl build guide](../docs/rust-armv7-build.md) for robot binaries and the [advanced installation guide](../docs/advanced-installation.md) for bundle manifests and manual deployment.

