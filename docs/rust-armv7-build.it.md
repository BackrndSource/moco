# Compilare Rust per ARMv7 musl con Zig

**Lingue:** [English](rust-armv7-build.md) · [Español](rust-armv7-build.es.md) · Italiano

Questa guida compila `sangam-io` e altri progetti Rust per `armv7-unknown-linux-musleabihf` usando il terminale.

| Strumento | Funzione |
|---|---|
| `rustup` | Installa e gestisce Rust (`rustc`, `cargo`) |
| Target ARMv7 musl | Compila per Linux ARMv7 |
| `protoc` | Compilatore Protocol Buffers richiesto dal build script SangamIO |
| Zig | Linker per il target ARM Linux |
| `cargo-zigbuild` | Integrazione Cargo per la compilazione incrociata con Zig |

Installa target e helper:

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo install cargo-zigbuild
```

Installa `protoc` per il sistema host e verifica che sia nel `PATH`. Installa Zig e il pacchetto Python Zig secondo l'ambiente CI/build del progetto. Dalla cartella del progetto esegui:

```sh
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

L'eseguibile si trova in `target/armv7-unknown-linux-musleabihf/release/`. Applica il comando `strip` richiesto dal progetto e verifica che sia un binario ARM Linux musl a 32 bit prima di copiarlo sul robot. Consulta la [guida avanzata](advanced-installation.it.md) per bundle e checksum.

