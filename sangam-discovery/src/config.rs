//! Opciones de línea de comandos del servicio.

use std::net::{SocketAddr, SocketAddrV4};

/// Configuración mínima necesaria para escuchar los datagramas.
pub struct Config {
    pub bind_address: SocketAddrV4,
}

/// Lee `--bind` y `--help`; el socket se limita a IPv4 porque el protocolo
/// de descubrimiento utiliza broadcast IPv4.
pub fn parse_args(args: impl IntoIterator<Item = String>) -> Result<Option<Config>, String> {
    let mut args = args.into_iter();
    let mut bind_address = SocketAddrV4::new(std::net::Ipv4Addr::UNSPECIFIED, 5556);

    while let Some(argument) = args.next() {
        match argument.as_str() {
            "--help" | "-h" => return Ok(None),
            "--bind" => {
                let value = args
                    .next()
                    .ok_or_else(|| "falta la dirección después de --bind".to_string())?;
                let address: SocketAddr = value
                    .parse()
                    .map_err(|_| format!("dirección de escucha no válida: {value}"))?;
                bind_address = match address {
                    SocketAddr::V4(address) => address,
                    SocketAddr::V6(_) => {
                        return Err("--bind requiere una dirección IPv4".to_string());
                    }
                };
            }
            other => return Err(format!("opción desconocida: {other}")),
        }
    }

    Ok(Some(Config { bind_address }))
}

/// Texto de ayuda compartido por la salida normal y los errores de argumentos.
pub fn usage() -> &'static str {
    "Uso: sangam-discovery [--bind IPv4:PUERTO]\n\
     Por defecto escucha en 0.0.0.0:5556.\n\
     Petición UDP: SANGAM_DISCOVER"
}
