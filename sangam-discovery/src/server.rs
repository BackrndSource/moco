//! Recepción de broadcast IPv4 y envío de respuestas UDP unicast.

use crate::broadcast;
use crate::mac_address;
use crate::protocol;
use crate::uptime::ServiceUptime;
use std::io;
use std::mem::{self, size_of};
use std::net::{Ipv4Addr, SocketAddr, SocketAddrV4, UdpSocket};
use std::os::fd::AsRawFd;

const RECEIVE_BUFFER_SIZE: usize = 512;
const CONTROL_BUFFER_WORDS: usize = 32;

/// Socket de descubrimiento dedicado; no participa en el transporte de SangamIO.
pub struct DiscoveryServer {
    socket: UdpSocket,
}

/// Datos de un datagrama junto con la interfaz y dirección de destino observadas.
struct ReceivedDatagram {
    payload: Vec<u8>,
    peer: SocketAddr,
    interface_index: u32,
    destination: Ipv4Addr,
}

impl DiscoveryServer {
    /// Abre el socket y pide al kernel información de destino e interfaz.
    pub fn bind(address: SocketAddrV4) -> io::Result<Self> {
        let socket = UdpSocket::bind(address)?;
        // Linux exige SO_BROADCAST también en sockets que reciben broadcast.
        socket.set_broadcast(true)?;
        enable_packet_info(&socket)?;
        Ok(Self { socket })
    }

    /// Atiende peticiones reconocidas recibidas por broadcast.
    pub fn run(&self, uptime: &ServiceUptime) -> io::Result<()> {
        loop {
            let packet = match receive_datagram(&self.socket) {
                Ok(Some(packet)) => packet,
                Ok(None) => continue,
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                Err(error) => return Err(error),
            };

            if !protocol::is_discovery_request(&packet.payload) {
                continue;
            }

            match broadcast::is_broadcast_destination(packet.interface_index, packet.destination) {
                Ok(true) => {}
                Ok(false) => continue,
                Err(error) => {
                    eprintln!("No se pudo validar el destino broadcast: {error}");
                    continue;
                }
            }

            self.answer(packet, uptime);
        }
    }

    /// Obtiene la MAC de la interfaz receptora y devuelve la respuesta al emisor.
    fn answer(&self, packet: ReceivedDatagram, uptime: &ServiceUptime) {
        let mac = match mac_address::for_interface_index(packet.interface_index) {
            Ok(mac) => mac,
            Err(error) => {
                eprintln!(
                    "No se pudo leer la MAC de la interfaz {}: {error}",
                    packet.interface_index
                );
                return;
            }
        };

        let response = protocol::encode_response(&mac, uptime.elapsed_seconds());
        if let Err(error) = self.socket.send_to(&response, packet.peer) {
            eprintln!("No se pudo responder a {}: {error}", packet.peer);
        }
    }
}

/// Activa `IP_PKTINFO`, necesario para distinguir broadcast de unicast.
fn enable_packet_info(socket: &UdpSocket) -> io::Result<()> {
    let enabled: libc::c_int = 1;
    let result = unsafe {
        libc::setsockopt(
            socket.as_raw_fd(),
            libc::IPPROTO_IP,
            libc::IP_PKTINFO,
            &enabled as *const libc::c_int as *const libc::c_void,
            size_of::<libc::c_int>() as libc::socklen_t,
        )
    };

    if result == -1 {
        Err(io::Error::last_os_error())
    } else {
        Ok(())
    }
}

/// Lee un datagrama y sus metadatos IPv4 sin perder la dirección broadcast.
fn receive_datagram(socket: &UdpSocket) -> io::Result<Option<ReceivedDatagram>> {
    let mut payload = [0_u8; RECEIVE_BUFFER_SIZE];
    let mut peer: libc::sockaddr_in = unsafe { mem::zeroed() };
    // El buffer de control usa palabras para garantizar alineación de cmsghdr.
    let mut control = [0_usize; CONTROL_BUFFER_WORDS];
    let mut vector = libc::iovec {
        iov_base: payload.as_mut_ptr().cast(),
        iov_len: payload.len(),
    };
    let mut message: libc::msghdr = unsafe { mem::zeroed() };
    message.msg_name = (&mut peer as *mut libc::sockaddr_in).cast();
    message.msg_namelen = size_of::<libc::sockaddr_in>() as libc::socklen_t;
    message.msg_iov = &mut vector;
    message.msg_iovlen = 1;
    message.msg_control = control.as_mut_ptr().cast();
    // El tipo de msg_controllen cambia según el ABI (usize en x86_64,
    // u32 en ARM Linux); el buffer fijo cabe en ambos.
    message.msg_controllen = size_of::<[usize; CONTROL_BUFFER_WORDS]>() as _;

    let received = unsafe { libc::recvmsg(socket.as_raw_fd(), &mut message, 0) };
    if received < 0 {
        return Err(io::Error::last_os_error());
    }

    if message.msg_flags & libc::MSG_TRUNC != 0 || peer.sin_family as libc::c_int != libc::AF_INET {
        return Ok(None);
    }

    let packet_info = match find_packet_info(&message) {
        Some(info) if info.ipi_ifindex > 0 => info,
        _ => return Ok(None),
    };

    let peer_address = SocketAddr::V4(SocketAddrV4::new(
        ipv4_from_network_order(peer.sin_addr.s_addr),
        u16::from_be(peer.sin_port),
    ));

    Ok(Some(ReceivedDatagram {
        payload: payload[..received as usize].to_vec(),
        peer: peer_address,
        interface_index: packet_info.ipi_ifindex as u32,
        destination: ipv4_from_network_order(packet_info.ipi_addr.s_addr),
    }))
}

/// Encuentra los metadatos que Linux adjuntó al datagrama IPv4.
fn find_packet_info(message: &libc::msghdr) -> Option<libc::in_pktinfo> {
    let mut header = unsafe { libc::CMSG_FIRSTHDR(message) };
    while !header.is_null() {
        let is_packet_info = unsafe {
            (*header).cmsg_level == libc::IPPROTO_IP
                && (*header).cmsg_type == libc::IP_PKTINFO
                && ((*header).cmsg_len as usize)
                    >= libc::CMSG_LEN(size_of::<libc::in_pktinfo>() as _) as usize
        };
        if is_packet_info {
            let data = unsafe { libc::CMSG_DATA(header).cast::<libc::in_pktinfo>() };
            return Some(unsafe { data.read_unaligned() });
        }
        header = unsafe { libc::CMSG_NXTHDR(message, header) };
    }
    None
}

/// Convierte el entero de `sockaddr_in` a los cuatro octetos IPv4 correctos.
fn ipv4_from_network_order(address: u32) -> Ipv4Addr {
    Ipv4Addr::from(u32::from_be(address))
}
