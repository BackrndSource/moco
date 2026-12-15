# Poner SangamIO en el arranque – Viomi V8 (Tina Linux / OpenWrt)

**Idiomas:** [English](sangamio-startup.md) · Español · [Italiano](sangamio-startup.it.md)


Guía para ejecutar `/usr/sbin/sangamio` automáticamente al iniciar el robot, usando **procd** (igual que `adbd` y otros servicios del sistema).

## Resumen rápido

| Dato | Valor |
|---|---|
| Binario | `/usr/sbin/sangamio` |
| Script de servicio | `/etc/init.d/sangamio` |
| Configuración | `/etc/sangamio.toml` |
| Orden de arranque | `START=97` → enlace `S97sangamio` |
| Orden de parada | `STOP=10` → enlace `K10sangamio` |
| Puerto TCP | `5555` |
| Variable de entorno | `RUST_LOG=info` |

## Requisitos previos

- El binario `sangamio` ya copiado en `/usr/sbin/sangamio`.
- El archivo `/etc/sangamio.toml` presente (si falta, el servicio fallará al arrancar).
- Acceso por SSH o ADB como `root`.
- Que ningún otro proceso del firmware original esté usando los puertos serie del GD32 y el LiDAR (ver [Solución de problemas](#solución-de-problemas)).

## Paso 1: Crear el script de servicio

```sh
cat > /etc/init.d/sangamio << 'EOF'
#!/bin/sh /etc/rc.common
# Servicio sangamio

START=97
STOP=10

USE_PROCD=1
PROG=/usr/sbin/sangamio

start_service() {
        procd_open_instance
        procd_set_param command $PROG
        procd_set_param env RUST_LOG=info
        procd_set_param respawn 3600 5 5
        procd_set_param stdout 1
        procd_set_param stderr 1
        procd_close_instance
}
EOF
```

Verifica el contenido:

```sh
cat /etc/init.d/sangamio
```

### Qué hace cada parámetro

- `START=97` / `STOP=10`: posición en el arranque y en la parada.
- `USE_PROCD=1`: el servicio lo gestiona procd (el proceso debe quedar en primer plano, sin daemonizarse).
- `env RUST_LOG=info`: equivale a ejecutar `RUST_LOG=info /usr/sbin/sangamio`.
- `respawn 3600 5 5`: reinicia el proceso si se cae (umbral 3600 s, espera 5 s, máximo 5 reintentos).
- `stdout 1` / `stderr 1`: envía la salida a `logread`.

## Paso 2: Dar permisos de ejecución

```sh
chmod +x /etc/init.d/sangamio
chmod +x /usr/sbin/sangamio
ls -la /etc/init.d/sangamio /usr/sbin/sangamio
```

Ambos deben mostrar `-rwxr-xr-x`.

## Paso 3: Probar sin reiniciar

```sh
/etc/init.d/sangamio start
ps | grep sangamio
logread | tail
```

Para detenerlo:

```sh
/etc/init.d/sangamio stop
```

## Paso 4: Habilitar en el arranque (symlinks)

### Opción A (recomendada)

```sh
/etc/init.d/sangamio enable
```

Crea automáticamente `S97sangamio` y `K10sangamio` en `/etc/rc.d/`.

### Opción B (manual, igual que los demás servicios)

```sh
cd /etc/rc.d
ln -s ../init.d/sangamio S97sangamio
ln -s ../init.d/sangamio K10sangamio
```

## Paso 5: Verificar los enlaces

```sh
ls -la /etc/rc.d | grep sangamio
```

Salida esperada:

```
lrwxrwxrwx 1 root root 19 ... K10sangamio -> ../init.d/sangamio
lrwxrwxrwx 1 root root 19 ... S97sangamio -> ../init.d/sangamio
```

## Paso 6: Probar el arranque real

```sh
reboot
```

Tras reiniciar:

```sh
ps | grep sangamio
netstat -ln | grep 5555
logread | grep sangamio
```

## Notas sobre START y STOP

- **START** puede repetirse con otros servicios. Si hay empate, se ejecutan en orden alfabético del nombre del enlace.
- **STOP** se ejecuta en orden ascendente (K01, K10, K50, K90…). Conviene que sangamio se detenga **antes** que la red (`K90network`), y `STOP=10` cumple eso.
- Con `STOP=10` hay empate con `K10gpio_switch`; por orden alfabético, `gpio_switch` se detiene antes que `sangamio`. Si sangamio controla motores o GPIO y quieres que pare primero, usa `STOP=1` (enlace `K01sangamio`).

## Deshacer / quitar el servicio

```sh
/etc/init.d/sangamio stop
/etc/init.d/sangamio disable
rm /etc/init.d/sangamio
```

(Si lo hiciste a mano: `rm /etc/rc.d/S97sangamio /etc/rc.d/K10sangamio`.)

## Solución de problemas

| Síntoma | Qué revisar |
|---|---|
| No arranca | `logread \| grep sangamio` y comprobar que existe `/etc/sangamio.toml` |
| Error al abrir puertos serie | Otro proceso los usa: `ps \| grep -i robot`; detener o impedir el arranque de `robotManager` u otros del firmware original |
| No escucha en el puerto 5555 | `netstat -ln \| grep 5555`; probar a mano con `RUST_LOG=info /usr/sbin/sangamio` |
| Se reinicia en bucle | Revisar el log; `respawn` limita a 5 reintentos por hora |
| El servicio desaparece tras un update | Una actualización OTA puede restaurar `/etc`; repetir los pasos 1–4 |
| Falla `enable` | Crear los symlinks a mano (Opción B) |

## Referencias

- Repositorio: https://github.com/kaiaai/VacuumTiger (carpeta `sangamio`)
- Ejecución según el README: `RUST_LOG=info /usr/sbin/sangamio`



