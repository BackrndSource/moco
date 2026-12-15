# Avvio SangamIO su Tina Linux

**Lingue:** [English](sangamio-startup.md) · [Español](sangamio-startup.es.md) · Italiano

SangamIO viene eseguito come servizio `procd` su Tina Linux (OpenWrt). Il binario è `/usr/sbin/sangamio`, lo script init `/etc/init.d/sangamio` e la configurazione `/etc/sangamio.toml`. Abilita il servizio tramite lo script init, senza creare manualmente link di avvio:

```sh
/etc/init.d/sangamio enable
/etc/init.d/sangamio start
/etc/init.d/sangamio status
```

Usa come riferimento il template in `moco-ui/resources/robot_install/templates/`. Controlla le priorità di avvio/arresto e il logging prima di modificarlo. Non avviare manualmente una seconda istanza mentre il servizio è attivo.

Per installazione, configurazione e ripristino consulta la [guida avanzata](advanced-installation.it.md).

