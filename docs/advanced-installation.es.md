# Instalación y compilación manual (usuarios avanzados)

**Idiomas:** [English](advanced-installation.md) · Español · [Italiano](advanced-installation.it.md)

El acceso SSH opcional se explica en la [guía de SSH con Dropbear](optional-ssh-access.es.md) ([EN](optional-ssh-access.md) · [IT](optional-ssh-access.it.md)). MOCO-ui no necesita SSH.


Esta guía cubre la preparación de firmware/root, la compilación local de los bundles ARMv7 musl y la instalación manual cuando MOCO-ui no puede completar el proceso. Está dirigida a personas que conocen Linux, ADB/USB, redes, Rust y recuperación FEL. Para el proceso normal, usa [la guía de usuario](robot-installation.es.md).

## Referencias de investigación y desarrollo

Estas fuentes documentan el firmware, el hardware CRL-200S, el acceso root y el desarrollo de software para estos robots. Son referencias técnicas, no sustituyen los pasos específicos de este proyecto ni garantizan compatibilidad para otros modelos. Algunos procedimientos publicados son antiguos y pueden instalar componentes que MOCO ya no utiliza; no ejecutes scripts de terceros sin revisar sus efectos.

- [DustBuilder para Viomi y Mi Robot Vacuum-Mop P](https://dustbuilder.dontvacuum.me/_viomi_v7.html): generación de imágenes de firmware, incluida la ruta de conversión a V6.
- [codetiger/VacuumRobot](https://github.com/codetiger/VacuumRobot/): investigación y documentación de hardware y protocolos del robot 3irobotix CRL-200S.
- [rumpeltux/viomi-rooting](https://github.com/rumpeltux/viomi-rooting/): automatización histórica del método de acceso root para Viomi V7 y V8 experimental. Úsalo como referencia para entender el proceso; no ejecutes el script como parte de esta guía.
- [Rooting the Xiaomi STYJ02YM (viomi-v7) Vacuum Robot](https://itooktheredpill.irgendwo.org/2020/rooting-xiaomi-vacuum-robot/): explicación técnica del puerto USB, la ventana breve de ADB durante el arranque y el problema de persistencia asociado a `robotManager`.
- [codetiger/VacuumTiger](https://github.com/codetiger/VacuumTiger): implementación de firmware abierto que incluye SangamIO y desarrollo relacionado con sensores, controladores y el protocolo.

## Alcance y compatibilidad

Las pruebas de instalación descritas aquí se realizaron únicamente en el Xiaomi Mi Robot Vacuum-Mop P (CRL-200S): con firmware V7, firmware V8 y después del downgrade a V6 de DustBuilder. Esto no demuestra compatibilidad con otros modelos o variantes. V8 está bloqueado en MOCO-ui por posibles procesos que interfieren con `/dev/ttyS3`; se recomienda hacer downgrade a V6 mediante DustBuilder. Verifica el modelo y los datos del firmware antes de escribir en el robot. El Roborock S5 Max no forma parte del bundle.

## Firmware, FEL y acceso root

1. Genera en [DustBuilder para Viomi V7/V8](https://dustbuilder.dontvacuum.me/_viomi_v7.html) una imagen de conversión a Viomi V6 para CRL-200S. Guarda la imagen y el ZIP de claves generado.
2. Usa PhoenixSuit y el driver FEL de Allwinner para Windows, desde el paquete de soporte o los enlaces indicados en la [guía de usuario](robot-installation.es.md).
3. Entra en FEL manteniendo el botón de servicio mientras conectas el USB y durante unos segundos después. La variante de pulsaciones repetidas solo se usa si ese lote la requiere.
4. Flashea la imagen V6 completa con PhoenixSuit y espera el primer arranque. No uses una imagen de otra plataforma.
5. Si el firmware V6 ya incluye un shell ADB root, MOCO-ui puede comprobarlo sin alterar el arranque. Para forzar root usa la opción correspondiente de la app: copia `/bin/adb_shell`, retira `/etc/rc.d/S90robotManager` y espera a que vuelva a responder ADB con UID 0. Esto deja `robotManager` deshabilitado durante el mantenimiento. **Al terminar, vuelve a habilitarlo** desde la fila `robotManager` de MOCO-ui o ejecuta `/etc/init.d/robotManager enable`; confirma que el servicio queda habilitado antes de devolver el robot a uso normal. No dejes el robot con `robotManager` deshabilitado.

## Compilar los binarios Rust

Requisitos: Rust/Cargo, target `armv7-unknown-linux-musleabihf`, `cargo-zigbuild`, Zig/Python para el linker musl usado por el proyecto y `protoc` para generar las fuentes protobuf. Consulta [rust-armv7-build.md](rust-armv7-build.md) para el toolchain exacto.

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo install cargo-zigbuild
```

Compila los tres binarios para Tina Linux:

```sh
cd sangam-discovery
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

```sh
cd sangam-io
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

```sh
cd sangam-health
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

Los ejecutables de release quedan en `target/armv7-unknown-linux-musleabihf/release/`. Aplica `strip` al binario Linux ARM de cada proyecto después de compilarlo. Confirma su arquitectura (`file`) y no copies ejecutables host por error.

Para empaquetarlos en MOCO-ui, copia únicamente:

```text
moco-ui/resources/robot_install/bundles/crl200s-armv7-musl/sangam-discovery
moco-ui/resources/robot_install/bundles/crl200s-armv7-musl/sangam-io
moco-ui/resources/robot_install/bundles/crl200s-armv7-musl/sangam-health
```

Regenera el manifiesto local con el helper del proyecto:

```sh
cd moco-ui
python -c "from pathlib import Path; from core.robot_install.bundle_manifest import generate_manifest; print(generate_manifest(Path('resources/robot_install')))"
```

Revisa `resources/robot_install/manifests/bundles/crl200s-armv7-musl.json` y conserva los hashes junto con los mismos binarios. No edites ese manifiesto a mano para ocultar una discrepancia. Las plantillas de inicio están en `resources/robot_install/templates/`.

## Instalación manual por SSH

Usa esto solo cuando tengas un shell root estable y hayas confirmado que el robot es el Xiaomi Mi Robot Vacuum-Mop P (CRL-200S) dentro de las variantes probadas indicadas arriba. Primero guarda una copia de la configuración Wi-Fi y cualquier configuración propia. Los comandos presuponen que los binarios y plantillas están en el directorio actual del PC.

### Sangam discovery

```sh
scp sangam-discovery root@ROBOT:/usr/sbin/sangam-discovery
scp sangam-discovery.init root@ROBOT:/etc/init.d/sangam-discovery
ssh root@ROBOT 'chmod 0755 /usr/sbin/sangam-discovery /etc/init.d/sangam-discovery && /etc/init.d/sangam-discovery enable && /etc/init.d/sangam-discovery start'
```

### SangamIO

El proceso de instalación desactiva AuxCtrl para evitar que compita por el puerto del controlador. Si `/usr/sbin/AuxCtrl` existe y no existe el backup, lo mueve a `/usr/sbin/AuxCtrl.bak`; si el backup ya existe, lo conserva y retira el AuxCtrl activo. Al desinstalar, copia el backup de vuelta y mantiene `.bak`.

```sh
ssh root@ROBOT 'if [ -e /usr/sbin/AuxCtrl ] || [ -L /usr/sbin/AuxCtrl ]; then killall -9 AuxCtrl 2>/dev/null || true; if [ ! -e /usr/sbin/AuxCtrl.bak ] && [ ! -L /usr/sbin/AuxCtrl.bak ]; then mv /usr/sbin/AuxCtrl /usr/sbin/AuxCtrl.bak; else rm -f /usr/sbin/AuxCtrl; fi; fi'
scp sangam-io root@ROBOT:/usr/sbin/sangamio
scp sangamio.init root@ROBOT:/etc/init.d/sangamio
scp sangamio.toml root@ROBOT:/etc/sangamio.toml
ssh root@ROBOT 'chmod 0755 /usr/sbin/sangamio /etc/init.d/sangamio && chmod 0644 /etc/sangamio.toml && /etc/init.d/sangamio enable && /etc/init.d/sangamio start'
```

### Sangam Health

```sh
scp sangam-health root@ROBOT:/usr/sbin/sangam-health
scp sangam-health.init root@ROBOT:/etc/init.d/sangam-health
ssh root@ROBOT 'chmod 0755 /usr/sbin/sangam-health /etc/init.d/sangam-health && /etc/init.d/sangam-health enable && /etc/init.d/sangam-health start'
```

Valida cada servicio y sus logs antes de reiniciar:

```sh
ssh root@ROBOT 'ls -l /usr/sbin/sangam-* /usr/sbin/sangamio; /etc/init.d/sangam-discovery enabled; /etc/init.d/sangamio enabled; /etc/init.d/sangam-health enabled'
ssh root@ROBOT 'logread | grep -E "sangam|AuxCtrl" | tail -n 100'
```

No instales dos procesos que controlen simultáneamente `/dev/ttyS3`. SangamIO usa TCP para comandos y UDP unicast para telemetría; el cliente debe registrarse por TCP. El socket Unix `/var/run/sangamio-control.sock` es una pasarela local general, no exclusiva para emergencia.

## Desinstalación y restauración

Detén y deshabilita solo el servicio correspondiente antes de eliminar sus ficheros. Para SangamIO:

```sh
ssh root@ROBOT '/etc/init.d/sangamio stop; /etc/init.d/sangamio disable; rm -f /usr/sbin/sangamio /etc/init.d/sangamio /etc/sangamio.toml'
ssh root@ROBOT 'if [ -f /usr/sbin/AuxCtrl.bak ]; then cp -p /usr/sbin/AuxCtrl.bak /usr/sbin/AuxCtrl; elif [ -L /usr/sbin/AuxCtrl.bak ]; then t=$(readlink /usr/sbin/AuxCtrl.bak); rm -f /usr/sbin/AuxCtrl; ln -s "$t" /usr/sbin/AuxCtrl; fi'
```

La copia `AuxCtrl.bak` se conserva deliberadamente. Para reinstalar, vuelve a seguir el apartado SangamIO; se retirará AuxCtrl activo sin sobrescribir una copia existente.

Al terminar cualquier instalación o desinstalación, verifica que `robotManager` esté habilitado. Si se forzó root y se quitó su entrada de arranque, restáurala con MOCO-ui o con `/etc/init.d/robotManager enable`. Mantener este servicio habilitado es necesario para las funciones base del robot.




