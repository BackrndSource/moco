# Compilar Rust para ARMv7 (musl) con Zig

**Idiomas:** [English](rust-armv7-build.md) · Español · [Italiano](rust-armv7-build.it.md)


Guía rápida para compilar `sangam-io` (u otro proyecto Rust) hacia
`armv7-unknown-linux-musleabihf` usando solo comandos de terminal.

**Qué se instala y para qué:**

| Herramienta | Para qué sirve |
|---|---|
| `rustup` | Instala y gestiona Rust (`rustc` y `cargo`) |
| Target `armv7-unknown-linux-musleabihf` | Permite generar código para ARMv7 Linux |
| `protoc` | Compilador de Protocol Buffers (lo pide el `build.rs` de sangam-io) |
| `zig` | Actúa como linker para enlazar hacia ARM Linux |
| `cargo-zigbuild` | Plugin de cargo que usa Zig como linker |

---

## Windows (PowerShell)

```powershell
# 1. Herramientas de compilación de C++ (necesarias para el toolchain MSVC)
winget install Microsoft.VisualStudio.2022.BuildTools --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"

# 2. Rust (rustup + cargo)
winget install Rustlang.Rustup

# --- CIERRA Y ABRE PowerShell para recargar el PATH ---

# 3. Comprobar Rust y añadir el target ARMv7 musl
rustc --version
cargo --version
rustup target add armv7-unknown-linux-musleabihf

# 4. protoc, Zig y cargo-zigbuild
winget install protobuf
winget install zig.zig
cargo install cargo-zigbuild

# --- CIERRA Y ABRE PowerShell otra vez ---

# 5. Comprobar que todo está instalado
protoc --version
zig version

# 6. Compilar
cd ruta\al\proyecto\sangam-io
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

Los binarios quedan en `target\armv7-unknown-linux-musleabihf\release\`.

---

## Linux (Debian/Ubuntu)

```bash
# 1. Dependencias del sistema
sudo apt update
sudo apt install -y build-essential curl protobuf-compiler python3-pip

# 2. Rust
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source "$HOME/.cargo/env"

# 3. Target ARMv7 musl
rustup target add armv7-unknown-linux-musleabihf

# 4. Zig (vía pip) y cargo-zigbuild
pip3 install --user ziglang        # si falla: pip3 install --break-system-packages ziglang
export PATH="$HOME/.local/bin:$PATH"
cargo install cargo-zigbuild

# 5. Compilar
cd ruta/al/proyecto/sangam-io
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

Otras distros: instala `protobuf` con tu gestor de paquetes
(`dnf install protobuf-compiler`, `pacman -S protobuf`, etc.) y Zig con
`snap install zig --classic --beta` o desde https://ziglang.org/download/.

---

## macOS

```bash
# 1. Homebrew (si no lo tienes)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2. Herramientas de línea de comandos de Apple
xcode-select --install

# 3. Rust
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source "$HOME/.cargo/env"

# 4. Target ARMv7 musl
rustup target add armv7-unknown-linux-musleabihf

# 5. protoc, Zig y cargo-zigbuild
brew install protobuf zig
cargo install cargo-zigbuild

# 6. Compilar
cd ruta/al/proyecto/sangam-io
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

---

## Strip del binario (opcional)

Si el `Cargo.toml` tiene `strip = true` en `[profile.release]`, el binario ya sale
sin símbolos de depuración y este paso no hace falta. Para strippear a mano, usa el
`llvm-objcopy` que incluye Rust (no uses `cargo objcopy` ni `zig objcopy`: el
primero pide el linker gcc y el segundo no soporta `--strip-all` en ARM de 32 bits).

El resultado es `sangam-io-stripped`, junto al binario original.

**Windows (PowerShell):**

```powershell
rustup component add llvm-tools
$bin = "target\armv7-unknown-linux-musleabihf\release\sangam-io"
$o = (Get-ChildItem "$(rustc --print sysroot)\lib\rustlib" -Recurse -Filter llvm-objcopy.exe | Select-Object -First 1).FullName
& $o --strip-all $bin "$bin-stripped"
Get-ChildItem "$bin*" | Select-Object Name, Length
```

**Linux:**

```bash
rustup component add llvm-tools
BIN=target/armv7-unknown-linux-musleabihf/release/sangam-io
OBJCOPY="$(find "$(rustc --print sysroot)/lib/rustlib" -name llvm-objcopy | head -1)"
"$OBJCOPY" --strip-all "$BIN" "$BIN-stripped"
ls -l "$BIN"*
```

Alternativa en Linux con el strip de GNU:

```bash
sudo apt install -y binutils-arm-linux-gnueabihf
arm-linux-gnueabihf-strip -o target/armv7-unknown-linux-musleabihf/release/sangam-io-stripped target/armv7-unknown-linux-musleabihf/release/sangam-io
```

**macOS:**

```bash
rustup component add llvm-tools
BIN=target/armv7-unknown-linux-musleabihf/release/sangam-io
OBJCOPY="$(find "$(rustc --print sysroot)/lib/rustlib" -name llvm-objcopy | head -1)"
"$OBJCOPY" --strip-all "$BIN" "$BIN-stripped"
ls -l "$BIN"*
```

Compara los tamaños que imprime el último comando: si son casi iguales, el binario
ya estaba strippeado y puedes borrar el `-stripped`.

---

## Problemas frecuentes

**`missing manifest in toolchain ...`** (toolchain corrupto):

```powershell
rustup toolchain uninstall stable
rustup toolchain install stable
```

Si falla, borra la carpeta del toolchain (`%USERPROFILE%\.rustup\toolchains\` en
Windows, `~/.rustup/toolchains/` en Linux/Mac) y vuelve a instalar.

**`Could not find protoc`**: instala `protoc` y abre una terminal nueva.
Si sigue fallando, indica la ruta a mano:

```powershell
$env:PROTOC = "C:\ruta\a\protoc.exe"      # Windows
```
```bash
export PROTOC=/ruta/a/protoc              # Linux / macOS
```

**`linker armv7-unknown-linux-musleabihf-gcc not found`**: estás usando
`cargo build`. Usa `cargo zigbuild` en su lugar.

**`zig` no se reconoce**: cierra y abre la terminal para recargar el PATH.

**Aviso `unstable feature ... neon`**: elimina `-C target-feature=+neon` de
`.cargo/config.toml` y conserva `-C target-cpu=cortex-a7`. El target CPU aplica
las características de Cortex-A7 y evita habilitar NEON con un flag que Rust
está retirando.



