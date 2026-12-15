# Instalación del robot (guía para usuarios)

**Idiomas:** [English](robot-installation.md) · Español · [Italiano](robot-installation.it.md)


Esta guía se ha probado únicamente con el **Xiaomi Mi Robot Vacuum-Mop P (CRL-200S)** en firmware V7, firmware V8 y con el downgrade de V7/V8 a V6 de DustBuilder. No se debe asumir compatibilidad con otros modelos. La imagen recomendada para la instalación es **Viomi V6 de DustBuilder**, incluida la imagen V6 que convierte firmware V7/V8 a V6. La app MOCO-ui contiene los binarios Sangam compilados; no hace falta Rust ni Internet durante la instalación de componentes.

> Cambiar el firmware puede dejar el robot inoperativo si se interrumpe el flasheo o se usa una imagen incorrecta. Confirma el modelo CRL-200S, usa alimentación estable y no desconectes el cable durante el proceso. Si no tienes experiencia con FEL, pide que te preparen la imagen y el equipo en soporte físico.

## Qué necesitas

- Xiaomi Mi Robot Vacuum-Mop P (CRL-200S) y su batería/cargador.
- PC Windows para PhoenixSuit. PhoenixSuit es una herramienta para Windows.
- Cable USB de datos, no solo de carga. El puerto USB de servicio está debajo de la batería: apaga el robot, retira la tapa del compartimento y la batería para localizarlo. No confundas este conector con el puerto de carga de la base.
- Driver Allwinner USB/FEL y PhoenixSuit.
- Imagen V6 de DustBuilder para el CRL-200S.
- MOCO-ui con el bundle Sangam incluido.

Los ficheros de PhoenixSuit, driver e imagen DustBuilder pueden entregarse en **soporte físico**. Los enlaces siguientes sirven para consultar su origen o descargarlos si no se dispone del soporte:

