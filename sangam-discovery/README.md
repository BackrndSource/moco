# sangam-discovery

Servicio UDP independiente para descubrir por broadcast un equipo que ejecuta
SangamIO. SangamIO no define actualmente una petición broadcast de descubrimiento:
este programa añade un protocolo pequeño sin modificar su transporte TCP/UDP.

## Protocolo

- Escucha UDP en `0.0.0.0:5556` por defecto.
- Solo acepta el datagrama IPv4 broadcast cuyo contenido exacto sea
  `SANGAM_DISCOVER`.
- Responde por unicast al emisor del broadcast, con JSON UTF-8:

  ```json
  {"mac":"aa:bb:cc:dd:ee:ff","uptime_seconds":42}
  ```

La MAC corresponde a la interfaz que recibió la petición. `uptime_seconds` es
el tiempo monotónico transcurrido desde que arrancó este proceso, en segundos
enteros.

## Ejecución

```sh
cargo run --release -- --bind 0.0.0.0:5556
```

El puerto se puede cambiar con `--bind IPv4:PUERTO`. El cliente debe enviar la
petición a la dirección broadcast de su subred (o a `255.255.255.255`) y
escuchar la respuesta unicast en el mismo socket. El firewall del equipo debe
permitir datagramas UDP entrantes en ese puerto.

Este programa usa `IP_PKTINFO` y `/sys/class/net`, por lo que está destinado a
Linux, incluido el Linux ARMv7 utilizado por el robot.

## Compilación para ARMv7

La configuración de `.cargo/config.toml` replica los linkers y las opciones
Cortex-A7/NEON de `sangam-io`. Compila desde el directorio `sangam-discovery`
y selecciona el target que use el firmware del robot; musl y glibc no son
intercambiables.

### Linux con el cross-linker instalado

Para un sistema con musl:

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo build --release --target armv7-unknown-linux-musleabihf
```

Para un sistema con glibc, como el firmware stock de Roborock S5 Max:

```sh
rustup target add armv7-unknown-linux-gnueabihf
cargo build --release --target armv7-unknown-linux-gnueabihf
```

El linker configurado para el target debe estar disponible en `PATH`:
`armv7-unknown-linux-musleabihf-gcc` para musl o
`arm-linux-gnueabihf-gcc` para glibc. El binario queda en
`target/<target>/release/sangam-discovery`.

### Windows, macOS o Linux usando Zig

Instala `rustup`, el target elegido, Zig y `cargo-zigbuild` como se describe en
la [guía de compilación ARMv7](../docs/compilar-rust-armv7.md). Desde este
directorio, instala el target musl y compila con:

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

Para un firmware glibc:

```sh
rustup target add armv7-unknown-linux-gnueabihf
cargo zigbuild --release --target armv7-unknown-linux-gnueabihf
```

El resultado queda en `target/<target>/release/sangam-discovery`. Usa el mismo
target que SangamIO para instalar ambos binarios en el mismo robot.

## Despliegue en el robot

**SSH**: `root@vacuum`

```bash
# Deploy binary (device lacks sftp-server, use cat over SSH)
cat target/armv7-unknown-linux-musleabihf/release/sangam-discovery | ssh root@vacuum "cat > /usr/sbin/sangam-discovery && chmod +x /usr/sbin/sangam-discovery"

# Run daemon
ssh root@vacuum "/usr/sbin/sangam-discovery --bind 0.0.0.0:5556"
```

### Inicio automático en OpenWrt/procd

Desde la raíz de `sangam-discovery`, copia el script de servicio, aplica
permisos, habilítalo para crear los enlaces de inicio/parada y arráncalo:

```sh
# Deploy script
cat sangam-discovery.init | ssh root@vacuum "cat > /etc/init.d/sangam-discovery && chmod +x /etc/init.d/sangam-discovery"

# Enable and start service
ssh root@vacuum '
/etc/init.d/sangam-discovery enable
/etc/init.d/sangam-discovery start
'
```

El script usa `START=98` y `STOP=11`. Si probaste el binario en primer plano,
detén esa instancia antes de iniciar el servicio.

## Desinstalación del robot

Detén y deshabilita el servicio, y elimina sus enlaces de arranque, script y
binario:

```sh
ssh root@vacuum '
/etc/init.d/sangam-discovery stop
/etc/init.d/sangam-discovery disable
rm -f /etc/rc.d/S98sangam-discovery /etc/rc.d/K11sangam-discovery
rm -f /etc/init.d/sangam-discovery /usr/sbin/sangam-discovery
'
```

El servicio no crea archivos propios de configuración o estado. Los mensajes
de `procd` se guardan en el buffer común de `logd` del firmware.

## Prueba de broadcast desde el host

En Linux/macOS, usa `nc` con soporte para `-b` (broadcast) y `-q` (espera tras
cerrar la entrada estándar):

```sh
printf 'SANGAM_DISCOVER' | nc -u -b -n -w 3 -q 3 255.255.255.255 5556
```

En Windows PowerShell, `UdpClient` de .NET envía la petición y espera hasta 3
segundos sin instalar módulos adicionales:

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

Si la red bloquea el broadcast global, reemplaza `255.255.255.255` por el
broadcast de la subred, por ejemplo `192.168.1.255`. La salida esperada incluye
la IP del robot y un JSON con `mac` y `uptime_seconds`.
