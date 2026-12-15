# MOCO-ui user guide

**Languages:** English · [Español](moco-ui-user-guide.es.md) · [Italiano](moco-ui-user-guide.it.md)

This guide covers discovering robots, connecting, viewing status, and operating them. For installing Sangam on the robot, see [Robot installation](robot-installation.md).

## 1. Set up MOCO-ui

Download the package for your operating system from [MOCO Releases](https://github.com/BackrndSource/moco/releases). Extract the complete ZIP folder and run `MocoUI.exe` on Windows or `MocoUI` on macOS/Linux. Keep the package files together. Normal use does not require Python, Rust, or Android platform-tools.

The computer and robot should be on the same local network for automatic discovery. Install Sangam first if it is not already on the robot.

## 2. Discover a robot

In **LAN Discovery**, start a search for robots offering Sangam or SSH services on the local network. **Miio Discovery** searches for devices that respond to the Miio protocol.

If the robot is not listed, check that it is powered on and connected to Wi-Fi, that the computer is on the same non-isolated network, and that the firewall allows local communication. After installing Sangam or changing Wi-Fi, wait for the robot to reconnect and search again.

Select a result and choose **Test** for a test session or **Add to manager** to save it and start an automatic connection.

## 3. Managed robots

The **Robots** tab shows saved robot cards with name, IP address, connection state, and available telemetry such as battery level. Edit a card's name in its name field and press Enter. New robots are not assigned a controller automatically; select the controllers you want on each card. When a robot disconnects, MOCO-ui updates its state and clears stale telemetry.

## 4. Controllers and movement

Configure keyboard and detected joysticks in **Controllers**. Assign keys or buttons, set speed limits, and tune soft start. Select a controller on a robot card to use it with that robot. Keyboard input works while the MOCO-ui window is active; a joystick can remain assigned while you switch tabs.

The **Test** tab can use a managed robot or a temporary IP/port connection. Choose a controller separately. Temporary sessions close when leaving Test or disconnecting. Use Stop or emergency stop as appropriate and supervise movement in a clear area; network communication can be lost.

## 5. Status and telemetry

MOCO-ui displays data supplied by the robot, including battery, sensors, cleaning state, and lidar where available. If connected but telemetry is missing, check that SangamIO is running and that the firewall allows command traffic and incoming UDP telemetry. Discovery may find a robot even when the control connection fails; verify the configured SangamIO port and local network access.

## 6. Application settings

**Settings** contains connection, telemetry, discovery, and general preferences. Controller profiles and mappings are under **Controllers**. **Visualization** adjusts the global font scale while preserving relative text sizes. Robot lists, controller profiles, and preferences are saved in the user's local application profile.

## 7. Change the robot's saved Wi-Fi networks

Connect the robot to the computer by USB and obtain ADB root access from **Installation**. Wi-Fi management uses this USB connection; the robot being connected over Wi-Fi is not enough. Once MOCO-ui reports root access, use the Wi-Fi section to view `wpa_supplicant.conf`, add a network with SSID/password/priority, or remove an entry. Other parameters are fixed by MOCO-ui. Confirm the new network credentials before changing them, or the robot may disappear from discovery.

## 8. Installation and help

Use **Installation** to check compatibility and manage each bundled Sangam component separately. For USB/root setup and rollback, see [Robot installation](robot-installation.md). If root was forced, re-enable `robotManager` from its component row before finishing; it is required for the robot's built-in functions. For manual builds and deployment, see the [advanced guide](advanced-installation.md).

If something fails, keep the MOCO-ui log message and note the robot IP, operating system, and action. Never use firmware intended for a different model.


