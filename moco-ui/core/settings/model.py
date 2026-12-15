"""Canonical application settings contract and defaults.

Each setting is declared once, including its default, validation bounds, and
the small amount of metadata needed to present it in the settings page.
"""

from dataclasses import dataclass, field, fields


def _setting(default, *, minimum, maximum, section, label, description,
             step=None, decimals=None, suffix="", editor="numeric"):
    return field(
        default=default,
        metadata={
            "minimum": minimum,
            "maximum": maximum,
            "section": section,
            "label": label,
            "description": description,
            "step": step,
            "decimals": decimals,
            "suffix": suffix,
            "editor": editor,
        },
    )


@dataclass(frozen=True)
class AppSettings:
    application_font_scale: float = _setting(1.3, minimum=0.2, maximum=3.0, section="Visualización", label="Tamaño de fuente", description="Factor global para escalar las fuentes de la aplicación manteniendo la proporción entre tamaños.", step=0.1, decimals=2, suffix="×", editor="slider")
    
    sangamio_port: int = _setting(5555, minimum=1, maximum=65535, section="Conexión", label="Puerto SangamIO", description="Puerto TCP y UDP usado por los robots. Se aplica al iniciar la aplicación.", step=1)
    tcp_connect_timeout: float = _setting(1.5, minimum=0.1, maximum=30.0, section="Conexión", label="Tiempo de conexión TCP", description="Máximo que espera al conectar con un robot.", step=0.1, decimals=2, suffix=" s")
    tcp_retry_interval: float = _setting(1.0, minimum=0.1, maximum=60.0, section="Conexión", label="Reintento de conexión", description="Espera entre intentos de conexión automática.", step=0.1, decimals=1, suffix=" s")
    tcp_keepalive_idle_seconds: float = _setting(1.0, minimum=0.1, maximum=600.0, section="Conexión", label="TCP Keepalive: espera inicial", description="Tiempo sin tráfico antes de que el sistema operativo envíe la primera sonda Keepalive. Windows admite milisegundos; Linux y macOS aplican segundos enteros para esta opción.", step=0.1, decimals=1, suffix=" s")
    tcp_keepalive_interval_seconds: float = _setting(1.0, minimum=0.1, maximum=60.0, section="Conexión", label="TCP Keepalive: intervalo entre sondas", description="Tiempo entre sondas Keepalive sin respuesta. Windows admite milisegundos; Linux y macOS aplican segundos enteros para esta opción.", step=0.1, decimals=1, suffix=" s")
    tcp_keepalive_probe_count: int = _setting(2, minimum=1, maximum=100, section="Conexión", label="TCP Keepalive: sondas fallidas", description="Sondas fallidas antes de que el sistema declare cerrada la conexión TCP.", step=1)
    tcp_socket_check_interval: float = _setting(0.5, minimum=0.05, maximum=30.0, section="Conexión", label="Frecuencia de comprobación del socket TCP", description="Cada cuánto consulta la aplicación el estado local del socket TCP. Las sondas Keepalive las envía el sistema operativo según sus propios ajustes.", step=0.05, decimals=2, suffix=" s")

    telemetry_socket_timeout: float = _setting(0.5, minimum=0.05, maximum=10.0, section="Telemetría", label="Espera UDP", description="Tiempo de espera de lectura del socket de telemetría.", step=0.05, decimals=2, suffix=" s")
    telemetry_missing_timeout: float = _setting(2.0, minimum=0.2, maximum=60.0, section="Telemetría", label="Timeout sin telemetría", description="Tiempo sin paquetes UDP antes de marcar el robot como 'Sin telemetría'.", step=0.1, decimals=1, suffix=" s")
    telemetry_disconnect_delay: float = _setting(1.0, minimum=0.0, maximum=30.0, section="Telemetría", label="Espera antes de cerrar TCP", description="Tiempo adicional en estado 'Sin telemetría' antes de cerrar el socket TCP y permitir que la reconexión automática vuelva a intentarlo.", step=0.1, decimals=1, suffix=" s")
    telemetry_queue_limit: int = _setting(512, minimum=1, maximum=65536, section="Telemetría", label="Datagramas pendientes", description="Máximo de paquetes de telemetría en cola por robot.", step=1)
    telemetry_batch_size: int = _setting(32, minimum=1, maximum=4096, section="Telemetría", label="Paquetes por ciclo", description="Máximo procesado antes de ceder el turno.", step=1)
    telemetry_max_message_bytes: int = _setting(1048576, minimum=1024, maximum=16777216, section="Telemetría", label="Tamaño máximo", description="Descarta mensajes de telemetría mayores que este límite.", step=1024, suffix=" bytes")

    command_tcp_send_timeout: float = _setting(0.5, minimum=0.05, maximum=10.0, section="Comandos", label="Tiempo de envío TCP", description="Máximo que espera una escritura de comando.", step=0.05, decimals=2, suffix=" s")
    command_queue_limit: int = _setting(128, minimum=1, maximum=4096, section="Comandos", label="Comandos pendientes", description="Límite de comandos en espera por robot.", step=1)
    command_max_age: float = _setting(0.25, minimum=0.01, maximum=5.0, section="Comandos", label="Antigüedad máxima del comando", description="Descarta comandos que hayan esperado más tiempo.", step=0.05, decimals=2, suffix=" s")
    command_stop_repeat_interval_ms: int = _setting(200, minimum=20, maximum=2000, section="Comandos", label="Repetición de parada", description="Frecuencia de envío mientras se mantiene pulsado Stop.", step=10, suffix=" ms")

    sangam_discovery_port: int = _setting(5556, minimum=1, maximum=65535, section="Descubrimiento Sangam", label="Puerto broadcast Sangam", description="Puerto UDP del servicio sangam-discovery.", step=1)
    sangam_discovery_timeout: float = _setting(0.3, minimum=0.1, maximum=30.0, section="Descubrimiento Sangam", label="Timeout Sangam", description="Tiempo de espera para recibir respuestas del servicio sangam-discovery.", step=0.1, decimals=1, suffix=" s")
    sangam_auto_discovery_interval: int = _setting(3, minimum=1, maximum=3600, section="Descubrimiento Sangam", label="Intervalo Sangam", description="Frecuencia del broadcast automático.", step=1, suffix=" s")
    sangam_auto_discovery_robots: bool = _setting(False, minimum=0, maximum=1, section="Descubrimiento Sangam", label="Descubrir y añadir robots automáticamente", description="Busca robots Sangam periódicamente y añade los encontrados al manager, incluso al cambiar de pestaña.")

    miio_discovery_port: int = _setting(54321, minimum=1, maximum=65535, section="Descubrimiento Miio", label="Puerto broadcast Miio", description="Puerto UDP donde se envía y reciben respuestas del broadcast Miio.", step=1)
    miio_discovery_timeout: float = _setting(0.6, minimum=0.1, maximum=30.0, section="Descubrimiento Miio", label="Timeout Miio", description="Tiempo de escucha de respuestas tras el broadcast.", step=0.1, decimals=1, suffix=" s")

    lan_scan_timeout: float = _setting(0.6, minimum=0.05, maximum=30.0, section="Descubrimiento LAN", label="Timeout LAN", description="Tiempo máximo de espera por respuesta de cada dirección.", step=0.1, decimals=2, suffix=" s")
    lan_max_hosts: int = _setting(1024, minimum=16, maximum=65536, section="Descubrimiento LAN", label="Máximo de direcciones", description="Límite de direcciones que examina un escaneo.", step=16)
    lan_max_concurrency: int = _setting(256, minimum=1, maximum=4096, section="Descubrimiento LAN", label="Conexiones simultáneas", description="Máximo de comprobaciones de red concurrentes.", step=1)
    lan_probe_interval_ms: float = _setting(2.5, minimum=0.0, maximum=1000.0, section="Descubrimiento LAN", label="Pausa entre comprobaciones", description="Espaciado entre intentos para reducir ráfagas en la red.", step=0.1, decimals=1, suffix=" ms")
    
    joystick_sample_interval_ms: int = _setting(10, minimum=1, maximum=100, section="Controladores", label="Lectura del joystick", description="Frecuencia de lectura de los controles físicos.", step=1, suffix=" ms")
    max_linear_velocity_default: float = _setting(5.0, minimum=0.1, maximum=50.0, section="Controladores", label="Velocidad lineal predeterminada", description="Valor inicial para nuevos controladores. Cada controlador puede tener su propio límite.", step=0.1, decimals=1)
    max_angular_velocity_default: float = _setting(5.0, minimum=0.1, maximum=50.0, section="Controladores", label="Velocidad angular predeterminada", description="Valor inicial para nuevos controladores. Cada controlador puede tener su propio límite.", step=0.1, decimals=1)
    default_speed_percent: int = _setting(50, minimum=1, maximum=100, section="Controladores", label="Velocidad inicial", description="Valor inicial del control de velocidad para cada robot.", step=1, suffix=" %")


SETTING_FIELDS = {item.name: item for item in fields(AppSettings)}
DEFAULT_SETTINGS = AppSettings()
