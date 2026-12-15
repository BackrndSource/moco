//! Wi-Fi association watchdog. On every disconnected poll it requests zero
//! velocity followed by SangamIO's existing emergency reset over local IPC.

#[cfg(not(unix))]
compile_error!("sangam-health runs on the robot's Unix/Linux system");

use std::fs;
use std::io::Write;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::net::{UnixDatagram, UnixStream};
use std::path::{Path, PathBuf};
use std::thread;
use std::time::{Duration, Instant};

const WIFI_CONTROL_DIRECTORY: &str = "/etc/wifi/sockets";
const SANGAMIO_SOCKET: &str = "/var/run/sangamio-control.sock";
const POLL_INTERVAL: Duration = Duration::from_millis(200);
const WPA_TIMEOUT: Duration = Duration::from_millis(30);

fn main() {
    env_logger::Builder::from_env(env_logger::Env::default().default_filter_or("info")).init();
    log::info!("Sangam Health Wi-Fi watchdog started");

    let mut previous_wifi_state = None;
    let mut last_request_error = None;

    loop {
        let poll_started = Instant::now();
        let wifi_connected = wifi_is_connected();
        if previous_wifi_state != Some(wifi_connected) {
            if wifi_connected {
                log::info!("Wi-Fi associated");
            } else {
                log::warn!("Wi-Fi disconnected; repeatedly requesting emergency stop");
            }
            previous_wifi_state = Some(wifi_connected);
        }

        if !wifi_connected {
            match send_emergency_sequence() {
                Ok(()) => {
                    if last_request_error.take().is_some() {
                        log::info!("SangamIO local emergency-stop channel recovered");
                    }
                }
                Err(error) => {
                    let now = Instant::now();
                    if last_request_error
                        .is_none_or(|last| now.duration_since(last) >= Duration::from_secs(5))
                    {
                        log::warn!("Emergency-stop request failed; will retry: {error}");
                        last_request_error = Some(now);
                    }
                }
            }
        }

        thread::sleep(POLL_INTERVAL.saturating_sub(poll_started.elapsed()));
    }
}

/// Treat the robot as online only when wpa_supplicant reports COMPLETED.
/// Probe its local control sockets directly; this does not depend on IP routes,
/// a remote host, or the presence of the wpa_cli executable.
fn wifi_is_connected() -> bool {
    let Ok(entries) = fs::read_dir(WIFI_CONTROL_DIRECTORY) else {
        return false;
    };

    let mut sockets = entries
        .filter_map(|entry| entry.ok())
        .filter_map(|entry| {
            entry
                .file_type()
                .ok()
                .filter(|file_type| file_type.is_socket())
                .map(|_| entry.path())
        })
        .collect::<Vec<_>>();
    sockets.sort();

    sockets
        .iter()
        .take(2)
        .filter_map(|path| query_wpa_status(path).ok())
        .any(|status| {
            status
                .lines()
                .any(|line| line.trim() == "wpa_state=COMPLETED")
        })
}

fn query_wpa_status(server_path: &Path) -> std::io::Result<String> {
    let client_path = temporary_socket_path();
    let socket = UnixDatagram::bind(&client_path)?;
    let _cleanup = RemoveSocketOnDrop(client_path);
    socket.set_read_timeout(Some(WPA_TIMEOUT))?;
    socket.connect(server_path)?;
    socket.send(b"STATUS")?;

    let mut response = [0u8; 4096];
    let length = socket.recv(&mut response)?;
    Ok(String::from_utf8_lossy(&response[..length]).into_owned())
}

fn temporary_socket_path() -> PathBuf {
    Path::new("/tmp").join(format!(
        "sh-{}-{}.sock",
        std::process::id(),
        TEMP_SOCKET_SEQUENCE.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
    ))
}

static TEMP_SOCKET_SEQUENCE: std::sync::atomic::AtomicU64 =
    std::sync::atomic::AtomicU64::new(0);

struct RemoveSocketOnDrop(PathBuf);

impl Drop for RemoveSocketOnDrop {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

/// SangamIO holds its driver lock while executing the complete sequence.
fn send_emergency_sequence() -> std::io::Result<()> {
    let mut stream = UnixStream::connect(SANGAMIO_SOCKET)?;
    stream.set_write_timeout(Some(Duration::from_millis(50)))?;
    write_command(&mut stream, drive_zero_command())?;
    write_command(&mut stream, drive_reset_command())
}

fn write_command(stream: &mut UnixStream, command: proto::Command) -> std::io::Result<()> {
    use prost::Message;

    let message = proto::Message {
        topic: "command".to_string(),
        payload: Some(proto::message::Payload::Command(command)),
    };
    let encoded = message.encode_to_vec();
    let length = u32::try_from(encoded.len())
        .map_err(|_| std::io::Error::other("Local SangamIO command is too large"))?;
    stream.write_all(&length.to_be_bytes())?;
    stream.write_all(&encoded)
}

fn drive_zero_command() -> proto::Command {
    use std::collections::HashMap;

    let mut config = HashMap::new();
    config.insert(
        "linear".to_string(),
        proto::SensorValue {
            value: Some(proto::sensor_value::Value::F32Val(0.0)),
        },
    );
    config.insert(
        "angular".to_string(),
        proto::SensorValue {
            value: Some(proto::sensor_value::Value::F32Val(0.0)),
        },
    );
    component_command(proto::component_action::ActionType::Configure, config)
}

fn drive_reset_command() -> proto::Command {
    component_command(proto::component_action::ActionType::Reset, Default::default())
}

fn component_command(
    action_type: proto::component_action::ActionType,
    config: std::collections::HashMap<String, proto::SensorValue>,
) -> proto::Command {
    proto::Command {
        command: Some(proto::command::Command::ComponentControl(
            proto::ComponentControl {
                id: "drive".to_string(),
                action: Some(proto::ComponentAction {
                    r#type: action_type as i32,
                    config,
                }),
            },
        )),
    }
}

mod proto {
    include!(concat!(env!("OUT_DIR"), "/sangamio.rs"));
}
