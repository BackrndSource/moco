//! TCP command receiver for client control
//!
//! This module handles incoming commands from connected clients over TCP.
//! Commands include robot motion control, actuator control, and component
//! enable/disable operations.
//!
//! # Purpose
//!
//! TCP is used for commands (not UDP) because:
//!
//! - **Reliability**: Commands must not be lost (e.g., "stop motors")
//! - **Ordering**: Commands must execute in sequence
//! - **Acknowledgment**: Sender knows the command was received
//! - **State sync**: TCP connection state tracks client presence
//!
//! # Wire Format
//!
//! Commands use length-prefixed Protobuf encoding:
//!
//! ```text
//! ┌──────────────────┬─────────────────────┐
//! │ Length (4 bytes) │ Protobuf Command    │
//! │ Big-endian u32   │ (variable size)     │
//! └──────────────────┴─────────────────────┘
//! ```
//!
//! # Command Types
//!
//! | Command | Description |
//! |---------|-------------|
//! | `ComponentControl::drive` | Set linear/angular velocity |
//! | `ComponentControl::lidar` | Enable/disable lidar motor |
//! | `ComponentControl::vacuum` | Control vacuum motor speed |
//! | `ComponentControl::main_brush` | Control main brush speed |
//! | `ComponentControl::side_brush` | Control side brush speed |
//! | `ComponentControl::water_pump` | Control water pump speed |
//! | `ComponentControl::led` | Set LED state |
//! | `Shutdown` | Graceful daemon shutdown |
//!
//! # Connection Lifecycle
//!
//! ```text
//! 1. Client connects to TCP port 5555
//! 2. Server spawns TcpReceiver thread for this client
//! 3. Client IP is registered for UDP streaming
//! 4. Receiver loop processes commands until disconnect
//! 5. On disconnect, UDP registration is cleared
//! ```
//!
//! # Safety Features
//!
//! - **Read timeout**: 500ms timeout allows periodic shutdown flag checks
//! - **Buffer limit**: Commands > 1MB are rejected (DoS protection)
//! - **Graceful shutdown**: Handles both global and per-connection flags

use crate::core::driver::DeviceDriver;
use crate::core::types::{Command, ComponentAction, SensorValue};
use crate::error::{Error, Result};
use crate::streaming::wire::{Serializer, read_framed_command};
use std::net::TcpStream;
use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

/// Enable short TCP keepalive probes so a silent Wi-Fi loss eventually closes
/// the stale connection and releases the single-client registration slot.
fn enable_tcp_keepalive(stream: &TcpStream) -> std::io::Result<()> {
    use std::os::fd::AsRawFd;

    let descriptor = stream.as_raw_fd();
    let enabled: libc::c_int = 1;
    // Use the Linux minimums practical for this safety-sensitive connection:
    // probe after 1s idle and declare it dead after the first missed probe.
    let idle_seconds: libc::c_int = 1;
    let interval_seconds: libc::c_int = 1;
    let probe_count: libc::c_int = 1;

    let options = [
        (libc::SOL_SOCKET, libc::SO_KEEPALIVE, &enabled),
        (libc::IPPROTO_TCP, libc::TCP_KEEPIDLE, &idle_seconds),
        (libc::IPPROTO_TCP, libc::TCP_KEEPINTVL, &interval_seconds),
        (libc::IPPROTO_TCP, libc::TCP_KEEPCNT, &probe_count),
    ];
    for (level, option, value) in options {
        let result = unsafe {
            libc::setsockopt(
                descriptor,
                level,
                option,
                (value as *const libc::c_int).cast(),
                std::mem::size_of::<libc::c_int>() as libc::socklen_t,
            )
        };
        if result != 0 {
            return Err(std::io::Error::last_os_error());
        }
    }
    Ok(())
}

/// TCP receiver that handles commands from connected client
pub struct TcpReceiver {
    serializer: Serializer,
    driver: Arc<Mutex<Box<dyn DeviceDriver>>>,
    /// Global running flag (daemon shutdown)
    running: Arc<AtomicBool>,
    /// Per-connection alive flag (connection health)
    conn_alive: Arc<AtomicBool>,
    /// Reusable buffer for reading command payloads (avoids allocation per command)
    read_buffer: Vec<u8>,
}

/// Initial capacity for command read buffer (typical command size)
const INITIAL_BUFFER_CAPACITY: usize = 256;

