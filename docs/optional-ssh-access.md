# Optional SSH access with Dropbear

**Languages:** English · [Español](optional-ssh-access.es.md) · [Italiano](optional-ssh-access.it.md)

SSH is optional. MOCO-ui installs and manages Sangam over USB ADB; Dropbear/SSH is not required for normal operation. This guide applies only if Dropbear is already installed on the robot or you deliberately install it yourself.

## Find or create an SSH key

DustBuilder may provide an archive with credentials or SSH keys when generating the robot image. Keep the archive and private key in a secure place. Configure your SSH client to use the private key from that archive; never upload or share it. The robot needs only the matching **public** key.

If the key is missing, create a dedicated key pair on the computer. RSA is broadly compatible with older Dropbear releases:

```sh
ssh-keygen -t rsa -b 3072 -f ~/.ssh/moco_robot -C moco-robot
```

Set a passphrase when prompted. Keep `moco_robot` private; `moco_robot.pub` is the public key to install. Do not copy the private key to the robot.

## Install the public key

Use an existing root ADB shell over USB or an already working SSH session. Ensure `/etc/dropbear` exists, then append the public key to Dropbear's authorized keys. From a Unix-like host:

```sh
adb push ~/.ssh/moco_robot.pub /tmp/moco_robot.pub
adb shell 'mkdir -p /etc/dropbear; cat /tmp/moco_robot.pub >> /etc/dropbear/authorized_keys; chmod 0600 /etc/dropbear/authorized_keys; rm -f /tmp/moco_robot.pub'
```

If using a key extracted from DustBuilder, substitute its `.pub` file. Do not overwrite `authorized_keys` if it already contains keys you need; append the new public key as shown. If Dropbear is already running, restart it only if required by that firmware. Confirm `/etc/init.d/dropbear` exists before using it. This guide does not install Dropbear binaries or enable its service.

## Connect

Find the robot's current IP in the router or MOCO-ui. Connect using the private key:

```sh
ssh -i ~/.ssh/moco_robot root@ROBOT_IP
```

If the host-key or key-exchange algorithms are rejected, the robot may have an older Dropbear version. Apply legacy options to this connection only; do not weaken the global SSH client configuration:

```sh
ssh -i ~/.ssh/moco_robot \
  -o KexAlgorithms=+diffie-hellman-group14-sha1 \
  -o HostKeyAlgorithms=+ssh-rsa \
  -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  -o Ciphers=+aes128-ctr \
  -o MACs=+hmac-sha1 \
  root@ROBOT_IP
```

Only add an option that the SSH error specifically requires. If the connection works, you can store the host and key in `~/.ssh/config` with a dedicated `Host` entry and the same per-host options.

## Host keys and troubleshooting

The robot's Dropbear host keys (for example, `/etc/dropbear/dropbear_rsa_host_key`) identify the robot to SSH clients. They are different from your client key pair. Keep them in place; do not copy your private client key into this directory. If you deliberately regenerate host keys, SSH clients will warn that the host identity changed. Verify the robot identity before removing an old `known_hosts` entry.

Check that Dropbear is installed, its service is running, the robot has a reachable IP, and the network permits the configured SSH port (normally TCP 22). If public-key authentication fails, verify that the correct public key is in `/etc/dropbear/authorized_keys`, permissions are restrictive, and the SSH client is using the matching private key.

SSH is an optional maintenance path. Return to the [advanced installation guide](advanced-installation.md) for Sangam builds and deployment. Keep `robotManager` enabled when finished; it is required for the robot's built-in functions.
