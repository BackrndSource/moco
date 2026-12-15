# Moco

Moco is a desktop application and a set of services for operating supported robot vacuums.

- [MOCO-ui](moco-ui/README.md) discovers robots, displays their status, and provides controls.
- [SangamIO](sangam-io/README.md) runs on the robot and provides network commands and telemetry.
- [Sangam Discovery](sangam-discovery/README.md) answers UDP broadcast discovery requests.
- [Sangam Health](sangam-health/README.md) monitors Wi-Fi association and requests an emergency stop through SangamIO while disconnected.

MOCO-ui sends commands over TCP and receives telemetry over UDP. The computer and robot must be able to communicate on the local network. The default port is 5555 and can be changed in the application.

## Getting started

1. Install and start SangamIO on the robot; see its README for developer build and configuration instructions.
2. Run MOCO-ui on a computer connected to the same network.
3. Discover the robot, add it to **Robots**, and assign the desired controllers.

The robot list and controller assignments are saved locally. On startup, MOCO-ui reconnects to managed robots.

User-facing installation and operation instructions are in the [documentation index](docs/README.md). The component READMEs focus on each project's technical details.

## Safety

Moco sends commands that can move physical hardware. Test in a controlled area, keep the robot's physical emergency stop accessible, and supervise it during operation. The application's emergency-stop command does not replace physical safety measures.

## License

This project is licensed under Apache License 2.0. See [LICENSE](LICENSE).

