# SangamIO startup on Tina Linux

**Languages:** English · [Español](sangamio-startup.es.md) · [Italiano](sangamio-startup.it.md)

SangamIO runs as a `procd` service on Tina Linux (OpenWrt). The installed binary is `/usr/sbin/sangamio`, its init script is `/etc/init.d/sangamio`, and configuration is `/etc/sangamio.toml`. The service should be enabled through the init script rather than by manually creating startup links:

```sh
/etc/init.d/sangamio enable
/etc/init.d/sangamio start
/etc/init.d/sangamio status
```

Use the service template supplied in `moco-ui/resources/robot_install/templates/` as the source of truth for installation. Review the configured start/stop priorities and logging before changing the template. Do not start a second SangamIO instance manually while the service is running.

For deployment, configuration, and rollback see the [advanced installation guide](advanced-installation.md).

