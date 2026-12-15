# Moco UI

Aplicación de escritorio para descubrir robots SangamIO, supervisar su estado y controlarlos desde una misma interfaz. Está escrita en Python y PyQt5. El daemon sangam-io debe estar instalado y ejecutándose en el robot.

## Requisitos

- Python 3.11 o 3.13, versiones usadas por el workflow de compilación.
- Windows, macOS o Linux.
- Conexión de red entre el ordenador y el robot. TCP y UDP deben estar permitidos para el puerto configurado (por defecto, 5555).
- SDL2 y PySDL2 para la entrada de joystick; se instalan con las dependencias del proyecto.

## Ejecutar desde el código fuente

Desde la raíz del repositorio:

~~~bash
cd moco-ui
python -m venv .venv
~~~

Activa el entorno virtual:

~~~powershell
# Windows PowerShell
.venv/Scripts/Activate.ps1
~~~

~~~bash
# macOS o Linux
source .venv/bin/activate
~~~

Instala las dependencias e inicia la aplicación:

~~~bash
python -m pip install -r requirements.txt
python app.py
~~~

Para activar los logs de depuración:

~~~bash
python app.py --verbose
~~~

También se acepta -v en lugar de --verbose.

## Flujo de uso

### Robots y descubrimiento

La pestaña **Robots** es la vista principal para trabajar con dispositivos administrados. Moco UI guarda la IP de cada robot y los controladores asignados. Al añadir un robot, intenta conectarse automáticamente; cada robot tiene su propia sesión y estado. Sus tarjetas muestran la conexión, la batería, los controladores asignados y el control de movimiento.

Las pestañas de descubrimiento ofrecen dos métodos:

- **Buscar robots (LAN)** comprueba la subred IPv4 local buscando el puerto TCP de SangamIO configurado y el puerto SSH 22.
- **Buscar robots (miio)** envía un broadcast UDP y muestra los dispositivos que responden al protocolo Miio. La dirección broadcast se muestra como información.

Las búsquedas pueden iniciarse manualmente o repetirse automáticamente mientras se usa su pestaña. Selecciona un resultado y pulsa **Test** para abrirlo en la pestaña de prueba, o pulsa **Añadir al manager** para guardarlo en la lista de robots e iniciar la conexión automática. Los intervalos de búsqueda y los tiempos de espera se configuran en **Configuración**.

### Controladores

La pestaña **Controladores** permite configurar el teclado del sistema y los joysticks detectados. Las acciones se asignan mediante entradas individuales; varias teclas o botones pueden activar la misma acción. Para cada controlador se pueden definir los límites de velocidad lineal y angular y ajustar el arranque suave de avance/retroceso y giro. El arranque suave admite curvas lineal, exponencial e inversa, y solo afecta a las acciones digitales de dirección, no al joystick.

En **Robots**, activa los controladores que deben manejar cada dispositivo. La entrada de joystick asignada puede seguir controlando robots administrados aunque se cambie de pestaña. La entrada de teclado requiere que la ventana de Moco UI esté activa.

Las entradas de movimiento se priorizan así: **Stop**, botones de dirección y joystick. Stop mantiene el comando de parada mientras se pulsa; la parada de emergencia es independiente.

### Test

La pestaña **Test** sirve para examinar un robot y comprobar sus controles. Puedes seleccionar un robot del manager o introducir una dirección IPv4 y elegir el puerto. El controlador se selecciona por separado. La vista incluye representación 3D, telemetría y controles de movimiento, limpieza, lidar y sistema.

Al probar un robot administrado se utiliza su sesión existente, que sigue perteneciendo a **Robots**. Una dirección que no esté en el manager utiliza una conexión temporal; al desconectar o salir de **Test**, esa sesión temporal se cierra.

### Instalación Sangam por USB

La pestaña **Instalación** comprueba el modelo, la arquitectura ARMv7, los dispositivos serie, los servicios base y el acceso ADB root. Usa `adb-shell` con soporte USB y la biblioteca libusb incluida en el bundle de MOCO-ui; no necesita Android platform-tools ni conexión a Internet. Cada fila muestra el estado detectado y permite instalar o desinstalar un componente por separado.

