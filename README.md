# Moco

Moco reúne una interfaz de escritorio para operar robots y el servicio que se ejecuta en el robot. Son componentes separados:

- [moco-ui](moco-ui/README.md) es la aplicación de escritorio para descubrir robots, ver su estado y controlarlos.
- [sangam-io](sangam-io/README.md) es el daemon Rust que se ejecuta en el robot y ofrece telemetría y comandos a través de la red.
- [sangam-discovery](sangam-discovery/README.md) es un servicio Rust independiente que responde a descubrimiento UDP broadcast con la MAC y el tiempo activo del proceso.
- [sangam-health](sangam-health/README.md) vigila la asociación Wi-Fi y solicita a SangamIO la parada de emergencia mientras no haya conexión.

Moco UI envía comandos por TCP y recibe telemetría por UDP. Ambos componentes deben poder comunicarse por la red local. El puerto predeterminado es 5555 y puede configurarse desde la aplicación.

## Puesta en marcha

1. Instala y ejecuta sangam-io en el robot; consulta su README para compilarlo y configurarlo.
2. Ejecuta Moco UI en un ordenador conectado a la misma red.
3. Busca el robot en las pestañas de descubrimiento, añádelo a Robots y asígnale los controladores que quieras usar.

La lista de robots y sus controladores asignados se guardan para la siguiente ejecución. Al iniciar, Moco UI vuelve a intentar la conexión con los robots administrados.

Consulta la [guía de instalación y uso de Moco UI](moco-ui/README.md) para los detalles de ejecución, control, configuración y empaquetado.

Para instrucciones orientadas a usuarios, consulta el [índice de guías de robots y MOCO-ui](docs/README.md), con procedimientos de instalación por USB, uso de la aplicación y compilación o instalación manual avanzada.

## Seguridad

Moco envía comandos que pueden mover hardware físico. Prueba en un espacio controlado, mantén accesible la parada de emergencia física del dispositivo y supervisa el robot durante su uso. La parada de emergencia de la interfaz no sustituye las medidas físicas de seguridad.

## Licencia

Este proyecto está publicado bajo Apache License 2.0. Consulta [LICENSE](LICENSE).
