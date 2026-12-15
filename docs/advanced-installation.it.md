# Installazione e build manuali (guida avanzata)

**Lingue:** [English](advanced-installation.md) · [Español](advanced-installation.es.md) · Italiano

L'accesso SSH opzionale è descritto nella [guida SSH con Dropbear](optional-ssh-access.it.md) ([EN](optional-ssh-access.md) · [ES](optional-ssh-access.es.md)). MOCO-ui non richiede SSH.

Questa guida tratta firmware/root, compilazione locale ARMv7 musl e installazione manuale quando MOCO-ui non riesce. Presuppone conoscenze di Linux, ADB/USB, reti, Rust e FEL. Per la procedura standard, consulta la [guida utente](robot-installation.it.md).

## Riferimenti di ricerca e sviluppo

Queste fonti sono riferimenti tecnici, non sostituiscono le procedure del progetto né dimostrano compatibilità. Alcune procedure datate installano componenti non più usati da MOCO: controlla gli script esterni prima di eseguirli.

- [DustBuilder per Viomi e Mi Robot Vacuum-Mop P](https://dustbuilder.dontvacuum.me/_viomi_v7.html): generazione firmware, inclusa conversione V6.
- [codetiger/VacuumRobot](https://github.com/codetiger/VacuumRobot/): ricerca su hardware e protocolli CRL-200S.
- [rumpeltux/viomi-rooting](https://github.com/rumpeltux/viomi-rooting/): automazione root storica per V7 e V8 sperimentale; consultazione, non eseguire lo script in questa procedura.
- [Rooting dello Xiaomi STYJ02YM](https://itooktheredpill.irgendwo.org/2020/rooting-xiaomi-vacuum-robot/): porta USB, breve finestra ADB all'avvio e persistenza di `robotManager`.
- [codetiger/VacuumTiger](https://github.com/codetiger/VacuumTiger): sviluppo firmware aperto con SangamIO, sensori, controller e protocollo.

## Ambito e compatibilità

I test sono stati eseguiti solo sullo Xiaomi Mi Robot Vacuum-Mop P (CRL-200S), con V7, V8 e dopo il downgrade a V6 DustBuilder. Non è provata la compatibilità con altri modelli o varianti. MOCO-ui blocca V8 per possibili interferenze con `/dev/ttyS3`; si consiglia il downgrade a V6. Roborock S5 Max non è incluso nel bundle.

## Firmware, FEL e root

Genera con [DustBuilder](https://dustbuilder.dontvacuum.me/_viomi_v7.html) l'immagine di conversione V6 per CRL-200S, usa driver Allwinner FEL e PhoenixSuit su Windows, quindi entra in FEL tenendo premuto il pulsante di servizio mentre colleghi USB e per alcuni secondi dopo. Per la procedura completa, consulta la [guida utente](robot-installation.it.md).

Se V6 include già ADB root, MOCO-ui può verificarlo senza cambiare l'avvio. Per forzare root, l'app sostituisce `/bin/adb_shell` e rimuove `/etc/rc.d/S90robotManager`, disabilitando `robotManager` durante la manutenzione. **Riabilitalo prima di restituire il robot all'uso**, dalla riga del componente o con `/etc/init.d/robotManager enable`, e verifica che sia abilitato.

## Compilare i binari Rust

Installa Rust/Cargo, target `armv7-unknown-linux-musleabihf`, `cargo-zigbuild`, supporto linker Zig/Python e `protoc` secondo necessità. Consulta le [istruzioni ARMv7 musl](rust-armv7-build.md).

```sh
rustup target add armv7-unknown-linux-musleabihf
cargo install cargo-zigbuild
```

In ciascuna cartella (`sangam-discovery`, `sangam-io`, `sangam-health`) esegui:

```sh
cargo zigbuild --release --target armv7-unknown-linux-musleabihf
```

I binari sono in `target/armv7-unknown-linux-musleabihf/release/`. Applica `strip` a ciascun binario ARM e verifica l'architettura. Per MOCO-ui copiali in `moco-ui/resources/robot_install/bundles/crl200s-armv7-musl/` con i nomi `sangam-discovery`, `sangam-io` e `sangam-health`. I template di avvio sono in `resources/robot_install/templates/`.

Da `moco-ui`, rigenera il manifest SHA locale:

```sh
python -c "from pathlib import Path; from core.robot_install.bundle_manifest import generate_manifest; print(generate_manifest(Path('resources/robot_install')))"
```

Mantieni il manifest insieme ai binari esatti corrispondenti; non modificare gli hash per nascondere una discrepanza.

## Installazione manuale via SSH

Usala solo con root stabile e sulle varianti CRL-200S testate. Fai prima il backup di Wi-Fi e configurazioni locali. Copia binari e template di servizio nei percorsi usati da MOCO-ui, imposta i permessi e usa `enable` e `start` per ogni servizio. Non avviare contemporaneamente due processi che controllano `/dev/ttyS3`.

SangamIO usa TCP per i comandi e UDP unicast per la telemetria. Il socket Unix `/var/run/sangamio-control.sock` è un gateway locale generale, non solo per emergenze.

Durante l'installazione SangamIO rimuove AuxCtrl attivo. Se manca `AuxCtrl.bak`, sposta lì l'originale; conserva un backup già esistente. Disinstallando SangamIO, ripristina AuxCtrl dal backup senza cancellarlo.

## Disinstallazione e ripristino

Arresta e disabilita solo il componente da rimuovere, quindi elimina i suoi file binari/configurazione/servizio. Ripristina AuxCtrl da `AuxCtrl.bak` se presente e conserva il backup. Dopo qualsiasi installazione o rimozione, verifica che `robotManager` sia abilitato: serve alle funzioni base del robot.


