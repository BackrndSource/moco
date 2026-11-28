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

El resultado queda en dist/<sistema>-<arquitectura>/MocoUI/ y en dist/moco-ui-<sistema>-<arquitectura>.zip. Copia o extrae el directorio completo; las bibliotecas de Qt y SDL2 deben permanecer junto al ejecutable. En Windows se inicia MocoUI.exe; en macOS y Linux, MocoUI.

El workflow de [GitHub Actions](../.github/workflows/moco-ui-build.yml) genera paquetes para Linux x64, Windows x64, Windows x86, macOS Intel y Apple Silicon. Los artefactos se descargan desde la ejecución del workflow. Cada bundle corresponde a la plataforma y arquitectura con las que se compiló.

## Estructura

~~~text
moco-ui/
├── app.py                 # Inicio de la aplicación
├── build.py               # Empaquetado portable con PyInstaller
├── core/
│   ├── controllers/       # Controladores y perfiles de movimiento
│   ├── network/           # Descubrimiento y comunicación SangamIO
│   ├── robots/            # Manager, sesiones y lógica de movimiento
│   ├── settings/          # Configuración general
│   └── persistence/       # Almacenamiento JSON reutilizable
├── proto/                 # Mensajes Protocol Buffers
└── ui/
    ├── tabs/              # Robots, descubrimiento, ajustes y Test
    ├── widgets/           # Tarjetas, controles y vista 3D
    └── theme/             # Colores, estilos y métricas visuales
~~~

El envío de comandos TCP y la recepción y el procesamiento de telemetría UDP están separados. El receptor UDP común asigna cada paquete al robot que lo envió; cada robot conserva su propia conexión TCP, watchdog y estado de movimiento.

## Solución de problemas

- Si un robot no aparece en la búsqueda LAN, confirma que el ordenador está en la subred correcta y que responde el puerto de SangamIO o SSH.
- Si aparece pero no conecta, comprueba que sangam-io se está ejecutando y que el puerto configurado coincide en ambos equipos.
- Si hay conexión TCP pero el estado indica **Sin telemetría**, permite también el tráfico UDP entrante en ese puerto.
- Si el joystick no aparece, comprueba que el sistema operativo lo reconoce y vuelve a abrir **Controladores**.
- Si falla la vista 3D, revisa la compatibilidad de OpenGL del controlador gráfico.