impl TcpReceiver {
    /// Create a new TCP receiver
    pub fn new(
        serializer: Serializer,
        driver: Arc<Mutex<Box<dyn DeviceDriver>>>,
        running: Arc<AtomicBool>,
        conn_alive: Arc<AtomicBool>,
    ) -> Self {
        Self {
            serializer,
            driver,
            running,
            conn_alive,
            // Pre-allocate buffer to avoid allocation on first command
            read_buffer: Vec::with_capacity(INITIAL_BUFFER_CAPACITY),
        }
    }

    /// Run the receiver loop for a connected client
    pub fn run(&mut self, mut stream: TcpStream) -> Result<()> {
        log::info!("TCP receiver started for client: {:?}", stream.peer_addr());

        if let Err(error) = enable_tcp_keepalive(&stream) {
            log::warn!("Failed to enable TCP keepalive: {error}");
        }

        // Set read timeout so we can check shutdown flag
        if let Err(e) = stream.set_read_timeout(Some(Duration::from_millis(500))) {
            log::warn!("Failed to set read timeout: {}", e);
        }

        log::debug!("Entering receiver loop");

        loop {
            // Check both global running flag and per-connection alive flag
            if !self.running.load(Ordering::Relaxed) {
                log::debug!("Running flag cleared, exiting");
                break;
            }
            if !self.conn_alive.load(Ordering::Relaxed) {
                log::debug!("Connection alive flag cleared, exiting");
                break;
            }

            match self.read_command(&mut stream) {
                Ok(Some(cmd)) => {
                    log::debug!("Received command: {:?}", cmd);
                    if let Err(e) = self.handle_command(cmd) {
                        log::warn!("Failed to handle command: {}", e);
                    }
                }
                Ok(None) => {
                    // Idle reads are normal. A keepalive timeout is reported
                    // through SO_ERROR, which read_framed_command treats as an
                    // ordinary timeout unless checked here.
                    match stream.take_error() {
                        Ok(Some(error)) => {
                            log::warn!("TCP client connection failed: {error}");
                            self.send_emergency_stop();
                            return Err(Error::Io(error));
                        }
                        Ok(None) => {}
                        Err(error) => log::warn!("Failed to inspect TCP socket error: {error}"),
                    }
                }
                Err(e) => {
                    // Signal connection is dead and shutdown socket
                    self.conn_alive.store(false, Ordering::Relaxed);
                    let _ = stream.shutdown(std::net::Shutdown::Both);
                    self.send_emergency_stop();

                    // Check if it's a connection closed error
                    if let Error::Io(ref io_err) = e
                        && (io_err.kind() == std::io::ErrorKind::UnexpectedEof
                            || io_err.kind() == std::io::ErrorKind::ConnectionReset)
                    {
                        log::info!("Client disconnected");
                        return Ok(());
                    }
                    log::warn!("Failed to read message: {}", e);
                    return Err(e);
                }
            }
        }

        // Clean shutdown: signal connection dead and close socket
        self.conn_alive.store(false, Ordering::Relaxed);
        let _ = stream.shutdown(std::net::Shutdown::Both);

        log::info!("TCP receiver stopped");
        Ok(())
    }

    /// Read a command from the client
    ///
    /// Uses a reusable internal buffer to avoid allocation per command.
    fn read_command(&mut self, stream: &mut TcpStream) -> Result<Option<Command>> {
        read_framed_command(stream, &self.serializer, &mut self.read_buffer)
    }

    /// Handle a command
    fn handle_command(&self, cmd: Command) -> Result<()> {
        log::trace!("Executing command: {:?}", cmd);
        let mut driver = self.driver.lock().map_err(|_| Error::ThreadPanic)?;
        let result = driver.send_command(cmd);
        if result.is_err() {
            log::warn!("Command execution failed: {:?}", result);
        }
        result
    }

    fn send_emergency_stop(&self) {
        let Ok(mut driver) = self.driver.lock() else {
            log::error!("Could not lock driver to stop after TCP disconnect");
            return;
        };

        let mut zero_velocity = HashMap::new();
        zero_velocity.insert("linear".to_string(), SensorValue::F32(0.0));
        zero_velocity.insert("angular".to_string(), SensorValue::F32(0.0));
        let stop_command = Command::ComponentControl {
            id: "drive".to_string(),
            action: ComponentAction::Configure {
                config: zero_velocity,
            },
        };
        if let Err(error) = driver.send_command(stop_command) {
            log::error!("Failed to send zero velocity after TCP disconnect: {error}");
        }

        let emergency_command = Command::ComponentControl {
            id: "drive".to_string(),
            action: ComponentAction::Reset { config: None },
        };
        if let Err(error) = driver.send_command(emergency_command) {
            log::error!("Failed to send emergency stop after TCP disconnect: {error}");
        } else {
            log::warn!("Emergency stop sent after TCP client disconnect");
        }
    }
}
