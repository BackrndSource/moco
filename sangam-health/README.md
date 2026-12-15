# Sangam Health

`sangam-health` runs on the robot and polls the local `wpa_supplicant` control
sockets every 200 ms. If no interface reports `wpa_state=COMPLETED`, it sends
the stop commands over `/var/run/sangamio-control.sock`.

SangamIO accepts the same length-prefixed Protobuf command stream on this local
Unix socket as on TCP. It is a general command gateway, not an emergency-only
endpoint. Sangam Health sends zero linear/angular drive velocity followed by
`drive: Reset` on every disconnected poll. SangamIO processes each command
under its normal driver lock. Health does not stop or restart other services.

SangamIO creates the local socket at mode `0666`, so local processes can use
the gateway without sharing SangamIO's TCP client slot. Clients use the same
command framing and Protobuf schema as the TCP API.

Build the ARMv7 musl executable with the repository's reusable Rust workflow,
selecting `sangam-health`. The Moco UI release bundle includes this executable
and verifies it with the Sangam bundle SHA-256 manifest.