El bundle offline de instalacion esta en resources/robot_install/. templates/ contiene los servicios de Sangam, la configuracion Wi-Fi y el helper adb_shell. Los builds Sangam son opcionales en el checkout: cuando estan disponibles, MOCO-ui verifica sus SHA-256 con un manifiesto dedicado que contiene unicamente esos hashes. La compatibilidad del robot se evalua en core/robot_install/compatibility.py. Discovery y SangamIO se pueden instalar y desinstalar por separado. Cada servicio se habilita con /etc/init.d/<servicio> enable.

La compatibilidad comprueba el servicio `/etc/init.d/robotManager`. El botón **Obtener acceso ADB root** espera la conexión USB, reemplaza `/bin/adb_shell`, elimina `/etc/rc.d/S90robotManager` y espera a que adb_shell active el acceso root. Si hay bloqueos de compatibilidad, primero muestra la evidencia; tras aceptar el aviso y volver a pulsar el botón, continúa con la preparación. Un servidor ADB local activo bloquea las operaciones con el robot; se puede detener desde la propia pestaña. El botón **Restaurar robotManager** ejecuta `enable` y elimina `/bin/adb_shell`, sin depender de un estado local pendiente. Cada componente mantiene una copia local del estado previo y copias `.bak` cuando corresponda para que su desinstalación individual restaure los archivos modificados. Al instalar SangamIO, MOCO-ui detiene y conserva `AuxCtrl` como `AuxCtrl.bak`; al desinstalar SangamIO restaura AuxCtrl.

Se admiten Viomi V6, Viomi V7 y la imagen V6 de DustBuilder usada para downgradear robots V7/V8. Viomi V8 se detecta, pero la instalacion sigue bloqueada por las interferencias del firmware con /dev/ttyS3; los binarios ARMv7 musl son compatibles, pero el firmware puede impedir el funcionamiento seguro del puerto. Se recomienda hacer downgrade a V6 con DustBuilder. Los demas modelos quedan bloqueados.

La misma pestaña permite consultar y administrar las redes de `/etc/wifi/wpa_supplicant.conf`: se pueden agregar o eliminar ESSID, contraseña y prioridad. `ctrl_interface`, `update_config`, `scan_ssid` y `key_mgmt` se escriben con sus valores fijos. Antes de modificar el archivo se conserva una copia `.bak` junto al original.

En Windows hace falta que el dispositivo tenga un controlador compatible con libusb (WinUSB o libusbK); MOCO-ui incluye la biblioteca de usuario, pero no instala controladores. Al iniciar, la pestaña consulta el servidor ADB local sin abrir la conexión USB al robot. Si el servidor está activo, bloquea todas las operaciones con el robot hasta detenerlo con **Detener servidor ADB local**. Apaga el robot, desconecta el USB y la batería, pulsa **Obtener acceso ADB root** y conecta el cable USB solo cuando la aplicación indique que está esperando. Después de inyectar `adb_shell`, espera a que la aplicación confirme el acceso root. Si `adb.exe` funciona pero MOCO-ui muestra `LIBUSB_ERROR_ACCESS (-3)`, usa el botón de detener el servidor; esto desconecta temporalmente los demás dispositivos ADB del equipo. En Linux puede hacer falta una regla udev que permita abrir el USB. En macOS y Linux no se requiere una instalación separada de libusb en el bundle portable.

### Configuración

La pestaña **Configuración** agrupa parámetros generales en secciones de conexión, comandos, telemetría, descubrimiento LAN y Miio, y controladores. Los perfiles y las curvas de movimiento se editan por controlador en **Controladores**. Las etiquetas de configuración ofrecen información adicional al pasar el puntero sobre ellas. Cada sección permite restaurar sus valores predeterminados.

La configuración general, los perfiles de controladores y la lista de robots se guardan en el directorio de configuración de usuario del sistema operativo, en archivos separados: settings.json, controllers.json y robots.json. No se guardan dentro del bundle portable.

## Crear un bundle portable

PyInstaller genera un directorio completo para el sistema operativo y la arquitectura del equipo de compilación. No es una compilación cruzada: hay que compilar en la plataforma de destino.

