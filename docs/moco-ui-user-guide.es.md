# Guía de MOCO-ui para usuarios

**Idiomas:** [English](moco-ui-user-guide.md) · Español · [Italiano](moco-ui-user-guide.it.md)


Esta guía explica cómo instalar y usar MOCO-ui para descubrir robots, conectarlos, ver su estado y manejarlos. Para instalar Sangam en el robot, consulta antes [Instalación del robot](robot-installation.md).

## 1. Preparar MOCO-ui

Descarga el paquete de MOCO-ui correspondiente a tu sistema desde [Releases de MOCO](https://github.com/BackrndSource/moco/releases). Extrae el ZIP completo en una carpeta y ejecuta `MocoUI.exe` en Windows o `MocoUI` en macOS/Linux. Mantén juntos los archivos del paquete; no muevas el ejecutable fuera de su carpeta.

Si recibiste MOCO-ui en un soporte físico, puedes ejecutarlo desde ahí o copiar primero la carpeta completa al ordenador. El uso normal de la aplicación no requiere instalar Python, Rust ni Android platform-tools.

El ordenador y el robot deben estar conectados a la misma red local para descubrirse automáticamente. Si el robot todavía no tiene Sangam instalado, sigue la guía de instalación por USB.

## 2. Descubrir un robot

Abre la pestaña **Descubrimiento LAN** y ejecuta la búsqueda. La búsqueda localiza robots que ofrecen los servicios Sangam o SSH en la red. También puedes usar **Descubrimiento Miio** para buscar dispositivos que respondan al protocolo Miio.

Si no aparece el robot:

1. Comprueba que el robot está encendido y conectado al Wi-Fi.
2. Comprueba que el ordenador está en la misma red y no en una red de invitados que aísle los dispositivos.
3. Si acabas de instalar Sangam o cambiar la red Wi-Fi, espera a que el robot termine de conectarse y vuelve a buscar.
4. Comprueba que el firewall del ordenador o del router no bloquea la comunicación local.

Selecciona el resultado encontrado. Usa **Test** para abrir una sesión de prueba o **Añadir al manager** para guardarlo en la lista de robots. Al añadirlo, MOCO-ui intenta conectarse automáticamente.

## 3. Robots administrados

La pestaña **Robots** contiene las tarjetas de los robots guardados. Cada tarjeta muestra el nombre, la dirección IP, el estado de conexión y la telemetría disponible, incluida la batería cuando el robot la comunica.

Puedes cambiar el nombre desde el campo de nombre de la tarjeta y pulsar Enter para confirmar. La dirección IP identifica la conexión y se muestra debajo del nombre. Para quitar un robot del manager, usa la acción de quitar de esa tarjeta y confirma una sola vez.

Un robot nuevo no queda asignado automáticamente a un controlador. Activa en su tarjeta los controladores que quieras usar para ese robot. Si el robot pierde la conexión, MOCO-ui actualiza su estado y deja de mostrar como actualizada la última telemetría recibida.

## 4. Controladores y movimiento

En **Controladores** configura el teclado y los joysticks reconocidos por el sistema. Puedes asignar teclas o botones a las acciones disponibles, ajustar los límites de velocidad y configurar el arranque suave. Para que un controlador mueva un robot administrado, selecciónalo en la tarjeta de ese robot.

La entrada de teclado solo controla mientras la ventana de MOCO-ui está activa. Un joystick puede seguir asociado a robots administrados al cambiar de pestaña. Revisa las asignaciones antes de mover el robot y deja espacio libre alrededor.

La pestaña **Test** permite seleccionar un robot administrado o introducir su dirección IP y puerto para una prueba temporal. Selecciona también el controlador que usarás. Al salir de la pestaña o desconectar, la sesión temporal se cierra; las sesiones del manager siguen perteneciendo a **Robots**.

Usa **Stop** para mantener una orden de parada mientras se pulsa y la parada de emergencia para solicitar la detención inmediata. Mantén el robot supervisado durante las pruebas; la conexión de red puede perderse.

## 5. Información y telemetría

Cuando está conectado, MOCO-ui muestra los datos que proporciona el robot, como batería, sensores, estado de limpieza y lidar según la vista. Si aparece conectado pero no llegan datos, comprueba que SangamIO esté instalado y activo y que el firewall permita tanto la comunicación de comandos como la telemetría UDP.

Una búsqueda puede encontrar un robot aunque la conexión de control no se complete. En ese caso revisa que el puerto de SangamIO configurado en **Configuración** coincida con el del robot y que ambos dispositivos puedan comunicarse directamente en la red.

## 6. Configuración de la aplicación

La pestaña **Configuración** agrupa opciones de conexión, telemetría, descubrimiento y otras preferencias. Los perfiles de movimiento y asignaciones se mantienen en **Controladores**. La opción **Visualización** permite ajustar el tamaño global de fuente; el cambio mantiene las proporciones entre tamaños de texto.

La aplicación guarda robots, controladores y preferencias en el perfil local del usuario. Cerrar MOCO-ui no elimina esa configuración.

## 7. Cambiar las redes Wi-Fi guardadas en el robot

Para administrar las redes Wi-Fi, conecta el robot al ordenador por USB y obtén acceso ADB root desde la pestaña **Instalación**. La gestión se realiza por esa conexión USB; no basta con que el robot esté conectado a la red por Wi-Fi. Cuando MOCO-ui muestre el robot conectado con acceso root, usa la sección de redes Wi-Fi de esa pestaña. Allí aparecen las redes guardadas en `wpa_supplicant.conf`. Para agregar una, indica ESSID, contraseña y prioridad; para quitar una, usa el botón de esa red. Los parámetros técnicos restantes los establece MOCO-ui.

Antes de cambiar la red, confirma que conoces la contraseña y que el robot podrá alcanzar la red nueva. Si el ordenador no está conectado a esa red después del cambio, el robot podría dejar de aparecer en el descubrimiento.

## 8. Instalación, actualizaciones y ayuda

La pestaña **Instalación** sirve para comprobar compatibilidad y administrar por separado los componentes Sangam disponibles en el bundle. Para pasos de conexión USB, root, instalación y reversión, sigue [la guía de instalación del robot](robot-installation.md). Si forzaste el acceso root, vuelve a habilitar `robotManager` desde su fila antes de terminar: es necesario para las funciones base del robot y no debe quedar deshabilitado. Para generar los binarios o instalarlos manualmente, consulta [la guía avanzada](advanced-installation.md).

Si algo falla, conserva el mensaje del registro de MOCO-ui y anota la IP del robot, el sistema operativo y la acción que estabas realizando. No repitas una operación de firmware o root con archivos destinados a otro modelo.



