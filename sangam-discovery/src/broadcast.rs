//! Validación de direcciones IPv4 broadcast por interfaz.

use std::io;
use std::net::Ipv4Addr;
use std::ptr;

/// Comprueba el broadcast global o el broadcast dirigido de la interfaz de
/// entrada. Esto evita responder a datagramas unicast o multicast.
pub fn is_broadcast_destination(interface_index: u32, destination: Ipv4Addr) -> io::Result<bool> {
    if destination == Ipv4Addr::BROADCAST {
        return Ok(true);
    }

    let mut interfaces = ptr::null_mut();
    if unsafe { libc::getifaddrs(&mut interfaces) } != 0 {
        return Err(io::Error::last_os_error());
    }

    let result = unsafe { has_directed_broadcast(interfaces, interface_index, destination) };
    unsafe { libc::freeifaddrs(interfaces) };
    Ok(result)
}

/// Busca la dirección broadcast calculada desde la IP y máscara de la interfaz.
/// El llamador libera la lista de `ifaddrs` incluso si encuentra una coincidencia.
unsafe fn has_directed_broadcast(
    mut current: *mut libc::ifaddrs,
    interface_index: u32,
    destination: Ipv4Addr,
) -> bool {
    while !current.is_null() {
        let interface = unsafe { &*current };
        let is_broadcast_capable = interface.ifa_flags & (libc::IFF_BROADCAST as libc::c_uint) != 0;
        let has_ipv4 = !interface.ifa_name.is_null()
            && !interface.ifa_addr.is_null()
            && !interface.ifa_netmask.is_null()
            && unsafe { (*interface.ifa_addr).sa_family as libc::c_int == libc::AF_INET };

        if is_broadcast_capable && has_ipv4 {
            let actual_index = unsafe { libc::if_nametoindex(interface.ifa_name) };
            if actual_index == interface_index {
                let address = unsafe { &*(interface.ifa_addr as *const libc::sockaddr_in) };
                let netmask = unsafe { &*(interface.ifa_netmask as *const libc::sockaddr_in) };
                let address = ipv4_from_network_order(address.sin_addr.s_addr);
                let netmask = ipv4_from_network_order(netmask.sin_addr.s_addr);
                let address_bits = u32::from(address);
                let mask_bits = u32::from(netmask);
                let host_bits = !mask_bits;

                // /31 y /32 no tienen una dirección broadcast dirigida.
                if host_bits >= 3 {
                    let broadcast_bits = (address_bits & mask_bits) | host_bits;
                    if Ipv4Addr::from(broadcast_bits) == destination {
                        return true;
                    }
                }
            }
        }

        current = interface.ifa_next;
    }

    false
}

/// Convierte el entero de `sockaddr_in` a los cuatro octetos IPv4 correctos.
fn ipv4_from_network_order(address: u32) -> Ipv4Addr {
    Ipv4Addr::from(u32::from_be(address))
}
