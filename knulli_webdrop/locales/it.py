"""Italian (Italy) message catalog for KNULLI WebDrop."""

CATALOG = {
    # -- QR screen ---------------------------------------------------------
    "qr.footer.scan": "Scansiona il codice con il telefono",
    "qr.footer.scan_or_pin": "Scansiona il codice o inserisci il PIN",
    "qr.footer.back": "Premi un tasto per tornare indietro",
    "qr.pin.label": "PIN {pin}",
    "qr.fallback.open": "Apri questo indirizzo sul telefono:",
    "qr.fallback.open_ascii": "Apri questo indirizzo sul telefono:",
    "qr.error.qr_failed": "Impossibile generare il codice QR.",
    "qr.error.port_invalid": "La porta deve essere compresa tra 1 e 65535.",
    "qr.error.png_write_failed": "Impossibile scrivere il PNG: {error}",
    "qr.error.missing_pin": "PIN di KNULLI WebDrop non trovato.",
    "qr.state.no_network": "Nessuna connessione Wi-Fi",
    "qr.state.no_network_body": (
        "Collega la console a una rete Wi-Fi per mostrare l'indirizzo."
    ),
    "qr.state.port_busy": "La porta è già in uso.",
    "qr.state.port_busy_body": (
        "La porta {port} non è disponibile. Chiudi l'altra app o cambia la porta "
        "in config.json."
    ),
    "qr.state.bind_error": "Impossibile avviare il server.",
    "qr.state.bind_error_body": (
        "Impossibile aprire la porta {port} (errore {errno})."
    ),
    "qr.state.config_error": "La configurazione non è valida.",
    "qr.state.config_error_body": (
        "Controlla config.json e riapri l'app."
    ),
    "qr.state.table_error": "Elenco dei sistemi non trovato.",
    "qr.state.table_error_body": (
        "Controlla es_systems.cfg sulla console."
    ),
    "qr.state.server_error": "Il server si è fermato inaspettatamente.",
    "qr.state.server_error_body": (
        "Chiudi l'app e riaprila."
    ),
    "qr.state.screen_error_body": (
        "Verifica che SDL sia disponibile e riprova."
    ),
    "qr.state.already_open": "KNULLI WebDrop è già aperto.",
    "qr.state.already_open_body": (
        "Chiudi l'altra finestra di KNULLI WebDrop prima di riaprirlo."
    ),
    "qr.state.press_back": "Premi un tasto per tornare indietro",

    # -- Classifier --------------------------------------------------------
    "classify.no_extension": "Il file non ha un'estensione.",
    "classify.unknown_extension": (
        "L'estensione .{ext} non è elencata in es_systems.cfg."
    ),
    "classify.single_owner": "Solo {system} accetta .{ext}.",
    "classify.md_not_rom": "Un file .md non è una ROM di Mega Drive.",
    "classify.md_not_megadrive": "Un file .md non è una ROM di Mega Drive.",
    "classify.default_shared": (
        ".{ext} è accettato da più sistemi; {system} per impostazione predefinita."
    ),
    "classify.ambiguous_shared": {
        "one": ".{ext} è accettato da {count} sistema.",
        "other": ".{ext} è accettato da {count} sistemi.",
    },
    "classify.signature_header": "L'intestazione del file indica {system}.",
    "classify.no_inner_roms": (
        "L'archivio non contiene alcuna ROM riconoscibile."
    ),
    "classify.inner_mismatch": (
        "Il contenuto ({joined}) non corrisponde a nessun sistema."
    ),
    "classify.inner_single": (
        "Contiene {joined}; solo {system} accetta quel contenuto."
    ),
    "classify.inner_header": (
        "Contiene un .{ext} con intestazione di {system}."
    ),
    "classify.inner_default": "Contiene .{ext}; {system} per impostazione predefinita.",
    "classify.inner_ambiguous": {
        "one": "Contiene {joined} e {count} sistema lo accetta.",
        "other": "Contiene {joined} e {count} sistemi lo accettano.",
    },
    "classify.manual_system": "Hai scelto {system}.",
    "classify.warning.container_extract": (
        "{system} non accetta .{ext}: estrai il file e carica il suo contenuto."
    ),
    "classify.warning.container_maybe": (
        "{system} non accetta .{ext}: potrebbe non apparire."
    ),

    # -- Archives ----------------------------------------------------------
    "archive.zip.corrupt": "Il file .zip è corrotto.",
    "archive.zip.encrypted": "Il file .zip è cifrato.",
    "archive.zip.empty": "Il file .zip è vuoto.",
    "archive.zip.too_many": "Il file .zip contiene troppi file.",
    "archive.zip.too_large": "Il file .zip contiene nomi di file troppo lunghi.",
    "archive.7z.corrupt_or_encrypted": "Il file .7z è corrotto o cifrato.",
    "archive.7z.encrypted": "Il file .7z è cifrato.",
    "archive.7z.empty": "Il file .7z è vuoto.",
    "archive.7z.too_many": "Il file .7z contiene troppi file.",
    "archive.7z.too_large": "Il file .7z contiene nomi di file troppo lunghi.",
    "archive.7z.unavailable": "Questa console non può esaminare i file .7z.",
    "archive.not_archive": "Non è un archivio.",

    # -- Storage -----------------------------------------------------------
    "storage.empty_name": "Il nome è vuoto.",
    "storage.invalid_utf8": "Il nome non è UTF-8 valido.",
    "storage.name_too_long": "Il nome è troppo lungo.",
    "storage.invalid_chars": "Il nome contiene caratteri non validi.",
    "storage.dir_unreadable": "Impossibile leggere la cartella.",
    "storage.exists_file": "Esiste già un file con questo nome.",
    "storage.exists_dir": "Esiste già una cartella con questo nome.",
    "storage.cross_device": (
        "Impossibile salvare il file: la cartella temporanea si trova su un "
        "altro disco."
    ),
    "storage.save_failed": "Impossibile salvare il file.",
    "storage.not_in_source": "Il file non è più in quel sistema.",
    "storage.exists_dest": (
        "Esiste già un file con questo nome nel sistema di destinazione."
    ),
    "storage.move_failed": "Impossibile spostare il file.",

    # -- Server ------------------------------------------------------------
    "server.too_many_connections": "Troppe connessioni. Riprova.",
    "server.internal_error": "Errore interno del server.",
    "server.not_found": "Non trovato.",
    "server.invalid_request": "Richiesta non valida.",
    "server.request_interrupted": "La richiesta è stata interrotta.",
    "server.unauthorized": "Non autorizzato.",
    "server.invalid_pin": "PIN errato o scaduto.",
    "server.auth_disabled": "L'accesso con PIN è disattivato.",
    "server.rate_limited": {
        "one": "Troppi tentativi. Attendi {count} secondo.",
        "other": "Troppi tentativi. Attendi {count} secondi.",
    },
    "server.pin_locked": (
        "Troppi tentativi. Chiudi e riapri KNULLI WebDrop sulla console per "
        "ottenere un nuovo PIN."
    ),
    "server.session_expired": "La tua sessione è scaduta.",
    "server.cross_origin": "Origine non consentita.",
    "server.unsupported_media_type": "Tipo di contenuto non supportato.",
    "server.invalid_config": "Impostazione non valida.",
    "server.settings_invalid": "Impostazione non valida.",
    "server.port_read_only": (
        "La porta si imposta nel file di configurazione della console."
    ),
    "server.config_write_failed": "Impossibile salvare la configurazione.",
    "server.unknown_system": "Sistema sconosciuto.",
    "server.invalid_overwrite": "Il parametro overwrite non è valido.",
    "server.bad_overwrite": "Il parametro overwrite non è valido.",
    "server.transfer_encoding": "Transfer-Encoding non è supportato.",
    "server.missing_length": "Il caricamento non specifica la sua dimensione.",
    "server.invalid_length": "Lunghezza non valida.",
    "server.bad_length": "Lunghezza non valida.",
    "server.too_large": "Il file è troppo grande.",
    "server.file_too_large": "Il file è troppo grande.",
    "server.no_space": "Spazio libero insufficiente.",
    "server.upload_interrupted": "Il caricamento è stato interrotto.",
    "server.upload_closing": (
        "Il server si sta chiudendo e non accetta altri caricamenti."
    ),
    "server.file_already_there": "Il file è già in quel sistema.",
    "server.already_in_system": "Il file è già in quel sistema.",
    "server.es_unreachable": "EmulationStation non ha risposto.",
    "server.manual_system": "Hai scelto {system}.",
    "server.system_rejects_extension": (
        "{system} non accetta .{ext}: potrebbe non apparire."
    ),
    "server.unknown_error": "Errore interno del server.",
    "server.overloaded": "Troppe connessioni. Riprova.",
    "server.already_open": "KNULLI WebDrop è già aperto.",

    # -- Web UI: brand, header and common ---------------------------------
    "ui.brand": "KNULLI WebDrop",
    "ui.noscript": "KNULLI WebDrop richiede JavaScript.",
    "ui.header.settings": "Impostazioni",
    "ui.header.refresh": "Aggiorna elenco",
    "ui.header.logout": "Esci",
    "ui.free_space": "{size} liberi",
    "ui.header.free_space": "{size} liberi",
    "ui.common.close": "Chiudi",
    "ui.common.cancel": "Annulla",
    "ui.common.confirm": "Conferma",
    "ui.common.retry": "Riprova",
    "ui.common.done": "Fatto",
    "ui.language.label": "Lingua",
    "ui.language.es": "Español",
    "ui.language.en": "English",
    "ui.language.fr": "Français",
    "ui.language.it": "Italiano",
    "ui.language.de": "Deutsch",
    "ui.language.pt-BR": "Português (Brasil)",
    "ui.theme.label": "Tema",
    "ui.theme.button": "Tema: {name}",

    # -- Web UI: bay / drop zone ------------------------------------------
    "ui.drop.aria": "Area di rilascio dei file",
    "ui.drop.title": "Trascina qui le tue ROM o tocca per sceglierle",
    "ui.drop.subtitle": (
        "Ogni file va nel suo sistema automaticamente. Puoi sempre cambiarlo."
    ),
    "ui.drop.choose": "Scegli file",
    "ui.drop.dragging": "Rilascia per aggiungere",
    "ui.bay.title.desktop": "Trascina qui le tue ROM o scegli i file",
    "ui.bay.title.touch": "Tocca per scegliere le tue ROM",
    "ui.bay.hint": (
        "Ogni file va nel sistema giusto. Puoi cambiarlo prima o dopo il "
        "caricamento."
    ),
    "ui.bay.choose": "Scegli file",
    "ui.bay.dragging": "Rilascia per aggiungere",
    "ui.bay.systems": {
        "one": "{count} sistema",
        "other": "{count} sistemi",
    },

    # -- Web UI: tray and dock --------------------------------------------
    "ui.tray.title": "Vassoio",
    "ui.tray.aria": "File nel vassoio",
    "ui.tray.clear": "Svuota",
    "ui.tray.clear_busy": "Attendi il completamento del caricamento o dello spostamento",
    "ui.tray.empty.title": "Ancora nessun file.",
    "ui.tray.empty.hint": "Scegli le tue ROM qui sopra per prepararle.",
    "ui.tray.count": {
        "one": "{count} file",
        "other": "{count} file",
    },
    "ui.tray.cleared": "Vassoio svuotato.",
    "ui.tray.removed": "{file} rimosso dall'elenco.",
    "ui.dock.upload_one": "Carica 1 file",
    "ui.dock.upload_many": "Carica {count} file",
    "ui.dock.uploading": "Caricamento…",
    "ui.dock.moving": "Spostamento…",
    "ui.dock.comparing": "Verifica dei file…",
    "ui.dock.ready": {
        "one": "{count} pronto",
        "other": "{count} pronti",
    },
    "ui.dock.attention": {
        "one": "{count} senza sistema",
        "other": "{count} senza sistema",
    },
    "ui.dock.saved": {
        "one": "{count} salvato",
        "other": "{count} salvati",
    },
    "ui.dock.conflicts": {
        "one": "{count} conflitto",
        "other": "{count} conflitti",
    },
    "ui.dock.errors": {
        "one": "{count} errore",
        "other": "{count} errori",
    },
    "ui.dock.review": {
        "one": "{count} da controllare",
        "other": "{count} da controllare",
    },
    "ui.dock.progress": "Caricamento {done} di {total} · {percent}",
    "ui.dock.moving_progress": "Spostamento file… {percent}",
    "ui.dock.offline": "Console non raggiungibile",
    "ui.dock.busy_reason": "Attendi il completamento del caricamento o dello spostamento",
    "ui.dock.disabled.needs_system": (
        "Scegli un sistema per i file in attesa"
    ),
    "ui.dock.disabled.conflict": "Risolvi il conflitto per continuare",
    "ui.dock.disabled.errors": "Controlla gli errori per continuare",
    "ui.dock.disabled.none_ready": "Nessun file pronto",
    "ui.dock.progress.aria": "Avanzamento del caricamento",
    "ui.progress.aria": "Avanzamento del caricamento",
    "ui.progress.text": "{state}… {percent}",

    # -- Web UI: actions ---------------------------------------------------
    "ui.actions.upload": "Carica",
    "ui.actions.clear": "Pulisci",
    "ui.action.replace": "Sostituisci",
    "ui.action.skip": "Salta",
    "ui.action.retry": "Riprova",
    "ui.actions.replace": "Sostituisci",
    "ui.actions.skip": "Salta",
    "ui.actions.retry": "Riprova",
    "ui.actions.retry_move": "Riprova spostamento",
    "ui.actions.remove": "Rimuovi",
    "ui.actions.remove_file": "Rimuovi {file}",
    "ui.actions.remove_saved": "Rimuovi {file} dall'elenco",
    "ui.actions.move_companion": "Sposta anche",

    # -- Web UI: order table labels (legacy table/mobile labels) -----------
    "ui.table.file": "File",
    "ui.table.size": "Dimensione",
    "ui.table.system": "Sistema",
    "ui.table.status": "Stato",

    # -- Web UI: row states and substates ---------------------------------
    "state.clasificando": "Classificazione…",
    "state.listo": "Pronto per il caricamento",
    "state.elige-sistema": "Scegli un sistema",
    "state.elige_sistema": "Scegli un sistema",
    "state.falta-sistema": "Scegli un sistema",
    "state.subiendo": "Caricamento",
    "state.guardado": "Salvato",
    "state.revisar": "Salvato; controlla il sistema",
    "state.conflicto": "Conflitto",
    "state.error": "Errore",
    "state.omitido": "Saltato",
    "state.moviendo": "Spostamento…",
    "state.error-mover": "Impossibile spostare",
    "state.error_mover": "Impossibile spostare",
    "ui.state.clasificando": "Classificazione…",
    "ui.state.listo": "Pronto per il caricamento",
    "ui.state.elige-sistema": "Scegli un sistema",
    "ui.state.subiendo": "Caricamento",
    "ui.state.guardado": "Salvato",
    "ui.state.revisar": "Salvato; controlla il sistema",
    "ui.state.conflicto": "Conflitto",
    "ui.state.error": "Errore",
    "ui.state.omitido": "Saltato",
    "ui.state.moviendo": "Spostamento…",
    "ui.state.error-mover": "Impossibile spostare",
    "ui.badge.detected": "Rilevato",
    "ui.badge.suggested": "Suggerito",
    "ui.badge.automatic": "Automatico",
    "ui.badge.review": "Controlla",
    "ui.badge.conflict": "Conflitto",
    "ui.badge.error": "Errore",
    "ui.row.classifying": "Verifica del file…",
    "ui.row.reading_zip": "Lettura dello ZIP…",
    "ui.row.searching_system": "Ricerca del sistema…",
    "ui.row.ready": "Pronto per il caricamento",
    "ui.row.auto.preview_reason": (
        "Sembra {system}; sarà confermato al caricamento."
    ),
    "ui.row.auto.deferred_reason": (
        "Il sistema viene deciso durante l'analisi del file."
    ),
    "ui.row.auto.sevenzip_reason": (
        "I file .7z vengono analizzati sulla console al caricamento."
    ),
    "ui.row.missing_system": "Scegli un sistema",
    "ui.row.missing_system.upload422": (
        "Impossibile identificare il sistema. Scegline uno e carica di nuovo."
    ),
    "ui.row.candidates": {
        "one": "{count} sistema accetta questo file",
        "other": "{count} sistemi accettano questo file",
    },
    "ui.row.uploading": "Caricamento… {percent}",
    "ui.row.saved": "Salvato in {system}",
    "ui.row.review": "Salvato in {system}; controlla il sistema",
    "ui.row.conflict": (
        "Esiste già un file con questo nome in {system}"
    ),
    "ui.row.conflict_hint": "Se lo sostituisci, viene sovrascritto.",
    "ui.row.omitted": "Saltato",
    "ui.row.failed_check": "Impossibile verificare",
    "ui.row.failed_upload": "Impossibile caricare",
    "ui.row.moving_to": "Spostamento in {system}…",
    "ui.row.move_failed": (
        "Impossibile spostare in {dest}. È ancora in {origin}."
    ),
    "ui.row.linked": "Collegato con {files}",
    "ui.row.companion_away": "Il suo file associato è in {system}.",
    "ui.row.session_expired": (
        "Sessione scaduta. Accedi di nuovo e riprova."
    ),
    "ui.row.upload_interrupted": (
        "Caricamento interrotto. Controlla la connessione e riprova."
    ),
    "ui.row.check_interrupted": (
        "Impossibile verificare. Controlla la connessione e riprova."
    ),
    "ui.row.no_space": "Spazio insufficiente. Restano {free}.",
    "ui.row.too_large": "Il file supera la dimensione massima consentita.",
    "ui.row.archive_error": (
        "Impossibile leggere l'archivio."
    ),
    "ui.row.archive_error_hint": (
        "Puoi scegliere un sistema manualmente o rimuovere il file."
    ),
    "ui.row.preview_confirm": "Sarà confermato al caricamento",
    "ui.row.preview_pending_header": (
        "Deciso al caricamento (in base all'intestazione)"
    ),
    "ui.row.preview_fallback": (
        "Impossibile leggere l'indice ZIP; sarà deciso al caricamento."
    ),
    "ui.row.preview_changed": (
        "Salvato in {system}; l'anteprima indicava {preview}."
    ),
    "ui.row.move_conflict": (
        "Esiste già un file in {system}. Scegli un altro sistema."
    ),
    "ui.system.label": "Sistema",
    "ui.system.choose": "Scegli sistema",
    "ui.system.choose_for": (
        "Cambia sistema per {file}. Sistema attuale: {system}"
    ),
    "ui.system.change_saved_for": (
        "Cambia sistema per {file}. Salvato in {system}"
    ),
    "ui.system.auto": "Automatico",
    "ui.system.auto_sub": "Deciso al caricamento",
    "ui.system.searching": "Ricerca del sistema…",
    "ui.system.reading_zip": "Lettura dello ZIP…",
    "ui.note.remembered": "La tua scelta precedente",
    "ui.note.companion": "Il suo file associato è in {system}.",
    "ui.note.system_applied": {
        "one": "Sistema applicato a {file} e a {count} file collegato",
        "other": "Sistema applicato a {file} e a {count} file collegati",
    },

    # -- Web UI: system picker --------------------------------------------
    "ui.picker.title": "Scegli un sistema",
    "ui.picker.aria": "Scegli un sistema",
    "ui.picker.heading": "Scegli sistema",
    "ui.picker.context": "Per {file}",
    "ui.picker.auto_note": (
        "Automatico: la console decide il sistema al caricamento"
    ),
    "ui.picker.search": "Cerca sistemi…",
    "ui.picker.search_aria": "Cerca sistemi",
    "ui.picker.search_placeholder": "Nome, sigla o estensione",
    "ui.picker.search_hint": (
        "Filtra per nome, sigla o estensione."
    ),
    "ui.picker.clear_search": "Cancella ricerca",
    "ui.picker.close": "Chiudi",
    "ui.picker.automatic": "Automatico",
    "ui.picker.automatic_meta": "Deciso al caricamento",
    "ui.picker.suggested": "Suggeriti",
    "ui.picker.recent": "Recenti",
    "ui.picker.all": "Tutti i sistemi",
    "ui.picker.results": "Risultati",
    "ui.picker.current": "Attuale",
    "ui.picker.selected": "Selezionato",
    "ui.picker.selected_live": "{system} selezionato",
    "ui.picker.empty": "Nessun sistema trovato.",
    "ui.picker.empty_title": "Nessun sistema corrisponde a «{q}».",
    "ui.picker.empty_hint": (
        "Prova con il nome, una sigla o un'estensione (ad esempio «snes» o "
        "«.sfc»)."
    ),
    "ui.picker.empty_show_all": "Mostra tutti i sistemi",
    "ui.picker.no_results": "Nessun risultato",
    "ui.picker.count": {
        "one": "{count} sistema",
        "other": "{count} sistemi",
    },
    "ui.picker.candidates_more": {
        "one": "{count} sistema accetta questo file; ne mostra 5.",
        "other": "{count} sistemi accettano questo file; ne mostra 5.",
    },
    "ui.picker.linked_note": "Cambierà anche: {files}",
    "ui.select.placeholder": "Scegli un sistema…",
    "ui.select.auto": "Deciso al caricamento",
    "ui.select.suggested": "Suggeriti",
    "ui.select.all": "Tutti",

    # -- Web UI: PIN login -------------------------------------------------
    "ui.login.heading": "Accesso",
    "ui.login.title": "Collega la tua console",
    "ui.login.lead": "Inserisci il PIN mostrato sulla console.",
    "ui.login.label": (
        "Inserisci il PIN di 6 cifre mostrato sulla console in "
        "Tools → KNULLI WebDrop."
    ),
    "ui.login.pin_label": "PIN di 6 cifre",
    "ui.login.hint": (
        "Solo numeri; puoi incollare il PIN con gli spazi."
    ),
    "ui.login.pin_hint": "Solo numeri, ad esempio 482913.",
    "ui.login.submit": "Accedi",
    "ui.login.checking": "Verifica…",
    "ui.login.submitting": "Verifica del PIN…",
    "ui.login.success": "Accesso eseguito.",
    "ui.login.format_error": "Inserisci le 6 cifre del PIN.",
    "ui.login.missing": "Inserisci le 6 cifre del PIN.",
    "ui.login.invalid": (
        "PIN errato o scaduto. Apri Tools → KNULLI WebDrop sulla console per "
        "vedere il PIN attuale."
    ),
    "ui.login.wrong": (
        "PIN errato. Controlla le 6 cifre mostrate sulla console."
    ),
    "ui.login.rate_limited": {
        "one": "Troppi tentativi. Attendi {count} secondo.",
        "other": "Troppi tentativi. Attendi {count} secondi.",
    },
    "ui.login.too_many": (
        "Troppi tentativi. Attendi {seconds} s prima di riprovare."
    ),
    "ui.login.can_retry": "Puoi riprovare.",
    "ui.login.locked": (
        "Troppi tentativi. Chiudi e riapri KNULLI WebDrop sulla console per "
        "ottenere un nuovo PIN."
    ),
    "ui.login.rate_wait": (
        "Troppi tentativi. Attendi qualche minuto prima di riprovare."
    ),
    "ui.login.session_expired": (
        "La tua sessione è scaduta. Inserisci il PIN mostrato sulla console."
    ),
    "ui.login.session_expired_long": (
        "La tua sessione è scaduta. Inserisci il PIN mostrato sulla console "
        "per continuare."
    ),
    "ui.login.network": "Impossibile connettersi alla console.",
    "ui.login.network_long": (
        "Impossibile raggiungere la console. Controlla il Wi-Fi. Se l'app è "
        "chiusa, apri Tools → KNULLI WebDrop sulla console."
    ),
    "ui.login.server_stopped": (
        "KNULLI WebDrop non è in esecuzione. Apri Tools → KNULLI WebDrop sulla "
        "console per avviarlo."
    ),
    "ui.login.instructions": (
        "Sulla console, apri Tools → KNULLI WebDrop: il PIN di 6 cifre "
        "compare sotto il codice QR."
    ),
    "ui.login.scan_alternative": (
        "Puoi anche scansionare il codice QR con la fotocamera."
    ),
    "ui.login.logout": "Esci su questo dispositivo",
    "ui.login.logout_busy": (
        "Attendi il completamento dei caricamenti prima di uscire."
    ),
    "ui.login.logged_out": "Sessione chiusa.",

    # -- Web UI: settings --------------------------------------------------
    "ui.settings.open": "Apri impostazioni",
    "ui.settings.heading": "Impostazioni",
    "ui.settings.close": "Chiudi",
    "ui.settings.done": "Fatto",
    "ui.settings.save": "Salva",
    "ui.settings.saved": "Impostazioni salvate.",
    "ui.settings.save_error": "Impossibile salvare le impostazioni.",
    "ui.settings.invalid": "Impostazione non valida.",
    "ui.settings.language": "Lingua",
    "ui.settings.language_browser": "Lingua in questo browser",
    "ui.settings.language_console": (
        "Lingua della console e del codice QR"
    ),
    "ui.settings.language_console_note": (
        "Si applica allo schermo della console la prossima volta che apri l'app."
    ),
    "ui.settings.theme": "Tema",
    "ui.settings.theme_note": (
        "Il tema si applica subito sul web e sullo schermo della console la "
        "prossima volta che apri l'app."
    ),
    "ui.settings.theme_name.cyberpunk": "Cyberpunk",
    "ui.settings.theme_name.matrix": "Matrix",
    "ui.settings.theme_name.amber_crt": "Amber CRT",
    "ui.settings.theme_name.synthwave": "Synthwave",
    "ui.settings.theme_name.game_boy": "Game Boy",
    "ui.settings.theme_name.knulli": "Knulli",
    "ui.theme.cyberpunk": "Cyberpunk",
    "ui.theme.matrix": "Matrix",
    "ui.theme.amber_crt": "Amber CRT",
    "ui.theme.synthwave": "Synthwave",
    "ui.theme.game_boy": "Game Boy",
    "ui.theme.knulli": "Knulli",
    "ui.settings.security": "Sicurezza",
    "ui.settings.pin_section": "PIN di accesso",
    "ui.settings.pin_toggle": "Richiedi un PIN all'apertura dell'app",
    "ui.settings.pin_toggle_short": "Richiedi un PIN alla connessione",
    "ui.settings.pin_off_warning": (
        "Il PIN è disattivato. Chiunque su questa rete può caricare file e "
        "cambiare le impostazioni mentre l'app è aperta."
    ),
    "ui.settings.pin_on_info": (
        "Il PIN cambia ogni volta che apri l'app e viene mostrato sulla console."
    ),
    "ui.settings.pin_off_help": (
        "Disattivato: chiunque sulla tua rete Wi-Fi può usare WebDrop mentre "
        "l'app è aperta sulla console."
    ),
    "ui.settings.pin_on_help": (
        "Attivato: la console mostra un PIN di 6 cifre ogni volta che apri l'app."
    ),
    "ui.settings.pin_enable_warn": (
        "Se lo attivi, la console mostrerà un PIN di 6 cifre ogni volta che "
        "apri KNULLI WebDrop. I dispositivi collegati dovranno inserire il nuovo "
        "PIN la prossima volta."
    ),
    "ui.settings.pin_disable_warn": (
        "Se lo disattivi, chiunque sulla tua rete Wi-Fi potrà aprire WebDrop e "
        "caricare file senza PIN mentre l'app è aperta sulla console."
    ),
    "ui.settings.pin_next_activation": (
        "La modifica si applica la prossima volta che apri Tools → KNULLI WebDrop."
    ),
    "ui.settings.pin_enable_confirm": "Attiva PIN",
    "ui.settings.pin_disable_confirm": "Disattiva PIN",
    "ui.settings.pin_enabled": "PIN attivato.",
    "ui.settings.pin_disabled": "PIN disattivato.",
    "ui.settings.cancel": "Annulla",
    "ui.settings.confirm": "Conferma",
    "ui.settings.server": "Server",
    "ui.settings.server_status": "Stato",
    "ui.settings.server_status_value": (
        "Attivo mentre KNULLI WebDrop è aperto sulla console"
    ),
    "ui.settings.port": "Porta",
    "ui.settings.port_note": (
        "La porta si imposta nel file di configurazione della console. Riavvia "
        "l'app per applicare le modifiche."
    ),
    "ui.settings.server_mode": "Modalità",
    "ui.settings.mode_always_on": "Sempre attivo",
    "ui.settings.mode_on_demand": "Su richiesta",
    "ui.settings.idle_timeout": "Arresta dopo inattività (minuti)",
    "ui.settings.server_status_label": "Stato del server",
    "ui.settings.running": "In esecuzione",
    "ui.settings.stopped": "Arrestato",
    "ui.settings.stop_server": "Arresta server",
    "ui.settings.restart_required": (
        "Alcune modifiche si applicano al riavvio dell'app."
    ),
    "ui.settings.refresh": "Ricarica elenco giochi",
    "ui.settings.refreshing": "Ricaricamento…",
    "ui.settings.refresh_done": "Elenco giochi aggiornato.",
    "ui.settings.refresh_busy": (
        "Attendi il completamento dei caricamenti prima di ricaricare."
    ),
    "ui.settings.session": "Sessione",
    "ui.settings.logout": "Esci su questo dispositivo",
    "ui.settings.logout_busy": (
        "Attendi il completamento dei caricamenti prima di uscire."
    ),
    "ui.settings.logout_done": "Sessione chiusa.",
    "ui.settings.version": "Versione {version}",
    "ui.settings.busy": (
        "Attendi il completamento del caricamento o dello spostamento"
    ),

    # -- Web UI: offline ---------------------------------------------------
    "ui.offline.title": "Console non raggiungibile",
    "ui.offline.body": (
        "Controlla che la console sia accesa e sulla stessa rete Wi-Fi. Per "
        "attivare WebDrop, apri Tools → KNULLI WebDrop sulla console. Il server "
        "si arresta quando chiudi quella schermata."
    ),
    "ui.offline.wifi": "Il tuo dispositivo non è connesso al Wi-Fi.",
    "ui.offline.retry": "Riprova",
    "ui.offline.reconnect": "Riprova connessione",
    "ui.offline.retrying": "Verifica della connessione…",
    "ui.offline.restored": "Connessione ripristinata.",
    "ui.offline.lost_title": "Connessione alla console interrotta.",
    "ui.offline.lost_body": (
        "Se l'app è chiusa, riapri Tools → KNULLI WebDrop sulla console."
    ),
    "ui.offline.cannot_reach": "Impossibile connettersi alla console.",

    # -- Web UI: notices, errors and live announcements --------------------
    "ui.notice.list_updated": "Elenco aggiornato",
    "ui.notice.moved": "Spostato in {system}.",
    "ui.notice.removed": "{file} rimosso dall'elenco.",
    "ui.notice.cleared": "Vassoio svuotato.",
    "ui.notice.moved_to": "{file} spostato in {system}.",
    "ui.notice.system_selected": "{system} selezionato.",
    "ui.error.missing_result": "Il server non ha restituito alcun risultato.",
    "ui.error.unauthorized": "Non autorizzato.",
    "ui.error.http": "Errore {status}.",
    "ui.error.network": "Impossibile connettersi alla console.",
    "ui.error.server_stopped": (
        "KNULLI WebDrop non è in esecuzione. Apri Tools → KNULLI WebDrop sulla "
        "console per avviarlo."
    ),
    "ui.error.es_down": (
        "EmulationStation non ha risposto: il gioco apparirà dopo una nuova "
        "scansione."
    ),
    "ui.error.offline": "Impossibile connettersi alla console.",
    "ui.es.unavailable": (
        "EmulationStation non ha risposto; il gioco apparirà dopo "
        "l'aggiornamento dell'elenco."
    ),
    "ui.live.lang_changed": "Lingua cambiata in italiano.",
    "ui.live.theme_changed": "Tema {name} applicato.",
    "ui.live.batch_start": {
        "one": "Caricamento di {count} file.",
        "other": "Caricamento di {count} file.",
    },
    "ui.live.batch_done": (
        "Caricamento completato: {saved} salvati, {failed} non riusciti."
    ),
    "ui.live.cleared": "Vassoio svuotato.",
    "ui.live.removed": "{file} rimosso dall'elenco.",
    "ui.live.selected": "{system} selezionato.",
    "ui.live.moved": "{file} spostato in {system}.",
    "ui.live.system_applied": {
        "one": "Sistema applicato a {file} e a {count} file collegato",
        "other": "Sistema applicato a {file} e a {count} file collegati",
    },
    "ui.live.upload_done": "{file} salvato in {system}",
    "ui.live.conflict": "Conflitto in {file}: esiste già in {system}",
    "ui.live.upload_failed": "Impossibile caricare {file}",
    "ui.live.move_failed": "Impossibile spostare {file} in {system}",
    "ui.live.session_started": "Accesso eseguito.",
    "ui.live.session_ended": "Sessione chiusa.",
}
