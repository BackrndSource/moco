# Build Rust for ARMv7 musl with Zig

**Languages:** English · [Español](rust-armv7-build.es.md) · [Italiano](rust-armv7-build.it.md)

This guide builds `sangam-io` and other Rust projects for `armv7-unknown-linux-musleabihf` using terminal tools.

| Tool | Purpose |
|---|---|
| `rustup` | Install and manage Rust (`rustc`, `cargo`) |
| ARMv7 musl target | Cross-compile for ARMv7 Linux |
| `protoc` | Protocol Buffers compiler required by SangamIO's build script |
| Zig | Linker for the ARM Linux target |
| `cargo-zigbuild` | Cargo integration for Zig-based cross-compilation |

Install the target and build helper:

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo install cargo-zigbuild
```

Install `protoc` for your host OS and ensure it is on `PATH`. Install Zig and the Zig Python package as described by the repository's Rust CI/build environment. Then, from a project directory:

```sh
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

The executable is under `target/armv7-unknown-linux-musleabihf/release/`. Apply the project's required `strip` command, then verify the output is a 32-bit ARM Linux musl binary before copying it to the robot. See the [advanced installation guide](advanced-installation.md) for bundle placement and checksums.

