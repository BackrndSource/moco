//! Medición monotónica del tiempo transcurrido desde el inicio del servicio.

use std::time::Instant;

/// Reloj de vida del proceso, independiente de ajustes del reloj del sistema.
pub struct ServiceUptime {
    started_at: Instant,
}

impl ServiceUptime {
    /// Crea el reloj una sola vez cuando comienza el servicio.
    pub fn start() -> Self {
        Self {
            started_at: Instant::now(),
        }
    }

    /// Devuelve el tiempo transcurrido redondeado hacia abajo a segundos.
    pub fn elapsed_seconds(&self) -> u64 {
        self.started_at.elapsed().as_secs()
    }
}
