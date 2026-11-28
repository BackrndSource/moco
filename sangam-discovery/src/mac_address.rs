//! Lectura de la dirección MAC de la interfaz que recibió un broadcast.

use std::ffi::CStr;
use std::fs;
use std::io;
use std::os::raw::c_char;
use std::path::Path;

/// Resuelve el índice de interfaz del kernel y lee su dirección MAC desde sysfs.
pub fn for_interface_index(index: u32) -> io::Result<String> {
    if index == 0 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "el kernel no indicó una interfaz de red",
        ));
    }

    let mut name_buffer = [0 as c_char; libc::IF_NAMESIZE];
    let name_pointer = unsafe { libc::if_indextoname(index, name_buffer.as_mut_ptr()) };
    if name_pointer.is_null() {
        return Err(io::Error::last_os_error());
    }

    // El nombre proviene del kernel; se valida para impedir que se use como
    // una ruta fuera de /sys/class/net.
    let name = unsafe { CStr::from_ptr(name_pointer) }
        .to_str()
        .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "nombre de interfaz no UTF-8"))?;
    if name.is_empty() || name == "." || name == ".." || name.contains('/') || name.contains('\\') {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "nombre de interfaz no válido",
        ));
    }

    let path = Path::new("/sys/class/net").join(name).join("address");
    let address = fs::read_to_string(path)?;
    let address = address.trim().to_ascii_lowercase();
    if !is_valid_mac(&address) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "la interfaz devolvió una dirección MAC no válida",
        ));
    }

    Ok(address)
}

/// Comprueba el formato `01:23:45:67:89:ab` antes de incluirlo en la respuesta.
fn is_valid_mac(address: &str) -> bool {
    let octets: Vec<&str> = address.split(':').collect();
    octets.len() == 6
        && octets
            .iter()
            .all(|octet| octet.len() == 2 && octet.bytes().all(|byte| byte.is_ascii_hexdigit()))
}