Desde moco-ui, instala los requisitos de build y ejecuta:

~~~bash
python -m pip install -r requirements-build.txt
python build.py
~~~

Para probar builds propios, coloca los ejecutables ARMv7 musl que quieras usar en
`resources/robot_install/bundles/crl200s-armv7-musl/`; esos archivos locales
estan ignorados por Git. El empaquetador calcula sus SHA-256 y genera un
manifiesto dedicado en la carpeta temporal del build. Tambien se puede indicar
otro directorio con `python build.py --robot-bundle-dir RUTA`. Al ejecutar desde
el checkout, si el manifiesto dedicado no existe pero hay binarios, MOCO-ui lo
genera al intentar instalar. Si faltan tanto el manifiesto como los binarios,
la instalacion falla con un mensaje indicando donde ponerlos. En una app
empaquetada, un manifiesto ausente se considera un paquete incompleto y no se
genera automaticamente. Si reemplazas un binario mientras ejecutas desde el
checkout, elimina
`resources/robot_install/manifests/bundles/crl200s-armv7-musl.json` para
regenerar sus hashes; `python build.py` siempre los vuelve a calcular en la
carpeta temporal.

El resultado queda en dist/<sistema>-<arquitectura>/MocoUI/ y en dist/moco-ui-<sistema>-<arquitectura>.zip. Copia o extrae el directorio completo; las bibliotecas de Qt y SDL2 deben permanecer junto al ejecutable. En Windows se inicia MocoUI.exe; en macOS y Linux, MocoUI.

El workflow de [GitHub Actions](../.github/workflows/moco-ui-build.yml) genera paquetes para Linux x64, Windows x64, Windows x86, macOS Intel y Apple Silicon. Los artefactos se descargan desde la ejecución del workflow. Cada bundle corresponde a la plataforma y arquitectura con las que se compiló.

## Publicar una versión

Al publicar un tag `vX.Y.Z`, el workflow de [release](../.github/workflows/release.yml)
compila y aplica strip a SangamIO, Discovery y Health para ARMv7 musl. Después incluye
los tres binarios en los paquetes de MOCO-ui y adjunta también cada ejecutable por
separado. Health supervisa la asociación Wi-Fi y solicita la parada de emergencia
a SangamIO por un socket Unix local. La ejecución crea un borrador de GitHub Release con los checksums;
revisa los assets y publícalo desde GitHub.

## Estructura

~~~text
moco-ui/
├── app.py                 # Inicio de la aplicación
├── build.py               # Empaquetado portable con PyInstaller
├── core/
│   ├── controllers/       # Controladores y perfiles de movimiento
│   ├── network/           # Descubrimiento y comunicación SangamIO
│   ├── robots/            # Manager, sesiones y lógica de movimiento
│   ├── robot_install/     # ADB USB, comprobación, instalación offline y reversión
│   ├── settings/          # Configuración general
│   └── persistence/       # Almacenamiento JSON reutilizable
├── resources/
│   └── robot_install/     # Plantillas y recursos locales para la instalacion offline
├── proto/                 # Mensajes Protocol Buffers
└── ui/
    ├── tabs/              # Robots, descubrimiento, instalación, ajustes y Test
    ├── widgets/           # Tarjetas y controles
    └── theme/             # Colores, estilos y métricas visuales
~~~

El envío de comandos TCP y la recepción y el procesamiento de telemetría UDP están separados. El receptor UDP común asigna cada paquete al robot que lo envió; cada robot conserva su propia conexión TCP, watchdog y estado de movimiento.

## Solución de problemas

- Si un robot no aparece en la búsqueda LAN, confirma que el ordenador está en la subred correcta y que responde el puerto de SangamIO o SSH.
- Si aparece pero no conecta, comprueba que sangam-io se está ejecutando y que el puerto configurado coincide en ambos equipos.
- Si hay conexión TCP pero el estado indica **Sin telemetría**, permite también el tráfico UDP entrante en ese puerto.
- Si el joystick no aparece, comprueba que el sistema operativo lo reconoce y vuelve a abrir **Controladores**.
