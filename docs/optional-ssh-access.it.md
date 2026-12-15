# Accesso SSH opzionale con Dropbear

**Lingue:** [English](optional-ssh-access.md) · [Español](optional-ssh-access.es.md) · Italiano

SSH è opzionale. MOCO-ui installa e gestisce Sangam tramite ADB via USB; Dropbear/SSH non serve per l'uso normale. Questa guida si applica se Dropbear è già installato oppure se decidi di installarlo autonomamente.

## Recuperare o creare una chiave SSH

DustBuilder può fornire un archivio con credenziali o chiavi SSH quando genera l'immagine. Conserva archivio e chiave privata in un luogo sicuro e configura il client SSH per usare quella chiave. Non caricare né condividere la chiave privata: sul robot va installata solo la relativa **chiave pubblica**.

Se la chiave manca, crea una coppia dedicata sul computer. RSA è ampiamente compatibile con le versioni meno recenti di Dropbear:

```sh
ssh-keygen -t rsa -b 3072 -f ~/.ssh/moco_robot -C moco-robot
```

Imposta una passphrase quando richiesto. `moco_robot` è privata; `moco_robot.pub` è la chiave pubblica da installare. Non copiare la chiave privata sul robot.

## Installare la chiave pubblica

Usa una sessione root ADB USB già attiva o una sessione SSH funzionante. Aggiungi la chiave pubblica alle chiavi autorizzate di Dropbear:

```sh
adb push ~/.ssh/moco_robot.pub /tmp/moco_robot.pub
adb shell 'mkdir -p /etc/dropbear; cat /tmp/moco_robot.pub >> /etc/dropbear/authorized_keys; chmod 0600 /etc/dropbear/authorized_keys; rm -f /tmp/moco_robot.pub'
```

Per una chiave recuperata da DustBuilder, sostituisci il file `.pub`. Non sovrascrivere `authorized_keys` se contiene altre chiavi necessarie: il comando aggiunge la nuova. Riavvia Dropbear solo se richiesto dal firmware e verifica che `/etc/init.d/dropbear` esista prima di usarlo. Questa guida non installa il binario né abilita il servizio Dropbear.

## Connessione

Trova l'IP attuale del robot nel router o in MOCO-ui e connettiti con la chiave privata:

```sh
ssh -i ~/.ssh/moco_robot root@IP_ROBOT
```

Se gli algoritmi vengono rifiutati, Dropbear potrebbe essere datato. Applica le opzioni legacy solo a questa connessione; non indebolire la configurazione SSH globale:

```sh
ssh -i ~/.ssh/moco_robot \
  -o KexAlgorithms=+diffie-hellman-group14-sha1 \
  -o HostKeyAlgorithms=+ssh-rsa \
  -o PubkeyAcceptedAlgorithms=+ssh-rsa \
  -o Ciphers=+aes128-ctr \
  -o MACs=+hmac-sha1 \
  root@IP_ROBOT
```

Aggiungi solo le opzioni richieste dall'errore. Se funziona, configura `~/.ssh/config` con una voce `Host` dedicata e opzioni limitate a quel dispositivo.

## Chiavi host e risoluzione problemi

Le chiavi host Dropbear (ad esempio `/etc/dropbear/dropbear_rsa_host_key`) identificano il robot verso i client SSH e sono diverse dalla coppia del client. Conservale e non copiarvi la chiave privata. Se rigeneri le chiavi host, SSH segnalerà un'identità cambiata: verifica il robot prima di rimuovere la voce da `known_hosts`.

Verifica che Dropbear sia installato e attivo, che il robot abbia un IP raggiungibile e che la rete consenta SSH (normalmente TCP 22). Se l'autenticazione fallisce, controlla la chiave pubblica in `authorized_keys`, i permessi e che il client usi la chiave privata corrispondente.

SSH è un metodo opzionale di manutenzione. Per compilare e installare Sangam, consulta la [guida avanzata](advanced-installation.it.md). Al termine lascia `robotManager` abilitato: serve alle funzioni integrate del robot.
