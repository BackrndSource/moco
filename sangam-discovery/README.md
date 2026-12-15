# sangam-discovery

Standalone UDP broadcast discovery service for robots running SangamIO. SangamIO has no broadcast discovery request, so this service adds a small protocol without changing SangamIO's TCP/UDP transports.

## Protocol

- Listens on `0.0.0.0:5556` by default.
- Accepts only an IPv4 broadcast datagram whose exact payload is `SANGAM_DISCOVER`.
- Replies by unicast to the sender with UTF-8 JSON:

  ```json
  {"mac":"aa:bb:cc:dd:ee:ff","uptime_seconds":42}
  ```

The MAC is for the interface that received the request. `uptime_seconds` is the integer monotonic time since this process started.

## Run

```sh
cargo run --release -- --bind 0.0.0.0:5556
```

Change the port with `--bind IPv4:PORT`. Send to the subnet broadcast address or `255.255.255.255` and listen for the unicast response on the same socket. The host firewall must allow incoming UDP on the service port.

The service uses Linux `IP_PKTINFO` and `/sys/class/net`; it is intended for Linux, including the robot's ARMv7 Linux system.

## Build for ARMv7

The `.cargo/config.toml` mirrors SangamIO's linker and Cortex-A7/NEON options. Build from this directory using the target required by the robot firmware; musl and glibc binaries are not interchangeable.

With a cross-linker installed:

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo build --release --target armv7-unknown-linux-musleabihf
```

For glibc firmware, use `armv7-unknown-linux-gnueabihf`. The matching linker must be on `PATH`. On Windows, macOS, or Linux, Zig can provide the linker; see the [ARMv7 build guide](../docs/rust-armv7-build.md):

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

The binary is at `target/<target>/release/sangam-discovery`. Use the same target as SangamIO when both run on one robot.

## Deploy and enable at startup

The robot does not include `sftp-server`; stream the binary over SSH:

```sh
cat target/armv7-unknown-linux-musleabihf/release/sangam-discovery | ssh root@vacuum "cat > /usr/sbin/sangam-discovery && chmod +x /usr/sbin/sangam-discovery"
ssh root@vacuum "/usr/sbin/sangam-discovery --bind 0.0.0.0:5556"
```

For OpenWrt/procd, copy the service template, set permissions, and use `enable` and `start`:

```sh
cat sangam-discovery.init | ssh root@vacuum "cat > /etc/init.d/sangam-discovery && chmod +x /etc/init.d/sangam-discovery"
ssh root@vacuum '/etc/init.d/sangam-discovery enable && /etc/init.d/sangam-discovery start'
```

The template uses `START=98` and `STOP=11`. Stop any foreground test instance before starting the service. To uninstall, stop and disable the service, then remove its init script and binary. The service stores no separate configuration/state; procd messages go to the firmware's `logd` buffer.

## Test broadcast from the host

On Linux/macOS, with `nc` supporting `-b` and `-q`:

```sh
printf 'SANGAM_DISCOVER' | nc -u -b -n -w 3 -q 3 255.255.255.255 5556
```

On Windows PowerShell, .NET `UdpClient` can send and receive without extra modules:

```powershell
$udp = [System.Net.Sockets.UdpClient]::new()
$udp.EnableBroadcast = $true
$udp.Client.ReceiveTimeout = 3000
$payload = [System.Text.Encoding]::ASCII.GetBytes("SANGAM_DISCOVER")
$target = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::Parse("255.255.255.255"), 5556)
[void]$udp.Send($payload, $payload.Length, $target)
$remote = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::Any, 0)
try {
    $response = $udp.Receive([ref]$remote)
    $data = [System.Text.Encoding]::UTF8.GetString($response) | ConvertFrom-Json
    "IP={0} MAC={1} uptime_seconds={2}" -f $remote.Address, $data.mac, $data.uptime_seconds
} finally {
    $udp.Dispose()
}
```

If global broadcast is blocked, use the subnet broadcast address (for example `192.168.1.255`). The response contains the robot IP and JSON fields `mac` and `uptime_seconds`.
