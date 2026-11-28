//! Mensajes de petición y respuesta del protocolo de descubrimiento.

/// El servicio ignora cualquier datagrama que no coincida exactamente.
pub const DISCOVERY_REQUEST: &[u8] = b"SANGAM_DISCOVER";

/// Comprueba si el contenido recibido es una petición reconocida.
pub fn is_discovery_request(payload: &[u8]) -> bool {
    payload == DISCOVERY_REQUEST
}

/// Serializa la respuesta JSON. `mac` ya está validada como seis octetos hex.
pub fn encode_response(mac: &str, uptime_seconds: u64) -> Vec<u8> {
    format!("{{\"mac\":\"{mac}\",\"uptime_seconds\":{uptime_seconds}}}").into_bytes()
}
