# Clean Your TV — guida all’uso

Clean Your TV offre al tuo LG webOS una schermata Home personale: le tue app nel tuo ordine, senza righe sponsorizzate in questo menu. Installa da computer o telefono Android; dopo la configurazione puoi spegnere il computer.

## 1. Scarica l’installer

Premi l’immagine del tuo dispositivo. I pulsanti scaricano l’ultima versione pubblicata. Su Mac scegli Apple Silicon (M1 o successivo) o Intel; controlla nel menu Apple → Informazioni su questo Mac.

[![Scarica — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Scarica — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Scarica — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Scarica — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Scarica — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup richiede webOS 4.0 o versioni successive. Per le versioni precedenti usa il programma di installazione sul computer.

Se [Homebrew Channel](../../README.md#install-with-homebrew-channel) mostra entrambi i programmi di installazione, scegli **CYTV Root Setup** solo su una TV con accesso root. Con Developer Mode senza root, apri **CYTV No-root Setup**. Conferma l’aggiunta del catalogo. Per una nuova installazione, segui l’elenco in Setup. Installa CYTV Home, poi CYTV Overlay se è nell’elenco e infine CYTV Helper. Torna a Setup dopo ogni installazione. Quando vedi 3/3 (2/2 senza Overlay), apri Helper e conferma l’abbinamento LG.

Se dei tre componenti manca solo Overlay e Setup propone di installarlo, installalo dallo stesso catalogo. Se hai già un’installazione con due componenti, mantieni Home e Helper. Non aggiungere Overlay manualmente. Se Setup propone la migrazione, segui le istruzioni per verificarne la disponibilità sul computer.

Se Setup non riesce a verificare lo stato del precedente Helper, assicurati che sia fermo e scegli **Check again**.

Se durante il controllo iniziale **CYTV Root Setup** mostra «**Accesso a Homebrew negato**», l’installazione dei pacchetti non è ancora iniziata. Su webOS 11 o versioni successive, se necessario aggiorna Homebrew Channel alla versione 0.8.0 o successiva. In Root Setup seleziona **Controlla stato**. Se l’accesso è ancora negato, usa il programma di installazione per computer o Android.

Se l’installazione in **CYTV Root Setup** si interrompe, riapri l’app e seleziona **Controlla stato**. Se compare **Continua operazione originale**, seleziona questa opzione invece di ricominciare.

<a id="scegliere-ledizione"></a>

<a id="prerequisiti"></a>

## 2. Scegliere l’edizione

Accendi la TV e collegala alla stessa rete domestica del computer o telefono. Consenti a CYTV l’accesso alla rete locale quando richiesto.

- **No-root** — se non hai accesso root. Configura Developer Mode come indicato sotto.
- **Root** — se hai già accesso root via SSH. L’installer non esegue il root della TV. Non attivare Developer Mode su questa TV; conserva accesso SSH e dati di ripristino.

Scegli Root. Il programma seleziona automaticamente il pacchetto compatibile. Se gli aggiornamenti automatici non sono disponibili, leggi le limitazioni prima di confermare.

Se l’installer propone **No-root**, puoi proseguire con la connessione SSH root esistente. Questa opzione non richiede Developer Mode.

[Guida dettagliata all’installazione](../INSTALL.md) · [Compatibilità](../COMPATIBILITY.md)

### Configurare Developer Mode (No-root)

Developer Mode permette a CYTV di installare app su una TV senza root.

1. Sulla TV, apri LG Apps, cerca Developer Mode e installalo.
2. Apri Developer Mode e accedi con il tuo account LG Developer. Se necessario, crea un account su [LG Developer](https://webostv.developer.lge.com).
3. Attiva Dev Mode Status. La TV si riavvia. Poi apri di nuovo Developer Mode.
4. Attiva Key Server e lascia Developer Mode aperto. Inserisci il suo IP Address come indirizzo della TV in CYTV.
5. Inserisci la Passphrase: i sei caratteri mostrati in Developer Mode sulla TV. Rispetta maiuscole e minuscole.

Usa il codice della TV, non la password del tuo account LG. Se il codice non appare, attiva Key Server.

L’associazione è un passaggio separato: quando la TV lo chiede, autorizza CYTV con il telecomando. Se la TV rifiuta la richiesta, conferma in CYTV che vuoi riprovare con la stessa TV.

Se la connessione al controllo remoto della TV viene rifiutata, lascia la TV accesa e verifica dal computer l’accesso alla porta TCP 3001. Poi scegli **Riprova** nel programma di installazione per computer.

Se durante la prima installazione di No-root compare un avviso che gli ingressi HDMI non sono stati letti, puoi continuare con le app rilevate.

Mantieni Developer Mode attivo: prima che scada il timer, aprilo e premi EXTEND con la TV connessa a Internet. Alla scadenza, LG può rimuovere queste app.

<a id="installazione-e-lingua"></a>

## 3. Apri l’installer

- **Windows x64:** scarica `cytv-windows-x64-desktop.zip`, scegli **Estrai tutto** in Esplora file e apri `cytv-desktop/cytv-desktop.exe`. Mantieni la cartella `_internal` accanto al file.
- **macOS 13+:** estrai `cytv-macos-arm64.zip` per Apple Silicon oppure `cytv-macos-x64.zip` per Intel, sposta `cytv.app` in Applicazioni e aprila. Consenti l’accesso alla rete locale. Se un download affidabile viene bloccato, usa Privacy e sicurezza → Apri comunque; non disattivare Gatekeeper.
- **Linux x64:** su Ubuntu 22.04+, Debian 12+ o Mint 21+, installa `cytv-linux-x64.deb` con il gestore grafico dei pacchetti e apri Clean Your TV dal menu. Le librerie possono richiedere Internet. Linux ARM non è incluso.

**Android ARM64:** serve un telefono ARM a 64 bit con Android 7+ e WebView/Chrome 108+. Apri l’APK scaricato e autorizza l’installazione da questa origine se Android lo chiede. Apri CYTV; scegli la lingua in alto a destra. Aggiorna senza disinstallare o cancellare dati.

L’assistente usa inizialmente la lingua del sistema e salva una scelta esplicita. Sul televisore, apri **Impostazioni → Lingua** e scegli una lingua oppure l’opzione automatica del sistema. Le preferenze del televisore e dell’installer sono separate. I codici sono nell’[indice delle lingue](../LANGUAGES.md).

## 4. Installa sul televisore

1. Sul computer scegli **Configura la mia TV** e seleziona la TV dall’elenco. Se non compare, inserisci il suo indirizzo IP oppure scegli **Ricerca estesa**, seleziona la rete di casa e fai clic su **Cerca in questa rete**. La ricerca contatta altri dispositivi su quella rete. Su Android cerca la TV nella rete e selezionala, oppure inserisci il suo indirizzo IP.
2. Scegli **No-root** o **Root** e controlla il televisore prima di continuare. Per No-root segui la guida di Developer Mode passo per passo. Se la TV è già pronta, puoi saltare la guida.
3. No-root: inserisci il codice di Developer Mode e accetta la richiesta sulla TV. Root: usa le credenziali SSH esistenti. Accetta una nuova identità SSH solo per la tua TV su una rete fidata. Se una chiave salvata cambia, fermati e verifica il motivo.
4. Segui la procedura guidata. Tieni la TV accesa, non cambiare rete e lascia CYTV aperto fino al termine. Non forzare l’arresto dell’app Android.

Il link con la stella nella schermata dei risultati apre il progetto su GitHub. Puoi chiudere il programma di installazione senza aprire il link.

**Manutenzione → Controlla solo lo spazio**. Scegli una TV No-root associata (Developer Mode). Solo stime. Nessun pacchetto verrà inviato.

Home e Helper hanno una stima dello spazio complessiva. Solo i programmi di installazione con un pacchetto separato per il salvaschermo offrono l’opzione 1080p.

Se manca spazio per il pacchetto completo alla prima installazione di No-root tramite Developer Mode, CYTV può mostrare due stime. Conferma solo se desideri video a 1080p e immagini statiche senza i video 4K inclusi. Invio annulla. Se l’installazione si interrompe, conserva la connessione salvata e i dati di ripristino. Per completare la configurazione è necessario verificare tutti i pacchetti. Dopo un’interruzione può servire una disinstallazione separata. È possibile rimuovere solo i pacchetti verificati di questa installazione.

Se l’opzione 1080p non è disponibile, leggi il motivo sotto la stima dello spazio. Se non è possibile confermare che si tratti di una nuova installazione, conserva i file sulla TV e condividi il rapporto diagnostico.

Se il download delle icone sul computer è lento, scegli «Salta le icone rimanenti» per continuare.

Nel programma di installazione desktop, dopo la verifica della connessione, scegli **Continua la configurazione** per mantenere la stessa connessione ed edizione. La procedura spiega lo stato di una precedente installazione; i risultati tecnici sono in **Dettagli**. Se un’operazione precedente richiede un ripristino, usa prima l’azione proposta. Prima delle modifiche vengono controllate le versioni installate e richiesta la conferma. Le richieste di riavvio salvate vengono ricontrollate; la procedura chiede un riavvio solo se la pulizia corrente lo richiede.

Se durante l’installazione Root viene proposta la sostituzione dell’integrazione Home attuale, conferma solo se vuoi ripristinare LG Home e proseguire. Se rifiuti, resta attiva la Home attuale.

Per la configurazione Root, l’installer usa automaticamente uno spazio temporaneo interno verificato quando necessario; non serve un’unità USB e, se il controllo dello spazio non riesce, conserva i dati di ripristino e salva un rapporto diagnostico.

<a id="candidato-non-pubblicato-installazione-root-tramite-homebrew"></a>

### Se CYTV Installer è già aperto sul televisore

Scegli **Installa e attiva** e conferma una volta. Il programma installa insieme Root Home, Root Updater e System Updater. Il tasto Home aprirà Root Home, salvo che sia attivo l’arresto di emergenza. Se il programma ti invita a continuare la configurazione di Root su un computer, prosegui lì. Se propone No-root, usa il programma di installazione per computer o Android.

Se scegli Ribbon in No-root o nella versione standard di Root Home, all’avvio vedrai lo sfondo e le schede. In un’app a schermo intero o su un ingresso HDMI, premi Home per mostrare le schede sopra l’immagine. Indietro nasconde la barra e ti riporta alla stessa schermata. Per spostare una scheda direttamente nella barra, tieni premuto OK sulla scheda finché non compaiono le frecce. Rilascia OK e spostala con la freccia sinistra o destra. Premi OK per salvare o Indietro per annullare.

Dopo l’installazione, Root Home apre **Configura il televisore**. Scegli un tema integrato in **Temi**. Apri **Modifica le impostazioni LG**, seleziona le opzioni da modificare per pubblicità e suggerimenti e scegli **Applica le impostazioni selezionate**. Controlla il risultato di ogni opzione. Per tornare ai valori originali salvati, seleziona le opzioni e scegli **Ripristina le impostazioni selezionate**. Premi **Apri Home** per accedere alla schermata Home. Per riaprire il pannello, vai su **Impostazioni → Avanzate → Configura il televisore**.

Se il programma di installazione segnala un problema, segui le istruzioni sullo schermo. Salva il rapporto diagnostico per conservarne una copia sul televisore. Riapri il rapporto nel programma di installazione o nel ripristino del riquadro per leggerlo o acquisire il codice QR con il telefono. L’elenco mostra i controlli completati, il passaggio in corso e gli errori. Scansiona il codice QR per scaricare il rapporto JSON o aprire la bozza GitHub già compilata. Descrivi il problema prima di inviare.

Se rimuovi solo CYTV Root Setup, Root Home continua a funzionare. Conserva il programma di installazione per il ripristino e la disinstallazione completa dal televisore.

Per disinstallare dal televisore, in Root Home apri **Impostazioni → Avanzate → Ripristino di Clean Your TV** e conferma la rimozione completa. Se viene richiesto un riavvio completo, riavvia il televisore, riapri Clean Your TV e prosegui. Dopo la verifica puoi rimuovere anche il riquadro del programma di installazione dalla schermata dei risultati.

### Home Chooser (facoltativo, Root)

Se il programma di installazione sulla TV richiede Home Chooser, installalo e aprilo prima di installare Home. Se Clean Your TV gestisce già il tasto Home, ripristina prima LG Home in Clean Your TV. Poi scegli il launcher in Home Chooser.

Se Home Chooser è installato, **CYTV Root Setup** gli lascia il controllo del tasto Home. Prima di installare, scegli LG Home in Home Chooser e torna a Setup. Dopo l’installazione, seleziona Clean Your TV Home in Home Chooser. Altrimenti lo gestisce **Clean Your TV**.

**Computer o Android**

Se [Home Chooser](https://github.com/webosbrew/home-chooser) è installato da Homebrew Channel, la configurazione Root mostra un passaggio in più: **Come deve funzionare il tasto Home?** Senza Home Chooser questo passaggio non compare.

Nell’installazione standard di Root dal computer, entrambe le opzioni installano Overlay per Ribbon. Se Clean Your TV controlla il tasto Home, seleziona Ribbon nelle impostazioni. Non serve Home Chooser.

- **CYTV sostituisce Home** (predefinito): Clean Your TV controlla il tasto Home con **Cambia Home**.
- **Home Chooser sostituisce Home**: Home Chooser gestisce il tasto Home e **Cambia Home** resta disattivato.

Dopo aver installato Home Chooser, aprilo una volta. Prima dell’installazione in Home Chooser deve essere selezionato **LG Home**; altrimenti la configurazione si ferma finché non lo selezioni. Dopo l’installazione apri Home Chooser e seleziona **Clean Your TV Home**.

Il programma di installazione sul computer verifica automaticamente la scelta. Seleziona **Più tardi** per terminare senza provare il tasto Home. In questa modalità le impostazioni nascondono l’interruttore di controllo del tasto Home.

**Prima di rimuovere Clean Your TV, seleziona LG Home in Home Chooser.**

## 5. Controlla il telecomando

1. Apri un’altra app sulla TV e premi brevemente **Home**. Deve aprirsi Clean Your TV. Indica nella procedura guidata ciò che hai visto; salta la verifica se non l’hai eseguita.
2. Controlla frecce, OK, Indietro, volume e audio.

<a id="uso-e-ripristino"></a>

## 6. Uso e ripristino

Se dopo il ripristino di No-root devi ancora configurare gli aggiornamenti e il rollback, esegui `cytv enable-system-updates` sul computer. Scegli la stessa connessione SSH root salvata e conferma. Non reinstallare Home.

Quando confermi la rimozione di uno sfondo personale, il file corrispondente viene eliminato anche dalla raccolta di sfondi del televisore.

Durante il ripristino, controlla separatamente la destinazione del tasto Home, lo stato verificato dei pacchetti e il passaggio in sospeso. Se manca una verifica, conserva la connessione salvata e segui il passaggio indicato. Il rapporto diagnostico contiene gli stessi dati.

Nella griglia Home, ruota la rotella del Magic Remote per spostarti per righe. Quando lo scorrimento si ferma, punta una tessera visibile per iniziare il movimento successivo dalla sua riga; puntare da solo non fa scorrere la griglia. In Ribbon, la rotella si sposta lungo la striscia.

Se il televisore non riesce a identificare quale richiesta Root sia stata completata, esci dal programma di installazione. Per un’installazione precedente rimasta in sospeso, apri le opzioni di ripristino della connessione TV salvata.

Esegui `cytv status --read-only` con la connessione salvata. Se richiesto, inserisci la password SSH. Il profilo e i dati di ripristino restano invariati. Se disponibile, scegli di terminare con LG Home per lasciare disattivato il controllo di Home. Altrimenti conserva i dati e non ripetere l’installazione.

Per migrare l’ambiente di avvio di Root esistente, disattiva **Change Home** ed esegui `cytv migrate-root-startup --edition root` con la connessione Root SSH salvata. L’applicazione e le preferenze vengono conservate. La migrazione si interrompe se una precedente disinstallazione ha già modificato l’installazione. Al termine, attiva Change Home e scegli le sorgenti di avvio nelle impostazioni Home.

Per fissare un ingresso HDMI, selezionalo in **+ / Aggiungi app**. Premi OK per passare all’ingresso. Tieni premuto OK per spostare o nascondere il riquadro.

In **+ / Aggiungi app**, premi ← da una riga per raggiungere i filtri. Usa ← o → per scegliere **Tutti**, **Nascosti** o **Ingressi HDMI** e ↓ per tornare all’elenco. Per aggiungere più riquadri, premi → da una riga, scegli **Seleziona più elementi** e contrassegna gli elementi con OK. La selezione rimane attiva quando cambi filtro. Premi → e conferma **Aggiungi (N)** o premi Indietro per annullare.

Nell’edizione Root, se il TV rileva una sorgente collegata senza immagine, l’ingresso mostra **Nessun segnale**. Puoi comunque aprirlo con OK.

Le frecce selezionano, OK apre; tieni premuto OK per riordinare. Un breve Indietro conserva navigazione e conferma di uscita dell’app. Home apre il launcher quando il controllo è attivo.

Per modificare con pressioni brevi, apri **Impostazioni Home → Riquadri e griglia → Modifica riquadri**. Premi OK per selezionare un riquadro, spostalo con le frecce e premi ancora OK per posizionarlo. Indietro annulla lo spostamento o esce dalla modifica.

Se il telecomando si scollega per un momento, lascia attivo il controllo Home. Riprenderà a funzionare quando il televisore rileverà di nuovo il telecomando.

**Premi Home tre volte entro due secondi**, rilasciandolo tra le pressioni. Ripristina LG Home e interrompe il controllo senza cancellare le preferenze.

No-root: Per riavviare il controllo Home, apri Home Helper, scegli Avvia Helper e conferma. La tua scelta della schermata Home viene mantenuta. Root: attiva **Cambia Home** nelle impostazioni Home per riprendere. **Apri LG Home una volta** apre LG Home una volta senza cambiare la destinazione di Home. Per ripristinare LG Home come destinazione permanente, disattiva **Cambia Home**. Non eseguire entrambi i controllori insieme. Se il problema ricompare, lascia attivo LG Home. Se il televisore mostra **Ripristina LG Home**, questa azione imposta LG Home come schermata predefinita.

Se Home Helper è fermo, puoi anche scegliere **Avvia Helper** nelle impostazioni della schermata Home o del salvaschermo. Il pannello verifica se Helper è in esecuzione. Lo stato del controllo del tasto Home potrebbe essere ancora indisponibile.

Sui televisori in cui LG Home si apre come pannello, attivare o disattivare **Change Home** in Root può riavviare brevemente l’interfaccia del televisore. Dopo un riavvio o un errore, apri Clean Your TV e riattiva **Change Home** per riprendere il controllo. LG Home resta disponibile.

Per liberare spazio dopo aver ripristinato una versione precedente di Home, apri **Impostazioni → Temi**, scegli **Rimuovi** accanto al tema scaricato non disponibile e conferma.

## Serve aiuto?

Nel programma di installazione sul computer, premi **Ctrl+F** (**⌘F** su Mac) per cercare una parola o un codice di errore nei dettagli dell’operazione. Invio passa al risultato successivo, Maiusc+Invio al precedente. Esc cancella la ricerca.

Se il primo accesso a Developer Mode si è interrotto durante la rimozione di No-root, apri le opzioni di ripristino sullo stesso computer per la stessa TV salvata. Se richiesto, attiva Key Server e inserisci il codice visualizzato sulla TV. In caso di errore `ssh-key-file`, verifica l’accesso alla chiave locale originale e conserva il profilo.

Se l’installazione No-root si interrompe con un avviso su Ribbon, mantieni l’installazione attuale o usa un programma di installazione con una versione più recente di Home. Per reinstallare la stessa versione, prima disinstalla completamente CYTV. Le preferenze di CYTV e l’abbinamento andranno persi.

Se compare `ssh-identity-changed`, fermati e verifica la chiave SSH del televisore. [Ripristino dopo una modifica della chiave SSH](../RECOVERY.md#ssh-identity-changed)

Dopo aver ripristinato le impostazioni di fabbrica del tuo TV No-root, scegli **Riconnetti dopo il ripristino di fabbrica** se la chiave è cambiata. Segui le istruzioni sulla tua rete domestica fidata. Il profilo precedente e il registro di rimozione vengono conservati.

Se l’installazione sul computer è rimasta incompleta, nella schermata dei risultati scegli **Esamina le opzioni di ripristino**, poi **Continua** alla domanda **Verificare le opzioni di ripristino?**. La procedura usa la stessa connessione salvata alla TV. Se con No-root l’esito dei pacchetti è incerto e compare **Controlla lo stato della TV**, selezionalo prima di proseguire. Conferma a parte la modifica proposta. Se l’installazione rimane bloccata, conserva la connessione e i dati di ripristino.

Se il programma di installazione di No-root indica che la TV è in standby, accendila con il telecomando e attendi la schermata iniziale. Scegli **Esamina le opzioni di ripristino** e conferma **Completare la configurazione di No-root?** se richiesto. Verranno usati i pacchetti già installati.

Se No-root offre **Ripeti controllo dello spazio**, scegli questa opzione per ripetere il controllo in sola lettura sulla stessa TV. Dopo il controllo, conferma l’installazione separatamente. Se c’è un’operazione in sospeso, scegli **Esamina le opzioni di ripristino**.

Nella diagnostica del tasto Home per No-root su computer o Android, scegli la pressione normale di Home o la situazione da registrare: Home dalla TV in diretta, Indietro all’uscita da un’app, la prima pressione di Home dopo lo standby o l’audio con Home a schermo intero. Prepara la schermata di partenza e attendi le istruzioni prima di usare il telecomando. Indica cosa hai visto e sentito e salva il rapporto.

Se il programma di installazione desktop verifica i pacchetti ma il tasto Home non apre Clean Your TV, scegli **Diagnostica del tasto Home** per No-root o **Controlla lo stato della TV** per Root nella schermata dei risultati. No-root mostra il risultato già registrato. Usa **Salva rapporto diagnostico** per conservarne una copia.

Per tenere una copia sul computer, scegli **Salva rapporto diagnostico…** nella schermata dei risultati. Se ti serve aiuto, scegli **Segnala un problema** per rileggere la bozza, poi **Copia bozza** e **Apri il modulo**. Incolla il testo della bozza in **What is visible now?**. Se hai salvato il file JSON, allegalo in **Saved diagnostic report**.

Quando chiedi aiuto, riporta l’operazione, la fase e l’ultimo controllo superato che compaiono nella schermata del risultato. Se hai avviato Doctor dopo l’interruzione dell’installazione, vedrai il risultato della diagnosi. La bozza riporta separatamente l’errore della precedente installazione.

Se il TV rifiuta `codecache` durante la [pulizia di WAM](../WAM-CLEANUP.md) con Root, il programma può chiederti una conferma separata per svuotare solo `cache`. La risposta predefinita è **No**. Controlla lo spazio libero in `/var/lib` prima di riprovare a installare.

**No-root · Ripristino della sorgente non confermato**

Il televisore elenca ancora l’app rimossa Clean Your TV tra le sorgenti. Con il telecomando scegli un ingresso HDMI collegato o la TV in diretta, poi riprova a tornare a LG Home.

[Segnala un problema](../FEEDBACK.md) · [Ripristino — inglese](../RECOVERY.md) · [Aggiornare o rimuovere — inglese](../MAINTENANCE.md) · [Altre lingue](../LANGUAGES.md)

### Rimozione semplice

Se l’installazione di Root Beta si interrompe, conserva la connessione Root salvata e scegli No-root tramite Root SSH per lo stesso TV. Il programma seleziona il ripristino quando riconosce l’interruzione. Salva le preferenze prima di confermare la rimozione. Dopo un eventuale riavvio richiesto, scegli di nuovo la stessa connessione. I file IPK verificati vengono rimossi automaticamente.

Scegli **Disinstalla Clean Your TV** in Manutenzione con la stessa connessione salvata. Conferma una volta. Le app e i file noti del progetto presenti vengono eliminati; gli elementi assenti vengono saltati, anche dopo un’installazione parziale.

Se l’installazione Root propone di riprendere una precedente rimozione No-root e l’accesso SSH tramite Developer Mode non è disponibile, scegli **Disinstalla Clean Your TV** con la connessione Root salvata e conferma la rimozione completa. Dopo la verifica, avvia separatamente l’installazione Root.

Quando richiesto, scollega l’alimentazione della TV, ricollegala, attendi che torni la rete. Standby o Quick Start non è un riavvio completo; CYTV non riavvia automaticamente la TV. Se la pulizia richiede l’accesso Root, usa la connessione Root esistente allo stesso televisore. Senza tale accesso, la pulizia rimane incompleta. Se la TV è occupata, attendi e riprova. Il successo appare solo dopo la verifica della pulizia finale. Conserva chiavi e rapporti originali. Restano validi i comandi di emergenza e il consenso alla condivisione.

Se il programma di installazione sul computer attende la TV, scegli **Continua la rimozione** quando appare. Scegli **Annulla** per interrompere l’attesa o **Riprova** per verificare la connessione manualmente.

Se nella schermata di rimozione appare **Torna a LG Home**, seleziona questa opzione. Dopo che l’installer ha verificato il ripristino, scegli **Continua la rimozione**. Se torni a LG Home direttamente dal menu di manutenzione, le app restano installate.

Se in questo passaggio il programma di installazione No-root sul computer propone di ripetere l’associazione, prosegui e accetta la richiesta di CYTV sul televisore con il telecomando.

Se l’installer non riesce a verificare la rimozione, la pulizia finale, i comandi della TV o l’esito dell’operazione sui pacchetti, oppure segnala percorsi del progetto cambiati, scegli **Esamina le opzioni di ripristino** con la connessione originale salvata. Se l’installer propone di proseguire, conferma a parte. Se il ripristino di un’installazione No-root propone **Controlla lo stato della TV**, scegli questa opzione e conserva i dati di ripristino.

Se il programma non riesce a verificare il riavvio completo richiesto, salva e allega il rapporto diagnostico. Conserva la connessione salvata e i dati di ripristino. Non ripetere le interruzioni di alimentazione e non cancellare manualmente l’operazione incompleta.

Quando l’installer sul computer mostra **La rimozione di Clean Your TV è verificata.**, scegli **Chiudi** per terminare o **Configura la mia TV** per avviare una nuova installazione sulla stessa TV con la stessa edizione e connessione.

Se la configurazione di Root si interrompe dopo la rimozione, scegli **Esamina le opzioni di ripristino** con la stessa connessione salvata. Se viene proposta la rimozione completa di entrambe le edizioni, conferma solo per ricominciare da zero. Attendi la verifica prima di riavviare la configurazione.

**Reinstallare Root:** Scegli **Configura la mia TV → Root** con la connessione salvata e conferma **Reinstallare Root?**. L’installer ripristina LG Home e rimuove completamente Clean Your TV, inclusi i suoi updater, Home Helper e le preferenze salvate. Dopo aver verificato la rimozione, installa e attiva i pacchetti e l’ambiente Root inclusi nell’installer. Le altre app della TV e l’accesso root/SSH esistente sono conservati.

Se la connessione SSH si interrompe durante la rimozione, lascia aperto il programma di installazione sul computer. Proverà a riconnettersi allo stesso televisore e a verificare cosa resta da rimuovere. Dopo la conferma della rimozione completa, la reinstallazione riprenderà automaticamente.

Se il programma non riesce ancora a confermare la rimozione, fermati. Conserva la connessione salvata e i dati di ripristino. Usa **Esamina le opzioni di ripristino** per controllare il passo successivo prima di confermare la prosecuzione della rimozione. Nello stesso installer, **Continua la reinstallazione di Root** può riprendere subito la rimozione. Dopo la verifica della rimozione, scegli **Continuare l’installazione di Root**. **Disinstalla Clean Your TV** da solo non avvia mai una nuova installazione. Durante la reinstallazione la scelta attuale per il tasto Home è preselezionata.

Se il programma di installazione chiede di ripristinare prima LG Home, scegli **Manutenzione → Torna a LG Home** con la stessa connessione Root. Attendi la conferma e riavvia la configurazione.

Se la procedura guidata richiede un riavvio completo durante la pulizia, scollega la TV dalla corrente, ricollegala e accendila. Al termine dell’avvio scegli **Ho riavviato la TV — verifica e continua**.

### Modificare le impostazioni LG e completare il recupero Root

Nell’installer desktop apri **Manutenzione → Avanzate → Modifica le impostazioni LG (Debloat)** con la connessione TV salvata. Seleziona le impostazioni da modificare, scegli **Applica le impostazioni selezionate** e controlla i risultati. Se è in sospeso un’operazione precedente, scegli prima **Esamina le opzioni di ripristino** con la connessione originale salvata.

- [Riprendere la configurazione di Root interrotta su LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Usa il programma di installazione sul computer con cui hai avviato la configurazione.
- [Aggiornamento Root interrotto](../RECOVERY.md#interrupted-standalone-root-update)
- [Ripristino della versione precedente interrotto dopo il recupero dal computer](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="requisiti"></a>
<a id="python-opzionale-per-root"></a>
<a id="verifiche-hardware-e-limiti"></a>
<a id="blocco-firmware-lg-in-120"></a>
<a id="novità-della-130-ripristino-guidato-dal-computer"></a>
<a id="novità-della-130--12"></a>
<a id="candidato-non-pubblicato-ripristino-audio-hdmi-root"></a>
<a id="temi-154"></a>
<a id="categorie-delle-impostazioni-candidato-non-pubblicato"></a>
<a id="risoluzione-grafica-automatica-candidato"></a>
<a id="aggiornamenti-e-rimozione"></a>
<a id="aiuto-e-altre-istruzioni"></a>
<a id="temi"></a>
<a id="categorie-delle-impostazioni-154"></a>
<a id="risoluzione-grafica-automatica-160"></a>
<a id="spazio-di-archiviazione"></a>

Riferimenti dettagliati in inglese: [requisiti](../COMPATIBILITY.md) · [comandi](../CONTROLS.md) · [temi](../THEMES.md) · [aggiornamenti](../UPDATES.md).

<a id="candidato-unreleased-nodejs-tv-meno-recente"></a>
<a id="nodejs-tv-meno-recente-pubblicato-in-v1120"></a>
<a id="rimozione-semplice-v1110"></a>

## Impostazioni

Se non hai ancora salvato una preferenza, il salvaschermo è attivo per impostazione predefinita. Puoi disattivarlo da **Impostazioni di Home → Salvaschermo**.

In **Impostazioni → Riquadri e griglia**, attiva **App più usate per prime**. Il dock mantiene il suo ordine. Tieni premuto OK per spostare o nascondere un riquadro nell’ordine manuale. Disattiva l’opzione per tornare all’ordine manuale. L’opzione è disponibile anche in fondo alle impostazioni del programma di installazione cytv.

Usa ↑ ↓ per scegliere una categoria e → oppure OK per aprirla. ← torna alle categorie; Indietro torna prima alle categorie e poi chiude le impostazioni. Rientrando in una sezione, il focus torna all’ultimo controllo disponibile. In Colonne, le frecce seguono la griglia a tre colonne. In Lingua, il focus va alla lingua selezionata.

In **Temi**, premi la freccia destra per raggiungere i temi installati. Premi OK su una scheda per applicare il tema. Con **Aggiungi tema** puoi ricevere un tema dal computer o inserirne l’ID.

In **Galleria temi**, una freccia tra due versioni indica un aggiornamento disponibile. Prima di rimuovere una copia di Minimal, controlla la versione e la provenienza. **Originale** indica la copia di @invrnt e **Fork** quella di @razdva122.

In **Impostazioni → Tasto Home → Formato dell’ora**, scegli **Automatico (regione del TV)**, **12 ore** o **24 ore**.

**Impostazioni → Segnala un errore → Apri il modulo su GitHub**

Scansiona il codice QR per aprire il modulo sul telefono. Entrambe le opzioni compilano i dati disponibili su TV, firmware, SDK webOS, edizione, Home, Helper, tema e lingua. Prima di inviare, controlla i dati e descrivi il problema e i passaggi per riprodurlo.

Nell’edizione No-root, apri **Impostazioni → Tasto Home → Resta su HDMI o sulla TV in diretta all’uscita dallo standby**.

Se all’uscita dallo standby il televisore mostra già una console, la TV in diretta o un altro ingresso, quella schermata rimane aperta. Il tasto Home funziona come sempre. L’opzione è disattivata per impostazione predefinita.

Se No-root non riesce a leggere lo stato di Home, scegli Riprova. Un controllo non disponibile non significa che Home sia disattivato. In Sfondi, carica un’immagine dal telefono o da CYTV; qualità e oscuramento compaiono quando è disponibile uno sfondo. La rimozione di uno sfondo personale richiede conferma; Annulla lo conserva.

## Meteo

Apri Impostazioni → Meteo, sotto Sfondi. Attiva il meteo e apri Città per cercare e scegliere regione e paese corretti, oppure scegli Automatico per una città approssimativa in base alla connessione. Una VPN può modificare il risultato; se la città manca o è errata, usa la ricerca manuale. La città rilevata o scelta appare nelle impostazioni. Scegli °C / m/s o °F / mph e un formato disponibile: compatto, attuale, dettagliato o quattro giorni. L’anteprima segue il tema; Esempio indica dati dimostrativi. Liquid Glass supporta solo il formato compatto. Ribbon e Atmosphere non mostrano il meteo. Disattivandolo si interrompono le richieste e si nascondono città, unità e formato; la scelta della fonte resta disponibile. Durante un guasto i dati recenti possono restare temporaneamente; poi il meteo scompare fino all’aggiornamento.

Scegli la fonte delle previsioni: Auto, MET Norway o Open-Meteo. Auto inizia con MET Norway, prova Open-Meteo una volta in caso di errore, poi riutilizza l’ultima fonte riuscita e la sua cache. La scelta manuale non cambia mai fonte automaticamente. Le nuove impostazioni usano Auto; quelle salvate senza fonte mantengono Open-Meteo. La fonte effettiva è visibile. La disponibilità dipende dalla rete. MET si aggiorna al massimo ogni tre ore; la cache scade dopo sei ore. I campi assenti sono nascosti: MET non fornisce temperatura percepita o probabilità di precipitazioni. Gli intervalli giornalieri riassumono punti di previsione, non estremi misurati.

Le coordinate vanno a api.met.no o api.open-meteo.com, le ricerche di città a geocoding-api.open-meteo.com. La posizione automatica facoltativa invia l’IP pubblico a get.geojs.io. Le connessioni usano HTTPS; non serve una chiave API. Posizione, fonte e cache restano sul televisore. Fonti dei dati contiene condizioni e crediti, incluso l’Istituto meteorologico norvegese (MET Norway, CC BY 4.0).

Il pulsante Fonti dei dati nel titolo Meteo apre le informazioni su servizi e licenze.

## Sfondo da iPhone

Apri Impostazioni → Sfondi → Carica uno sfondo personale → Carica dal telefono e scansiona il codice. Scegli JPG, PNG o HEIC/HEIF, ritaglia, accetta il limite di qualità e invia. Sulla TV scegli Applica. Safari usa HEIC nativo; Chrome, Firefox e altri browser moderni usano il decoder locale incluso quando serve. La conversione avviene sul telefono, senza servizi esterni. Annulla o cambia file per interromperla. Ingresso: 32 MiB e 50 milioni di pixel; uscita: massimo 1080p e 2 MiB. Se fallisce, prova un’altra foto o JPG/PNG. Vale per la pagina del telefono, non per l’app Mac.

## Configura il tuo Clean Your TV

Prima di scegliere un tema, usa **Debloat** per selezionare le impostazioni LG di pubblicità, consigli, privacy e notifiche da modificare. Controlla ogni risultato. Se il programma di installazione non può leggere il valore originale, non può salvarlo per un ripristino automatico. Scegli **Salta Debloat** per mantenere le impostazioni attuali.

Se il televisore rifiuta una modifica, segui le [istruzioni sulla privacy per il tuo modello con il telecomando (in inglese)](../PRIVACY.md).

Entrambe le edizioni possono disattivare le trasmissioni promozionali LG se il televisore offre questa impostazione.

In Privacy puoi disattivare separatamente l’invio a LG dei log di debug e dei log degli errori. Se il valore originale è illeggibile, l’impostazione viene saltata. In modalità No-root il firmware può rifiutare la modifica. Alcuni televisori riattivano l’invio dei log di debug all’avvio. Controlla l’impostazione dopo il riavvio.

Per annullare una singola modifica, apri Debloat in Manutenzione con la stessa connessione salvata del televisore. Seleziona l’impostazione, verifica il valore originale e conferma. Sui televisori compatibili puoi disattivare l’avvio automatico di LG Channels in Tutte le impostazioni → Generale → Canali → Avvio automatico LG Channels.

Nell’edizione Root, apri Manutenzione → Debloat → Blocco dei domini pubblicitari e di tracciamento. Attiva l’opzione per bloccare alcuni domini su questo televisore. Disattivala per ripristinare il file hosts originale. Alcune app possono continuare a mostrare pubblicità. Ricontrolla l’opzione dopo un aggiornamento di Root.

Durante la disinstallazione puoi ripristinare le impostazioni originali salvate da Debloat. Se salti il ripristino, la disinstallazione prosegue senza modificare queste impostazioni.

Dopo l’installazione riuscita, scegli Classic, Liquid Glass o Ribbon e attiva o disattiva il meteo. Ribbon non supporta il meteo; Liquid Glass usa il formato compatto. La città viene stimata dalla connessione e può essere modificata in Home.

No-root con Developer Mode offre il rinnovo automatico; continua a controllare il timer ufficiale. Nelle nuove installazioni No-root tramite un accesso SSH root esistente, la scheda Developer Mode è nascosta. Root consente di bloccare gli aggiornamenti firmware LG tramite Homebrew Channel, inclusi quelli di sicurezza; serve un vero riavvio tramite Homebrew Channel. Gli aggiornamenti CYTV restano separati.

Mantieni le impostazioni attuali salta la personalizzazione. L’interruttore mostra lo stato attuale della funzione del modo. Le impostazioni non modificate vengono conservate. Reinstallare Root rimuove comunque le preferenze CYTV come descritto sopra. Controlla l’aspetto sulla TV e le opzioni non confermate in Home prima di riprovare.

## Aggiornamenti su un televisore con root

Se Root mostra solo **Aggiornamenti software → Ripristino**, apri questa voce per controllare lo stato e le opzioni di ripristino. In questo caso non puoi aggiornare dal televisore.

Se è configurato System Updater con aggiornamento autonomo, usa **Aggiornamenti software → Apri il centro aggiornamenti → Aggiorna tutto** per Root o No-root su un televisore con root. Lascia il televisore acceso fino al termine. Per riparare solo l’aggiornatore, apri Home e scegli **Aggiornamenti software → Apri il centro aggiornamenti → Ripristino → Reinstalla System Updater**; Home e le impostazioni vengono conservati. No-root senza accesso root continua a usare l’installazione dal computer. Per aggiornare No-root con Ribbon, usa questo aggiornamento completo o il programma di installazione sul computer. Una vecchia versione autonoma di Home Updater potrebbe indicare che l’aggiornamento firmato non è disponibile.

- Se il programma di installazione indicava **Root (sperimentale)**, salta gli aggiornamenti dal TV e la configurazione di System Updater. Per cambiare versione devi reinstallare Root dal computer. Conferma **Reinstallare Root?** solo se accetti di perdere le impostazioni di CYTV.
- Per un’installazione standard di Root, scegli **Aggiorna tutto** solo se il pulsante è attivo e l’elenco include **Ambiente di controllo di Home**.
- Il vecchio strumento autonomo **Aggiornamento Root** aggiorna solo Home. Per aggiornare l’intera installazione standard di Root, [configura prima System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer) e poi scegli **Aggiorna Root da questo computer**.
- Usa la connessione Root salvata nel programma di installazione attuale. Per conservare le impostazioni, scegli di aggiornare anziché reinstallare. Annulla la richiesta di rimozione in sospeso solo se vuoi mantenere Home.

Se non sai quale installazione hai, l’aggiornamento non è disponibile o c’è un ripristino in sospeso, fermati. Sul computer scegli **Manutenzione → Controlla lo stato della TV** e usa la connessione salvata.
