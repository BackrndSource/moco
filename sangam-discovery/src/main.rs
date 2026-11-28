//! Servicio pequeño de descubrimiento UDP para equipos que ejecutan SangamIO.
//!
//! El servicio no controla el robot ni publica telemetría. Solo acepta la
//! petición de descubrimiento documentada y responde a datagramas broadcast.

#[cfg(not(target_os = "linux"))]
compile_error!("sangam-discovery necesita Linux para identificar la interfaz receptora");

mod broadcast;
mod config;
mod mac_address;
mod protocol;
mod server;
mod uptime;

use config::Config;
use server::DiscoveryServer;
use std::process::ExitCode;
use uptime::ServiceUptime;

fn main() -> ExitCode {
    let config = match config::parse_args(std::env::args().skip(1)) {
        Ok(Some(config)) => config,
        Ok(None) => {
            println!("{}", config::usage());
            return ExitCode::SUCCESS;
        }
        Err(error) => {
            eprintln!("Error: {error}\n\n{}", config::usage());
            return ExitCode::FAILURE;
        }
    };

    if let Err(error) = run(config) {
        eprintln!("El servicio de descubrimiento terminó con un error: {error}");
        return ExitCode::FAILURE;
    }

    ExitCode::SUCCESS
}

/// Construye e inicia el servicio; el reloj empieza al arrancar el proceso.
fn run(config: Config) -> std::io::Result<()> {
    let uptime = ServiceUptime::start();
    let server = DiscoveryServer::bind(config.bind_address)?;

    eprintln!("Escuchando broadcast UDP en {}", config.bind_address);
    server.run(&uptime)
}