- [DustBuilder: Viomi V7/V8 y conversión a V6](https://dustbuilder.dontvacuum.me/_viomi_v7.html). Selecciona la imagen de conversión V7/V8 a V6 para CRL-200S; no elijas un firmware de otro robot.
- [Descarga y guía de PhoenixSuit](https://phoenixsuit.net/). Es un archivo independiente, no un sitio oficial de Allwinner.
- [Driver Allwinner USB para PhoenixSuit](https://phoenixsuit.net/drivers/). También es un archivo independiente. Si los enlaces no están disponibles, solicita el paquete verificado a soporte.
- [Referencia del modelo Viomi V6/CRL-200S](https://robotinfo.dev/detail_viomi.vacuum.v6_0.html).

## 1. Generar la imagen V6 en DustBuilder

1. Abre DustBuilder y selecciona el perfil Viomi V7/V8 que permite conversión a V6. Para firmware ya V6, sigue el selector específico V6 si DustBuilder lo ofrece.
2. Confirma que el destino es el robot CRL-200S. No uses paquetes del Roborock S5 Max ni de otro modelo.
3. Genera el firmware V6 de downgrade/conversión. Conserva exactamente el archivo de imagen producido por el builder.
4. Guarda también el ZIP de claves/credenciales que genere DustBuilder. Si el builder ofrece credenciales SSH o claves de root, guárdalas en un lugar seguro y no las compartas públicamente.
5. Si el paquete se generó en otro PC o se entregó en soporte físico, copia la imagen al PC Windows que ejecutará PhoenixSuit. No la renombres ni la descomprimas salvo que las instrucciones del paquete lo indiquen.

## 2. Instalar PhoenixSuit y el driver FEL

1. Descomprime o instala PhoenixSuit desde el paquete entregado/descargado.
2. Instala el driver Allwinner USB incluido en el mismo paquete. En Windows, usa el instalador del driver con permisos de administrador.
3. Abre el Administrador de dispositivos. Cuando el robot esté en FEL, Windows debe mostrar un dispositivo Allwinner/USB FEL (a menudo VID `1F3A`, PID `EFE8`).
4. Si aparece con advertencia, corrige el driver antes de flashear. No cambies drivers de otros dispositivos.
5. Ejecuta PhoenixSuit como administrador y localiza la opción **Firmware**. Selecciona la imagen V6 generada.

Los drivers Allwinner antiguos pueden estar bloqueados por la protección de integridad de memoria de Windows. Si PhoenixSuit no detecta el robot, consulta la guía del paquete o pide ayuda; no instales drivers aleatorios.

## 3. Entrar en modo FEL

El orden importa: el robot debe estar apagado y sin batería conectada. Usa el puerto USB de servicio.

**Método recomendado (mantener botón):**

1. Cierra PhoenixSuit o deja la pantalla de firmware preparada sin iniciar el flasheo.
2. Desconecta USB y batería; espera unos segundos.
3. Mantén pulsado el botón indicado para el modo de servicio/FEL.
4. Sin soltarlo, conecta el cable USB al PC.
5. Mantén pulsado unos segundos después de conectar el USB y suelta.
6. Comprueba en Administrador de dispositivos que aparece el dispositivo FEL. PhoenixSuit debería detectarlo.

**Método alternativo (pulsaciones):** algunos lotes admiten entrar en el modo pulsando repetidamente el botón mientras se conecta el USB. Si no funciona, vuelve al método recomendado: mantener el botón durante la conexión y unos segundos después. No es necesario ni recomendable pulsar frenéticamente.

El puerto que se usa es el conector de servicio que queda debajo de la batería, no el conector de carga de la base. Si la disposición de tu unidad no coincide o no reconoces el botón de servicio, detente y consulta el material de soporte antes de conectar o desmontar nada.

## 4. Flashear el firmware

1. Con FEL detectado, confirma que PhoenixSuit muestra el dispositivo.
2. Selecciona **Firmware Upgrade** o la opción de actualización completa y el archivo V6 de DustBuilder.
3. Acepta el aviso de borrado/reparticionado si corresponde a la imagen. No interrumpas el proceso.
4. Espera a que PhoenixSuit indique que terminó. El primer arranque puede tardar varios minutos.
5. Desconecta el USB solo después de que PhoenixSuit finalice. Vuelve a montar la batería y arranca el robot.
6. Si el robot no arranca, no repitas imágenes al azar. Comprueba el modelo y solicita soporte.

## 5. Instalar Sangam con MOCO-ui

1. Instala y abre MOCO-ui. Usa el paquete portable o el instalador distribuido por el proyecto. El bundle de instalación está integrado en la aplicación.
2. En la pestaña **Instalación**, comprueba que no hay un servidor ADB local activo. Si lo hay, pulsa **Detener servidor ADB local** y desconecta todos los dispositivos ADB indicados.
3. Deja el robot apagado, desconectado del USB y sin batería, según las instrucciones de conexión mostradas en la pestaña.
4. Pulsa **Obtener acceso ADB root** y sigue el estado de la app. MOCO-ui detecta el ADB USB y realiza la preparación root cuando hace falta. No ejecutes comandos ADB desde otra aplicación al mismo tiempo.
5. Revisa modelo, firmware, arquitectura, dispositivos serie y avisos que aparecen en la información del robot. V6, V7 y V8 pueden tener avisos distintos; la autorización de bloqueos está disponible en la sección de instalación. V8 está marcado como bloqueado por posibles interferencias con `/dev/ttyS3`; se recomienda convertirlo a V6 con DustBuilder.
6. Instala los componentes por separado usando sus botones: **Sangam discovery**, **SangamIO** y **Sangam Health**. El orden recomendado es discovery, IO y health. La app incorpora los binarios offline y comprueba su SHA-256. Si falta un hash o no coincide, solo continúa si entiendes el aviso y aceptas expresamente.
7. Durante la instalación de SangamIO, MOCO-ui retira AuxCtrl si está presente. Si ya existe `AuxCtrl.bak`, la conserva; al desinstalar SangamIO se restaura desde esa copia sin eliminarla.
8. Revisa el registro y confirma que cada componente aparece instalado/habilitado. Al acabar, vuelve a la pestaña de descubrimiento y busca en la misma red Wi-Fi que el robot.

**Antes de terminar, deja `robotManager` habilitado.** Es un servicio necesario para el funcionamiento normal del robot. Si marcaste la opción para forzar el acceso root, MOCO-ui deshabilita `robotManager` durante esa preparación; al acabar, usa la fila del componente **robotManager** para habilitarlo de nuevo y comprueba que su estado indique que está habilitado. No dejes el robot con ese servicio deshabilitado.

La pestaña **Wi-Fi** de Instalación permite consultar, agregar y borrar redes guardadas en el robot. Escribe ESSID, contraseña y prioridad; los demás parámetros se mantienen con los valores predeterminados.

## 6. Revertir

En la pestaña **Instalación**, desinstala Sangam Health, Sangam discovery y SangamIO individualmente según lo que quieras retirar. Al desinstalar SangamIO se restaura `AuxCtrl` desde `AuxCtrl.bak` si existe. La copia `.bak` se conserva. La activación/desactivación de `robotManager` se controla desde su propia fila. Aun si retiras los componentes Sangam, deja `robotManager` habilitado para el funcionamiento base del robot.

Para recuperar el firmware original o reparar un arranque fallido, usa el procedimiento de recuperación del fabricante con una imagen válida para CRL-200S; no flashees una imagen V6 de DustBuilder como si fuera el firmware de fábrica.



