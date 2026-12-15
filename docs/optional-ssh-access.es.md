# Acceso SSH opcional con Dropbear

**Idiomas:** [English](optional-ssh-access.md) · Español · [Italiano](optional-ssh-access.it.md)

SSH es opcional. MOCO-ui instala y administra Sangam mediante ADB por USB; Dropbear/SSH no es necesario para el uso normal. Esta guía se aplica si Dropbear ya está instalado en el robot o si decides instalarlo por tu cuenta.

## Recuperar o crear una clave SSH

DustBuilder puede incluir un archivo con credenciales o claves SSH al generar la imagen. Guarda ese paquete y la clave privada en un lugar seguro. Configura el cliente SSH para utilizar la clave privada; nunca la subas al robot ni la compartas. El robot solo necesita la **clave pública** correspondiente.

Si no tienes la clave, genera un par dedicado en el ordenador. RSA ofrece amplia compatibilidad con versiones antiguas de Dropbear:

```sh
ssh-keygen -t rsa -b 3072 -f ~/.ssh/moco_robot -C moco-robot
```

Es recomendable proteger la clave con una frase de paso. `moco_robot` es privada; `moco_robot.pub` es la clave pública que se instala en el robot. No copies la clave privada al robot.

## Instalar la clave pública

Usa una sesión root ADB ya disponible por USB o una sesión SSH existente. Comprueba que exista `/etc/dropbear` y añade la clave pública a las claves autorizadas:

```sh
adb push ~/.ssh/moco_robot.pub /tmp/moco_robot.pub
adb shell 'mkdir -p /etc/dropbear; cat /tmp/moco_robot.pub >> /etc/dropbear/authorized_keys; chmod 0600 /etc/dropbear/authorized_keys; rm -f /tmp/moco_robot.pub'
```

Si recuperaste una clave de DustBuilder, sustituye el archivo `.pub`. No sobrescribas `authorized_keys` si contiene claves que todavía necesitas: el comando anterior añade la nueva. Reinicia Dropbear solo si el firmware lo requiere y confirma que existe `/etc/init.d/dropbear` antes de usarlo. Esta guía no instala el binario ni habilita el servicio Dropbear.

## Conectarse

Consulta la IP actual del robot en el router o en MOCO-ui y conecta con la clave privada:

```sh
ssh -i ~/.ssh/moco_robot root@IP_DEL_ROBOT
```

Si se rechazan los algoritmos de clave o intercambio, Dropbear puede ser antiguo. Prueba las opciones heredadas solo para esta conexión; no debilites la configuración SSH global:

```sh
ssh -i ~/.ssh/moco_robot \
  -o KexAlgorithms=+diffie-hellman-group14-sha1 \
  -o HostKeyAlgorithms=+ssh-rsa \
  -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  -o Ciphers=+aes128-ctr \
  -o MACs=+hmac-sha1 \
  root@IP_DEL_ROBOT
```

Añade solo las opciones que requiera el error. Si funciona, guarda el robot en `~/.ssh/config` con un bloque `Host` propio y opciones limitadas a ese host.

## Claves de host y problemas frecuentes

Las claves de host de Dropbear (por ejemplo, `/etc/dropbear/dropbear_rsa_host_key`) identifican al robot ante el cliente SSH. Son distintas del par de claves del cliente. Consérvalas y no copies allí tu clave privada. Si regeneras deliberadamente las claves de host, SSH avisará de que cambió la identidad; verifica el robot antes de eliminar su entrada de `known_hosts`.

Comprueba que Dropbear esté instalado y activo, que el robot tenga una IP accesible y que la red permita el puerto SSH (normalmente TCP 22). Si falla la autenticación, verifica la clave pública autorizada, sus permisos y que el cliente esté usando la clave privada correspondiente.

SSH es una vía opcional de mantenimiento. Para compilar e instalar Sangam, consulta la [guía avanzada](advanced-installation.es.md). Al terminar, deja `robotManager` habilitado; es necesario para las funciones integradas del robot.
