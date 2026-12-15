//! Local Unix-stream command gateway using the same wire format as TCP.

use crate::core::driver::DeviceDriver;
use crate::core::types::Command;
use crate::error::{Error, Result};
use crate::streaming::wire::{create_serializer, read_framed_command};
use std::fs;
use std::net::Shutdown;
use std::os::unix::fs::{FileTypeExt, PermissionsExt};
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

pub const SOCKET_PATH: &str = "/var/run/sangamio-control.sock";

/// Bind the local command socket before SangamIO starts accepting commands.
pub fn bind() -> Result<UnixListener> {
    let path = Path::new(SOCKET_PATH);
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }

    match fs::symlink_metadata(path) {
        Ok(metadata) if metadata.file_type().is_socket() => fs::remove_file(path)?,
        Ok(_) => {
            return Err(Error::Other(format!(
                "Refusing to replace non-socket local-control path: {}",
                path.display()
            )));
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(Error::Io(error)),
    }

    let listener = UnixListener::bind(path)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o666))?;
    listener.set_nonblocking(true)?;
    Ok(listener)
}

/// Accept local clients without consuming SangamIO's single TCP client slot.
pub fn run(
    listener: UnixListener,
    driver: Arc<Mutex<Box<dyn DeviceDriver>>>,
    running: Arc<AtomicBool>,
) -> Result<()> {
    log::info!("Local command socket listening at {SOCKET_PATH}");

    while running.load(Ordering::Relaxed) {
        match listener.accept() {
            Ok((stream, _)) => {
                let driver = Arc::clone(&driver);
                let running = Arc::clone(&running);
                thread::Builder::new()
                    .name("local-command-client".to_string())
                    .spawn(move || {
                        if let Err(error) = handle_client(stream, driver, running) {
                            log::warn!("Local command client failed: {error}");
                        }
                    })
                    .map_err(|error| {
                        Error::Other(format!("Failed to spawn local client: {error}"))
                    })?;
            }
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                thread::sleep(Duration::from_millis(10));
            }
            Err(error) => return Err(Error::Io(error)),
        }
    }

    let _ = fs::remove_file(SOCKET_PATH);
    Ok(())
}

fn handle_client(
    mut stream: UnixStream,
    driver: Arc<Mutex<Box<dyn DeviceDriver>>>,
    running: Arc<AtomicBool>,
) -> Result<()> {
    stream.set_read_timeout(Some(Duration::from_millis(500)))?;
    let serializer = create_serializer();
    let mut read_buffer = Vec::with_capacity(256);

    while running.load(Ordering::Relaxed) {
        match read_framed_command(&mut stream, &serializer, &mut read_buffer) {
            Ok(Some(command)) => {
                log::debug!("Received local command: {command:?}");
                let result = driver
                    .lock()
                    .map_err(|_| Error::ThreadPanic)?
                    .send_command(command);
                if let Err(error) = result {
                    log::warn!("Local command execution failed: {error}");
                }
            }
            Ok(None) => {}
            Err(Error::Io(error))
                if error.kind() == std::io::ErrorKind::UnexpectedEof
                    || error.kind() == std::io::ErrorKind::ConnectionReset =>
            {
                break;
            }
            Err(error) => return Err(error),
        }
    }

    let _ = stream.shutdown(Shutdown::Both);
    Ok(())
}
