# Installazione del robot (guida utente)

**Lingue:** [English](robot-installation.md) · [Español](robot-installation.es.md) · Italiano

Questa procedura è stata verificata solo sullo **Xiaomi Mi Robot Vacuum-Mop P (CRL-200S)** con firmware V7, firmware V8 e dopo il downgrade da V7/V8 a V6 con DustBuilder. Non si deve presumere la compatibilità con altri modelli. È consigliata l'immagine Viomi V6 di DustBuilder. MOCO-ui include i binari Sangam compilati: l'installazione dei componenti non richiede Rust né Internet.

> Un aggiornamento firmware interrotto o un'immagine errata può rendere inutilizzabile il robot. Verifica il modello, usa un'alimentazione stabile e non scollegare il cavo durante il flash. Se non conosci FEL, chiedi al supporto di preparare i file e l'attrezzatura.

## Occorrente

- Xiaomi Mi Robot Vacuum-Mop P (CRL-200S), batteria e caricatore.
- PC Windows per PhoenixSuit.
- Cavo USB dati. La porta di servizio si trova sotto la batteria: spegni il robot e rimuovi il coperchio del vano e la batteria per individuarla. Non confonderla con i contatti di ricarica.
- Driver Allwinner USB/FEL, PhoenixSuit, immagine DustBuilder V6 per CRL-200S e MOCO-ui con bundle Sangam.

PhoenixSuit, driver e immagine possono essere forniti su **supporto fisico**. Link: [DustBuilder V7/V8 e conversione V6](https://dustbuilder.dontvacuum.me/_viomi_v7.html), [archivio PhoenixSuit](https://phoenixsuit.net/), [driver USB Allwinner](https://phoenixsuit.net/drivers/) e [riferimento CRL-200S](https://robotinfo.dev/detail_viomi.vacuum.v6_0.html). PhoenixSuit e driver sono archivi indipendenti, non siti ufficiali Allwinner; chiedi al supporto il pacchetto verificato se non sono disponibili.

## 1. Generare l'immagine V6

In DustBuilder scegli il profilo Viomi V7/V8 con conversione a V6 oppure l'opzione V6 per un robot già V6. Verifica che il modello di destinazione sia CRL-200S; non usare pacchetti Roborock S5 Max o di altri robot. Genera e conserva l'immagine esatta e l'eventuale ZIP con chiavi/credenziali. Copiala sul PC Windows che userà PhoenixSuit; non rinominarla né decomprimerla senza istruzioni.

## 2. Installare PhoenixSuit e il driver FEL

Installa PhoenixSuit e il driver Allwinner incluso; su Windows esegui il programma del driver come amministratore. In modalità FEL, Gestione dispositivi dovrebbe mostrare un dispositivo Allwinner/USB FEL (spesso VID `1F3A`, PID `EFE8`). Risolvi eventuali avvisi del driver prima del flash. Avvia PhoenixSuit come amministratore e seleziona l'immagine. I driver meno recenti possono essere bloccati da Integrità della memoria di Windows: non installare driver non correlati.

## 3. Entrare in modalità FEL

Spegni il robot e scollega la batteria. Usa la porta di servizio sotto la batteria. Scollega USB e batteria per alcuni secondi; tieni premuto il pulsante di servizio/FEL, collega USB al PC senza rilasciarlo, mantienilo premuto per alcuni secondi e poi rilascialo. Verifica FEL in Gestione dispositivi.

Alcuni lotti consentono anche di premere ripetutamente il pulsante mentre si collega USB. Se non funziona, prova il metodo tenendo premuto; non servono pressioni frenetiche. Se la porta o il pulsante non corrispondono alla descrizione, fermati e consulta il supporto.

## 4. Flash del firmware

Con FEL rilevato, in PhoenixSuit scegli **Firmware Upgrade** (aggiornamento completo) e l'immagine DustBuilder V6. Accetta la cancellazione/ripartizione se richiesta. Attendi il completamento senza interrompere. Poi scollega USB, rimonta la batteria e avvia il robot. Se non si avvia, non provare immagini casuali: verifica il modello e contatta il supporto.

## 5. Installare Sangam con MOCO-ui

1. Avvia MOCO-ui: il bundle di installazione è incluso.
2. In **Installazione**, controlla che non sia attivo un server ADB locale. Se è attivo, usa **Arresta server ADB** e scollega i dispositivi ADB elencati.
3. Segui le istruzioni USB dell'app e premi **Ottieni accesso ADB root**. Non usare altri programmi ADB contemporaneamente.
4. Controlla modello, firmware, architettura, porte seriali e avvisi. V8 è bloccato in MOCO-ui perché altri processi potrebbero interferire con `/dev/ttyS3`; è consigliato il downgrade a V6.
5. Installa separatamente **Sangam discovery**, **SangamIO** e **Sangam Health**. L'app verifica SHA-256. Se l'hash manca o non corrisponde, continua solo dopo aver letto e accettato l'avviso.
6. SangamIO rimuove AuxCtrl attivo se presente. Un `AuxCtrl.bak` esistente viene conservato; disinstallando SangamIO, AuxCtrl viene ripristinato dal backup senza eliminarlo.
7. Controlla registro e stato dei componenti, poi cerca il robot sulla stessa rete Wi-Fi.

**Prima di terminare, lascia `robotManager` abilitato.** Serve alle funzioni normali del robot. Se hai forzato l'accesso root, MOCO-ui lo disabilita durante la preparazione: riabilitalo dalla riga del componente e verifica lo stato.

La sezione **Wi-Fi** in Installazione gestisce le reti salvate: inserisci SSID, password e priorità. Gli altri parametri sono impostati da MOCO-ui.

## 6. Annullare le modifiche

Disinstalla singolarmente Sangam Health, Sangam discovery e SangamIO secondo necessità. Se esiste `AuxCtrl.bak`, la disinstallazione di SangamIO ripristina AuxCtrl e conserva il backup. Lascia `robotManager` abilitato anche se rimuovi i componenti Sangam.

Per il ripristino di fabbrica usa una procedura del produttore e un'immagine per CRL-200S. Non considerare l'immagine DustBuilder V6 come firmware di fabbrica.


