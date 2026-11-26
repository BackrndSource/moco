# Drishti - Robot Diagnostic Tool

PyQt5-based visualization and control client for the CRL-200S robotic vacuum. The application connects to SangamIO for telemetry and commands, provides a robot discovery tab, and lets users configure keyboard and joystick input.

## Installation

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\\Scripts\\activate
pip install -r requirements.txt
```

SDL2 bindings and native libraries are installed with `PySDL2` and `pysdl2-dll`. SDL2 is initialized only for joystick input; the video subsystem is not used. LAN discovery requires `psutil`.

## Usage

Launch Drishti from the application directory. Robots are selected from the discovery tabs when needed:

```bash
python app.py
```

The SangamIO port and raw packet logging can be changed from the command line:

```bash
python app.py --port 5555
```

Options:

| Option | Default | Description |
|--------|---------|-------------|
| `--port` | `5555` | SangamIO TCP registration and command port |
| `--log-raw-packets` | disabled | Log raw GD32 status packets |
| `--verbose` | disabled | Enable debug logging |

The window contains these tabs:

- **Robots** shows devices added from discovery. Double-clicking a discovery card adds it to this list.
- **Test** shows the 3D robot view and hardware controls. Select a robot from the manager or enter any IPv4 address, choose a port (default `5555`), then connect or disconnect with the same button. Leaving the tab disconnects the active robot.
- **Descubrir LAN** scans the local network for SangamIO and SSH ports. Automatic scanning can be enabled or disabled, and the interval is configurable. Discovery does not send robot commands.
- **Descubrir Miio** discovers compatible devices using a Miio UDP broadcast.
- **Controles** configures keyboard and joystick mappings. SDL2 reports joystick additions and removals through events, without a periodic device scan. SDL2 axes are identified by index. Joystick preview is limited to this tab and does not send robot commands. Keyboard input comes from Qt while Drishti is focused and cannot distinguish physical keyboards. Controller configuration is saved in the operating system's application config directory as `controllers.json`.

## Features

### Robot view and controls

- OpenGL 3D wireframe robot model with camera presets.
- Animated wheels, brushes, vacuum fan, and lidar spinner.
- Battery, charging, bumper, and cliff sensor indicators.
- Drive, vacuum, brush, lidar, and emergency stop controls.
- Lidar scan point clouds are ignored; lidar can still be enabled or disabled.

Keyboard shortcuts in the Test tab:

| Key | Action |
|-----|--------|
| `M` | Toggle drive motor |
| `L` | Toggle lidar |
| `V` | Toggle vacuum pump |
| `B` | Toggle main brush |
| `S` | Toggle side brush |
| Arrow keys | Drive and turn |
| `Space` | Emergency stop |
| `Esc` | Quit |

### Controller configuration

Keyboard assignments are shared system-keyboard mappings. Joystick button and hat inputs can be assigned to program actions, with multiple inputs supported for an action. Joystick axes can be assigned or set to **Ninguno**. SDL2 is used only for joystick input and does not initialize video.

## Architecture

```text
drishti/
├── app.py
├── drishti.png
├── requirements.txt
├── proto/
│   └── sangamio_pb2.py
├── core/
│   ├── controllers/
│   ├── robots/
│   ├── network/
│   │   ├── discovery/
│   │   └── sangamio/
│   └── persistence/
└── ui/
    ├── windows/
    ├── input/
    ├── tabs/
    │   ├── test/
    │   └── controller_settings/
    ├── widgets/
    │   ├── cards/
    │   ├── common/
    │   ├── controls/
    │   └── robot_view/
    └── assets/
```

`RobotManager` owns per-robot `RobotSession` objects. Each session composes an independent TCP `CommandSender` with the UDP `TelemetryReceiver` and `TelemetryProcessor`. The receiver routes packets into a bounded queue; decoding and sensor conversion run separately from command delivery. UI widgets are grouped by responsibility and the tabs compose those reusable components. Lidar point clouds are discarded before conversion to application data.

## Troubleshooting

- If no telemetry arrives, verify SangamIO is running and that its TCP/UDP port (5555 by default) is reachable.
- If joystick input is unavailable, check that the controller is connected and SDL2 can access it.
- If the 3D view does not render, check that PyOpenGL and the system OpenGL drivers are installed.
