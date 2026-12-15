# Guida utente di MOCO-ui

**Lingue:** [English](moco-ui-user-guide.md) · [Español](moco-ui-user-guide.es.md) · Italiano

Questa guida spiega come trovare i robot, collegarsi, consultarne lo stato e controllarli. Per installare Sangam sul robot, consulta la [guida di installazione](robot-installation.it.md).

## 1. Preparare MOCO-ui

Scarica il pacchetto per il tuo sistema dalle [release di MOCO](https://github.com/BackrndSource/moco/releases). Estrai tutto lo ZIP ed esegui `MocoUI.exe` su Windows oppure `MocoUI` su macOS/Linux. Mantieni insieme i file del pacchetto. Per l'uso normale non servono Python, Rust né Android platform-tools.

Per la ricerca automatica, computer e robot devono essere sulla stessa rete locale. Se Sangam non è installato, segui prima la guida di installazione.

## 2. Trovare un robot

In **Scoperta LAN**, avvia la ricerca dei robot che offrono i servizi Sangam o SSH sulla rete locale. **Scoperta Miio** cerca i dispositivi che rispondono al protocollo Miio.

Se il robot non appare, verifica che sia acceso e collegato al Wi-Fi, che il computer sia sulla stessa rete (non isolata) e che il firewall consenta la comunicazione locale. Dopo l'installazione di Sangam o una modifica Wi-Fi, attendi la riconnessione e ripeti la ricerca.

Seleziona un risultato e scegli **Test** per una sessione di prova oppure **Aggiungi al manager** per salvarlo e avviare la connessione automatica.

## 3. Robot gestiti

La scheda **Robots** mostra le schede dei robot salvati: nome, IP, connessione e telemetria disponibile, come la batteria. Modifica il nome nel campo della scheda e premi Invio. Un nuovo robot non ha controller assegnati automaticamente; seleziona quelli desiderati sulla sua scheda. Se si disconnette, MOCO-ui aggiorna lo stato e rimuove la telemetria non più attuale.

## 4. Controller e movimento

Configura tastiera e joystick rilevati in **Controllers**. Assegna tasti o pulsanti, imposta i limiti di velocità e la partenza graduale. Seleziona un controller sulla scheda del robot per usarlo. La tastiera funziona quando la finestra MOCO-ui è attiva; un joystick può restare assegnato cambiando scheda.

La scheda **Test** usa un robot gestito o una connessione temporanea con IP e porta. Scegli il controller separatamente. La sessione temporanea termina uscendo da Test o disconnettendosi. Usa Stop o l'arresto d'emergenza quando serve e supervisiona il robot in un'area libera: la rete può interrompersi.

## 5. Stato e telemetria

MOCO-ui mostra i dati inviati dal robot, ad esempio batteria, sensori, stato di pulizia e lidar quando disponibili. Se il robot è connesso ma manca la telemetria, verifica che SangamIO sia attivo e che il firewall consenta i comandi e la telemetria UDP in ingresso. La ricerca può trovare il robot anche se il controllo non si collega: verifica la porta SangamIO e l'accesso alla rete locale.

## 6. Impostazioni

**Settings** raccoglie connessione, telemetria, ricerca e preferenze generali. Profili e assegnazioni dei controller sono in **Controllers**. **Visualization** regola la scala globale dei caratteri mantenendo le proporzioni. Robot, controller e preferenze vengono salvati nel profilo locale dell'utente.

## 7. Modificare le reti Wi-Fi del robot

Collega il robot al computer via USB e ottieni l'accesso ADB root da **Installation**. La gestione Wi-Fi usa questa connessione USB; la sola connessione Wi-Fi del robot non basta. Quando l'app conferma il root, consulta `wpa_supplicant.conf`, aggiungi SSID/password/priorità o rimuovi una rete. Gli altri parametri sono impostati da MOCO-ui. Verifica le credenziali della nuova rete, altrimenti il robot potrebbe non comparire più.

## 8. Installazione e assistenza

Usa **Installation** per controllare la compatibilità e gestire singolarmente i componenti Sangam. Per USB, root e ripristino consulta la [guida di installazione](robot-installation.it.md). Se hai forzato il root, riabilita `robotManager` dalla sua riga prima di finire: serve alle funzioni base del robot. Per build e installazione manuale consulta la [guida avanzata](advanced-installation.it.md).

In caso di errore, conserva il messaggio del registro e annota IP, sistema operativo e operazione eseguita. Non usare mai firmware destinati a un altro modello.


