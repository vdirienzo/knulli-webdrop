"""German (Germany) catalog for KNULLI WebDrop."""

CATALOG = {
    # -- QR screen ---------------------------------------------------------
    "qr.footer.scan": "Scanne den Code mit deinem Handy",
    "qr.footer.scan_or_pin": "Scanne den Code oder gib die PIN ein",
    "qr.footer.back": "Drücke eine beliebige Taste zum Zurückkehren",
    "qr.pin.label": "PIN {pin}",
    "qr.fallback.open": "Öffne diese Adresse auf deinem Handy:",
    "qr.fallback.open_ascii": "Oeffne diese Adresse auf deinem Handy:",
    "qr.error.qr_failed": "QR-Code konnte nicht erstellt werden.",
    "qr.error.port_invalid": "Der Port muss zwischen 1 und 65535 liegen.",
    "qr.error.png_write_failed": "PNG konnte nicht geschrieben werden: {error}",
    "qr.error.missing_pin": "Die PIN von KNULLI WebDrop wurde nicht gefunden.",
    "qr.state.no_network": "Keine Wi-Fi-Verbindung",
    "qr.state.no_network_body": (
        "Verbinde die Konsole mit einem Wi-Fi-Netzwerk, um die Adresse "
        "anzuzeigen."
    ),
    "qr.state.port_busy": "Der Port wird bereits verwendet.",
    "qr.state.port_busy_body": (
        "Port {port} ist nicht verfügbar. Schließe die andere App oder ändere "
        "den Port in config.json."
    ),
    "qr.state.bind_error": "Der Server konnte nicht gestartet werden.",
    "qr.state.bind_error_body": (
        "Port {port} konnte nicht geöffnet werden (Fehler {errno})."
    ),
    "qr.state.config_error": "Die Konfiguration ist ungültig.",
    "qr.state.config_error_body": (
        "Prüfe config.json und öffne die App erneut."
    ),
    "qr.state.table_error": "Die Systemliste wurde nicht gefunden.",
    "qr.state.table_error_body": (
        "Prüfe es_systems.cfg auf der Konsole."
    ),
    "qr.state.server_error": "Der Server wurde unerwartet beendet.",
    "qr.state.server_error_body": (
        "Schließe die App und öffne sie erneut."
    ),
    "qr.state.screen_error_body": (
        "Prüfe, ob SDL verfügbar ist, und versuche es erneut."
    ),
    "qr.state.already_open": "KNULLI WebDrop ist bereits geöffnet.",
    "qr.state.already_open_body": (
        "Schließe das andere Fenster von KNULLI WebDrop, bevor du es erneut "
        "öffnest."
    ),
    "qr.state.press_back": "Drücke eine beliebige Taste zum Zurückkehren",

    # -- Classifier --------------------------------------------------------
    "classify.no_extension": "Die Datei hat keine Erweiterung.",
    "classify.unknown_extension": (
        "Die Erweiterung .{ext} steht nicht in es_systems.cfg."
    ),
    "classify.single_owner": "Nur {system} akzeptiert .{ext}.",
    "classify.md_not_rom": "Eine .md-Datei ist keine Mega-Drive-ROM.",
    "classify.md_not_megadrive": "Eine .md-Datei ist keine Mega-Drive-ROM.",
    "classify.default_shared": (
        ".{ext} wird von mehreren Systemen akzeptiert; standardmäßig {system}."
    ),
    "classify.ambiguous_shared": {
        "one": ".{ext} wird von {count} System akzeptiert.",
        "other": ".{ext} wird von {count} Systemen akzeptiert.",
    },
    "classify.signature_header": "Der Dateikopf weist auf {system} hin.",
    "classify.no_inner_roms": (
        "Das Archiv enthält keine erkennbare ROM."
    ),
    "classify.inner_mismatch": (
        "Der Inhalt ({joined}) passt zu keinem System."
    ),
    "classify.inner_single": (
        "Enthält {joined}; nur {system} akzeptiert diesen Inhalt."
    ),
    "classify.inner_header": (
        "Enthält eine .{ext}-Datei mit dem Dateikopf von {system}."
    ),
    "classify.inner_default": "Enthält .{ext}; standardmäßig {system}.",
    "classify.inner_ambiguous": {
        "one": "Enthält {joined} und {count} System akzeptiert es.",
        "other": "Enthält {joined} und {count} Systeme akzeptieren es.",
    },
    "classify.manual_system": "Du hast {system} gewählt.",
    "classify.warning.container_extract": (
        "{system} akzeptiert .{ext} nicht: Entpacke die Datei und lade ihren "
        "Inhalt hoch."
    ),
    "classify.warning.container_maybe": (
        "{system} akzeptiert .{ext} nicht: Möglicherweise wird sie nicht "
        "angezeigt."
    ),

    # -- Archives ----------------------------------------------------------
    "archive.zip.corrupt": "Die .zip-Datei ist beschädigt.",
    "archive.zip.encrypted": "Die .zip-Datei ist verschlüsselt.",
    "archive.zip.empty": "Die .zip-Datei ist leer.",
    "archive.zip.too_many": "Die .zip-Datei enthält zu viele Dateien.",
    "archive.zip.too_large": "Die .zip-Datei hat zu lange Dateinamen.",
    "archive.7z.corrupt_or_encrypted": (
        "Die .7z-Datei ist beschädigt oder verschlüsselt."
    ),
    "archive.7z.encrypted": "Die .7z-Datei ist verschlüsselt.",
    "archive.7z.empty": "Die .7z-Datei ist leer.",
    "archive.7z.too_many": "Die .7z-Datei enthält zu viele Dateien.",
    "archive.7z.too_large": "Die .7z-Datei hat zu lange Dateinamen.",
    "archive.7z.unavailable": "Diese Konsole kann .7z-Dateien nicht prüfen.",
    "archive.not_archive": "Das ist kein Archiv.",

    # -- Storage -----------------------------------------------------------
    "storage.empty_name": "Der Name ist leer.",
    "storage.invalid_utf8": "Der Name ist kein gültiges UTF-8.",
    "storage.name_too_long": "Der Name ist zu lang.",
    "storage.invalid_chars": "Der Name enthält ungültige Zeichen.",
    "storage.dir_unreadable": "Der Ordner konnte nicht gelesen werden.",
    "storage.exists_file": "Eine Datei mit diesem Namen existiert bereits.",
    "storage.exists_dir": "Ein Ordner mit diesem Namen existiert bereits.",
    "storage.cross_device": (
        "Datei konnte nicht gespeichert werden: Der temporäre Ordner liegt "
        "auf einem anderen Laufwerk."
    ),
    "storage.save_failed": "Die Datei konnte nicht gespeichert werden.",
    "storage.not_in_source": "Die Datei ist nicht mehr in diesem System.",
    "storage.exists_dest": (
        "Eine Datei mit diesem Namen existiert bereits im Zielsystem."
    ),
    "storage.move_failed": "Die Datei konnte nicht verschoben werden.",

    # -- Server ------------------------------------------------------------
    "server.too_many_connections": "Zu viele Verbindungen. Versuche es erneut.",
    "server.internal_error": "Interner Serverfehler.",
    "server.not_found": "Nicht gefunden.",
    "server.invalid_request": "Ungültige Anfrage.",
    "server.request_interrupted": "Die Anfrage wurde unterbrochen.",
    "server.unauthorized": "Nicht autorisiert.",
    "server.invalid_pin": "Falsche oder abgelaufene PIN.",
    "server.auth_disabled": "Die PIN-Anmeldung ist deaktiviert.",
    "server.rate_limited": {
        "one": "Zu viele Versuche. Warte {count} Sekunde.",
        "other": "Zu viele Versuche. Warte {count} Sekunden.",
    },
    "server.pin_locked": (
        "Zu viele Versuche. Schließe KNULLI WebDrop auf der Konsole und "
        "öffne es erneut, um eine neue PIN zu erhalten."
    ),
    "server.session_expired": "Deine Sitzung ist abgelaufen.",
    "server.cross_origin": "Ursprung nicht erlaubt.",
    "server.unsupported_media_type": "Nicht unterstützter Inhaltstyp.",
    "server.invalid_config": "Ungültige Einstellung.",
    "server.settings_invalid": "Ungültige Einstellung.",
    "server.port_read_only": (
        "Der Port wird in der Konfigurationsdatei der Konsole festgelegt."
    ),
    "server.config_write_failed": (
        "Die Konfiguration konnte nicht gespeichert werden."
    ),
    "server.unknown_system": "Unbekanntes System.",
    "server.invalid_overwrite": "Der Parameter overwrite ist ungültig.",
    "server.bad_overwrite": "Der Parameter overwrite ist ungültig.",
    "server.transfer_encoding": "Transfer-Encoding wird nicht unterstützt.",
    "server.missing_length": "Der Upload gibt seine Größe nicht an.",
    "server.invalid_length": "Ungültige Länge.",
    "server.bad_length": "Ungültige Länge.",
    "server.too_large": "Die Datei ist zu groß.",
    "server.file_too_large": "Die Datei ist zu groß.",
    "server.no_space": "Nicht genügend freier Speicherplatz.",
    "server.upload_interrupted": "Der Upload wurde unterbrochen.",
    "server.upload_closing": (
        "Der Server wird beendet und akzeptiert keine weiteren Uploads."
    ),
    "server.file_already_there": "Die Datei ist bereits in diesem System.",
    "server.already_in_system": "Die Datei ist bereits in diesem System.",
    "server.es_unreachable": "EmulationStation hat nicht geantwortet.",
    "server.manual_system": "Du hast {system} gewählt.",
    "server.system_rejects_extension": (
        "{system} akzeptiert .{ext} nicht: Möglicherweise wird sie nicht "
        "angezeigt."
    ),
    "server.unknown_error": "Interner Serverfehler.",
    "server.overloaded": "Zu viele Verbindungen. Versuche es erneut.",
    "server.already_open": "KNULLI WebDrop ist bereits geöffnet.",

    # -- Web UI: brand, header and common ---------------------------------
    "ui.brand": "KNULLI WebDrop",
    "ui.noscript": "KNULLI WebDrop benötigt JavaScript.",
    "ui.header.settings": "Einstellungen",
    "ui.header.refresh": "Liste aktualisieren",
    "ui.header.logout": "Abmelden",
    "ui.free_space": "{size} frei",
    "ui.header.free_space": "{size} frei",
    "ui.common.close": "Schließen",
    "ui.common.cancel": "Abbrechen",
    "ui.common.confirm": "Bestätigen",
    "ui.common.retry": "Erneut versuchen",
    "ui.common.done": "Fertig",
    "ui.language.label": "Sprache",
    "ui.language.es": "Español",
    "ui.language.en": "English",
    "ui.language.fr": "Français",
    "ui.language.it": "Italiano",
    "ui.language.de": "Deutsch",
    "ui.language.pt-BR": "Português (Brasil)",
    "ui.theme.label": "Design",
    "ui.theme.button": "Design: {name}",

    # -- Web UI: bay / drop zone ------------------------------------------
    "ui.drop.aria": "Bereich zum Ablegen von Dateien",
    "ui.drop.title": "Ziehe deine ROMs hierher oder tippe zum Auswählen",
    "ui.drop.subtitle": (
        "Jede Datei wird automatisch ihrem System zugeordnet. Du kannst die "
        "Zuordnung jederzeit ändern."
    ),
    "ui.drop.choose": "Dateien auswählen",
    "ui.drop.dragging": "Zum Hinzufügen loslassen",
    "ui.bay.title.desktop": "Ziehe deine ROMs hierher oder wähle Dateien aus",
    "ui.bay.title.touch": "Tippe, um deine ROMs auszuwählen",
    "ui.bay.hint": (
        "Jede Datei landet im richtigen System. Du kannst die Zuordnung vor "
        "oder nach dem Hochladen ändern."
    ),
    "ui.bay.choose": "Dateien auswählen",
    "ui.bay.dragging": "Zum Hinzufügen loslassen",
    "ui.bay.systems": {
        "one": "{count} System",
        "other": "{count} Systeme",
    },

    # -- Web UI: tray and dock --------------------------------------------
    "ui.tray.title": "Ablage",
    "ui.tray.aria": "Dateien in der Ablage",
    "ui.tray.clear": "Leeren",
    "ui.tray.clear_busy": "Warte, bis Upload oder Verschieben abgeschlossen ist",
    "ui.tray.empty.title": "Noch keine Dateien.",
    "ui.tray.empty.hint": "Wähle oben deine ROMs aus, um sie vorzubereiten.",
    "ui.tray.count": {
        "one": "{count} Datei",
        "other": "{count} Dateien",
    },
    "ui.tray.cleared": "Ablage geleert.",
    "ui.tray.removed": "{file} aus der Liste entfernt.",
    "ui.dock.upload_one": "1 Datei hochladen",
    "ui.dock.upload_many": "{count} Dateien hochladen",
    "ui.dock.uploading": "Wird hochgeladen…",
    "ui.dock.moving": "Wird verschoben…",
    "ui.dock.comparing": "Dateien werden geprüft…",
    "ui.dock.ready": {
        "one": "{count} bereit",
        "other": "{count} bereit",
    },
    "ui.dock.attention": {
        "one": "{count} braucht ein System",
        "other": "{count} brauchen ein System",
    },
    "ui.dock.saved": {
        "one": "{count} gespeichert",
        "other": "{count} gespeichert",
    },
    "ui.dock.conflicts": {
        "one": "{count} Konflikt",
        "other": "{count} Konflikte",
    },
    "ui.dock.errors": {
        "one": "{count} Fehler",
        "other": "{count} Fehler",
    },
    "ui.dock.review": {
        "one": "{count} zu prüfen",
        "other": "{count} zu prüfen",
    },
    "ui.dock.progress": "Hochladen {done} von {total} · {percent}",
    "ui.dock.moving_progress": "Datei wird verschoben… {percent}",
    "ui.dock.offline": "Keine Verbindung zur Konsole",
    "ui.dock.busy_reason": "Warte, bis Upload oder Verschieben abgeschlossen ist",
    "ui.dock.disabled.needs_system": (
        "Wähle ein System für die wartenden Dateien"
    ),
    "ui.dock.disabled.conflict": "Löse den Konflikt, um fortzufahren",
    "ui.dock.disabled.errors": "Prüfe die Fehler, um fortzufahren",
    "ui.dock.disabled.none_ready": "Keine Dateien bereit",
    "ui.dock.progress.aria": "Upload-Fortschritt",
    "ui.progress.aria": "Upload-Fortschritt",
    "ui.progress.text": "{state}… {percent}",

    # -- Web UI: actions ---------------------------------------------------
    "ui.actions.upload": "Hochladen",
    "ui.actions.clear": "Leeren",
    "ui.action.replace": "Ersetzen",
    "ui.action.skip": "Überspringen",
    "ui.action.retry": "Erneut versuchen",
    "ui.actions.replace": "Ersetzen",
    "ui.actions.skip": "Überspringen",
    "ui.actions.retry": "Erneut versuchen",
    "ui.actions.retry_move": "Verschieben erneut versuchen",
    "ui.actions.remove": "Entfernen",
    "ui.actions.remove_file": "{file} entfernen",
    "ui.actions.remove_saved": "{file} aus der Liste entfernen",
    "ui.actions.move_companion": "Auch verschieben",

    # -- Web UI: order table labels (legacy table/mobile labels) -----------
    "ui.table.file": "Datei",
    "ui.table.size": "Größe",
    "ui.table.system": "System",
    "ui.table.status": "Status",

    # -- Web UI: row states and substates ---------------------------------
    "state.clasificando": "Wird klassifiziert…",
    "state.listo": "Bereit zum Hochladen",
    "state.elige-sistema": "Wähle ein System",
    "state.elige_sistema": "Wähle ein System",
    "state.falta-sistema": "Systemauswahl fehlt",
    "state.subiendo": "Wird hochgeladen",
    "state.guardado": "Gespeichert",
    "state.revisar": "Gespeichert; System prüfen",
    "state.conflicto": "Konflikt",
    "state.error": "Fehler",
    "state.omitido": "Übersprungen",
    "state.moviendo": "Wird verschoben…",
    "state.error-mover": "Verschieben fehlgeschlagen",
    "state.error_mover": "Verschieben fehlgeschlagen",
    "ui.state.clasificando": "Wird klassifiziert…",
    "ui.state.listo": "Bereit zum Hochladen",
    "ui.state.elige-sistema": "Wähle ein System",
    "ui.state.subiendo": "Wird hochgeladen",
    "ui.state.guardado": "Gespeichert",
    "ui.state.revisar": "Gespeichert; System prüfen",
    "ui.state.conflicto": "Konflikt",
    "ui.state.error": "Fehler",
    "ui.state.omitido": "Übersprungen",
    "ui.state.moviendo": "Wird verschoben…",
    "ui.state.error-mover": "Verschieben fehlgeschlagen",
    "ui.badge.detected": "Erkannt",
    "ui.badge.suggested": "Vorgeschlagen",
    "ui.badge.automatic": "Automatisch",
    "ui.badge.review": "Prüfen",
    "ui.badge.conflict": "Konflikt",
    "ui.badge.error": "Fehler",
    "ui.row.classifying": "Datei wird geprüft…",
    "ui.row.reading_zip": "ZIP wird gelesen…",
    "ui.row.searching_system": "System wird gesucht…",
    "ui.row.ready": "Bereit zum Hochladen",
    "ui.row.auto.preview_reason": (
        "Sieht nach {system} aus; wird beim Hochladen bestätigt."
    ),
    "ui.row.auto.deferred_reason": (
        "Das System wird bei der Analyse der Datei festgelegt."
    ),
    "ui.row.auto.sevenzip_reason": (
        ".7z-Dateien werden beim Hochladen auf der Konsole analysiert."
    ),
    "ui.row.missing_system": "Wähle ein System",
    "ui.row.missing_system.upload422": (
        "Das System konnte nicht ermittelt werden. Wähle eines aus und lade "
        "erneut hoch."
    ),
    "ui.row.candidates": {
        "one": "{count} System akzeptiert diese Datei",
        "other": "{count} Systeme akzeptieren diese Datei",
    },
    "ui.row.uploading": "Wird hochgeladen… {percent}",
    "ui.row.saved": "In {system} gespeichert",
    "ui.row.review": "In {system} gespeichert; System prüfen",
    "ui.row.conflict": (
        "Eine Datei mit diesem Namen existiert bereits in {system}"
    ),
    "ui.row.conflict_hint": "Beim Ersetzen wird sie überschrieben.",
    "ui.row.omitted": "Übersprungen",
    "ui.row.failed_check": "Prüfung fehlgeschlagen",
    "ui.row.failed_upload": "Hochladen fehlgeschlagen",
    "ui.row.moving_to": "Wird nach {system} verschoben…",
    "ui.row.move_failed": (
        "Verschieben nach {dest} fehlgeschlagen. Datei bleibt in {origin}."
    ),
    "ui.row.linked": "Mit {files} verknüpft",
    "ui.row.companion_away": "Der zugehörige Partner ist in {system}.",
    "ui.row.session_expired": (
        "Sitzung abgelaufen. Melde dich erneut an und versuche es noch einmal."
    ),
    "ui.row.upload_interrupted": (
        "Upload unterbrochen. Prüfe die Verbindung und versuche es erneut."
    ),
    "ui.row.check_interrupted": (
        "Prüfung fehlgeschlagen. Prüfe die Verbindung und versuche es erneut."
    ),
    "ui.row.no_space": "Nicht genügend Speicherplatz. {free} frei.",
    "ui.row.too_large": "Die Datei überschreitet die maximal zulässige Größe.",
    "ui.row.archive_error": (
        "Das Archiv konnte nicht gelesen werden."
    ),
    "ui.row.archive_error_hint": (
        "Du kannst ein System manuell auswählen oder die Datei entfernen."
    ),
    "ui.row.preview_confirm": "Wird beim Hochladen bestätigt",
    "ui.row.preview_pending_header": (
        "Wird beim Hochladen entschieden (anhand des Dateikopfs)"
    ),
    "ui.row.preview_fallback": (
        "ZIP-Index konnte nicht gelesen werden; wird beim Hochladen "
        "entschieden."
    ),
    "ui.row.preview_changed": (
        "In {system} gespeichert; die Vorschau sagte {preview}."
    ),
    "ui.row.move_conflict": (
        "In {system} existiert bereits eine Datei. Wähle ein anderes System."
    ),
    "ui.system.label": "System",
    "ui.system.choose": "System auswählen",
    "ui.system.choose_for": (
        "System für {file} ändern. Aktuelles System: {system}"
    ),
    "ui.system.change_saved_for": (
        "System für {file} ändern. Gespeichert in {system}"
    ),
    "ui.system.auto": "Automatisch",
    "ui.system.auto_sub": "Wird beim Hochladen entschieden",
    "ui.system.searching": "System wird gesucht…",
    "ui.system.reading_zip": "ZIP wird gelesen…",
    "ui.note.remembered": "Deine vorherige Auswahl",
    "ui.note.companion": "Der zugehörige Partner ist in {system}.",
    "ui.note.system_applied": {
        "one": "System auf {file} und {count} verknüpfte Datei angewendet",
        "other": "System auf {file} und {count} verknüpfte Dateien angewendet",
    },

    # -- Web UI: system picker --------------------------------------------
    "ui.picker.title": "System auswählen",
    "ui.picker.aria": "System auswählen",
    "ui.picker.heading": "System auswählen",
    "ui.picker.context": "Für {file}",
    "ui.picker.auto_note": (
        "Automatisch: Die Konsole bestimmt das System beim Hochladen"
    ),
    "ui.picker.search": "Systeme suchen…",
    "ui.picker.search_aria": "Systeme suchen",
    "ui.picker.search_placeholder": "Name, Kürzel oder Erweiterung",
    "ui.picker.search_hint": (
        "Nach Name, Kürzel oder Erweiterung filtern."
    ),
    "ui.picker.clear_search": "Suche löschen",
    "ui.picker.close": "Schließen",
    "ui.picker.automatic": "Automatisch",
    "ui.picker.automatic_meta": "Wird beim Hochladen entschieden",
    "ui.picker.suggested": "Vorgeschlagen",
    "ui.picker.recent": "Zuletzt verwendet",
    "ui.picker.all": "Alle Systeme",
    "ui.picker.results": "Ergebnisse",
    "ui.picker.current": "Aktuell",
    "ui.picker.selected": "Ausgewählt",
    "ui.picker.selected_live": "{system} ausgewählt",
    "ui.picker.empty": "Keine Systeme gefunden.",
    "ui.picker.empty_title": "Keine Systeme passen zu „{q}“.",
    "ui.picker.empty_hint": (
        "Versuche es mit dem Namen, einem Kürzel oder einer Erweiterung "
        "(zum Beispiel „snes“ oder „.sfc“)."
    ),
    "ui.picker.empty_show_all": "Alle Systeme anzeigen",
    "ui.picker.no_results": "Keine Ergebnisse",
    "ui.picker.count": {
        "one": "{count} System",
        "other": "{count} Systeme",
    },
    "ui.picker.candidates_more": {
        "one": "{count} System akzeptiert diese Datei; 5 werden angezeigt.",
        "other": "{count} Systeme akzeptieren diese Datei; 5 werden angezeigt.",
    },
    "ui.picker.linked_note": "Wird ebenfalls geändert: {files}",
    "ui.select.placeholder": "System auswählen…",
    "ui.select.auto": "Wird beim Hochladen entschieden",
    "ui.select.suggested": "Vorgeschlagen",
    "ui.select.all": "Alle",

    # -- Web UI: PIN login -------------------------------------------------
    "ui.login.heading": "Anmelden",
    "ui.login.title": "Mit deiner Konsole verbinden",
    "ui.login.lead": "Gib die PIN ein, die auf der Konsole angezeigt wird.",
    "ui.login.label": (
        "Gib die 6-stellige PIN ein, die auf der Konsole unter "
        "Tools → KNULLI WebDrop angezeigt wird."
    ),
    "ui.login.pin_label": "6-stellige PIN",
    "ui.login.hint": (
        "Nur Ziffern; du kannst die PIN auch mit Leerzeichen einfügen."
    ),
    "ui.login.pin_hint": "Nur Ziffern, zum Beispiel 482913.",
    "ui.login.submit": "Anmelden",
    "ui.login.checking": "Wird geprüft…",
    "ui.login.submitting": "PIN wird geprüft…",
    "ui.login.success": "Angemeldet.",
    "ui.login.format_error": "Gib die 6 Ziffern der PIN ein.",
    "ui.login.missing": "Gib die 6 Ziffern der PIN ein.",
    "ui.login.invalid": (
        "Falsche oder abgelaufene PIN. Öffne Tools → KNULLI WebDrop auf der "
        "Konsole, um die aktuelle PIN zu sehen."
    ),
    "ui.login.wrong": (
        "Falsche PIN. Prüfe die 6 Ziffern, die auf der Konsole angezeigt "
        "werden."
    ),
    "ui.login.rate_limited": {
        "one": "Zu viele Versuche. Warte {count} Sekunde.",
        "other": "Zu viele Versuche. Warte {count} Sekunden.",
    },
    "ui.login.too_many": (
        "Zu viele Versuche. Warte {seconds} s, bevor du es erneut versuchst."
    ),
    "ui.login.can_retry": "Du kannst es erneut versuchen.",
    "ui.login.locked": (
        "Zu viele Versuche. Schließe KNULLI WebDrop auf der Konsole und "
        "öffne es erneut, um eine neue PIN zu erhalten."
    ),
    "ui.login.rate_wait": (
        "Zu viele Versuche. Warte einige Minuten, bevor du es erneut "
        "versuchst."
    ),
    "ui.login.session_expired": (
        "Deine Sitzung ist abgelaufen. Gib die PIN ein, die auf der Konsole "
        "angezeigt wird."
    ),
    "ui.login.session_expired_long": (
        "Deine Sitzung ist abgelaufen. Gib die PIN ein, die auf der Konsole "
        "angezeigt wird, um fortzufahren."
    ),
    "ui.login.network": "Verbindung zur Konsole fehlgeschlagen.",
    "ui.login.network_long": (
        "Die Konsole war nicht erreichbar. Prüfe die Wi-Fi-Verbindung. Wenn "
        "die App geschlossen ist, öffne Tools → KNULLI WebDrop auf der "
        "Konsole."
    ),
    "ui.login.server_stopped": (
        "KNULLI WebDrop läuft nicht. Öffne Tools → KNULLI WebDrop auf der "
        "Konsole, um es zu starten."
    ),
    "ui.login.instructions": (
        "Öffne auf der Konsole Tools → KNULLI WebDrop: Die 6-stellige PIN "
        "erscheint unter dem QR-Code."
    ),
    "ui.login.scan_alternative": (
        "Du kannst den QR-Code auch mit der Kamera scannen."
    ),
    "ui.login.logout": "Auf diesem Gerät abmelden",
    "ui.login.logout_busy": (
        "Warte, bis die Uploads abgeschlossen sind, bevor du dich abmeldest."
    ),
    "ui.login.logged_out": "Abgemeldet.",

    # -- Web UI: settings --------------------------------------------------
    "ui.settings.open": "Einstellungen öffnen",
    "ui.settings.heading": "Einstellungen",
    "ui.settings.close": "Schließen",
    "ui.settings.done": "Fertig",
    "ui.settings.save": "Speichern",
    "ui.settings.saved": "Einstellungen gespeichert.",
    "ui.settings.save_error": "Die Einstellungen konnten nicht gespeichert werden.",
    "ui.settings.invalid": "Ungültige Einstellung.",
    "ui.settings.language": "Sprache",
    "ui.settings.language_browser": "Sprache in diesem Browser",
    "ui.settings.language_console": (
        "Sprache der Konsole und des QR-Codes"
    ),
    "ui.settings.language_console_note": (
        "Wird auf dem Konsolenbildschirm angewendet, sobald du die App das "
        "nächste Mal öffnest."
    ),
    "ui.settings.theme": "Design",
    "ui.settings.theme_note": (
        "Das Design wird im Web sofort und auf dem Konsolenbildschirm beim "
        "nächsten Öffnen der App angewendet."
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
    "ui.settings.security": "Sicherheit",
    "ui.settings.pin_section": "Zugangs-PIN",
    "ui.settings.pin_toggle": "PIN beim Öffnen der App verlangen",
    "ui.settings.pin_toggle_short": "PIN beim Verbinden abfragen",
    "ui.settings.pin_off_warning": (
        "Die PIN ist deaktiviert. Jedes Gerät in diesem Netzwerk kann Dateien "
        "hochladen und Einstellungen ändern, solange die App geöffnet ist."
    ),
    "ui.settings.pin_on_info": (
        "Die PIN ändert sich bei jedem Öffnen der App und wird auf der "
        "Konsole angezeigt."
    ),
    "ui.settings.pin_off_help": (
        "Deaktiviert: Jeder in deinem Wi-Fi-Netzwerk kann WebDrop nutzen, "
        "solange die App auf der Konsole geöffnet ist."
    ),
    "ui.settings.pin_on_help": (
        "Aktiviert: Die Konsole zeigt jedes Mal eine 6-stellige PIN an, wenn "
        "du die App öffnest."
    ),
    "ui.settings.pin_enable_warn": (
        "Wenn aktiviert, zeigt die Konsole jedes Mal eine 6-stellige PIN an, "
        "wenn du KNULLI WebDrop öffnest. Verbundene Geräte benötigen beim "
        "nächsten Mal die neue PIN."
    ),
    "ui.settings.pin_disable_warn": (
        "Wenn deaktiviert, kann jeder in deinem Wi-Fi-Netzwerk WebDrop öffnen "
        "und Dateien ohne PIN hochladen, solange die App auf der Konsole "
        "geöffnet ist."
    ),
    "ui.settings.pin_next_activation": (
        "Die Änderung wird beim nächsten Öffnen von Tools → KNULLI WebDrop "
        "wirksam."
    ),
    "ui.settings.pin_enable_confirm": "PIN aktivieren",
    "ui.settings.pin_disable_confirm": "PIN deaktivieren",
    "ui.settings.pin_enabled": "PIN aktiviert.",
    "ui.settings.pin_disabled": "PIN deaktiviert.",
    "ui.settings.cancel": "Abbrechen",
    "ui.settings.confirm": "Bestätigen",
    "ui.settings.server": "Server",
    "ui.settings.server_status": "Status",
    "ui.settings.server_status_value": (
        "Aktiv, solange KNULLI WebDrop auf der Konsole geöffnet ist"
    ),
    "ui.settings.port": "Port",
    "ui.settings.port_note": (
        "Der Port wird in der Konfigurationsdatei der Konsole festgelegt. "
        "Starte die App neu, um Änderungen anzuwenden."
    ),
    "ui.settings.server_mode": "Modus",
    "ui.settings.mode_always_on": "Immer an",
    "ui.settings.mode_on_demand": "Auf Anfrage",
    "ui.settings.idle_timeout": "Nach Inaktivität beenden (Minuten)",
    "ui.settings.server_status_label": "Serverstatus",
    "ui.settings.running": "Läuft",
    "ui.settings.stopped": "Gestoppt",
    "ui.settings.stop_server": "Server stoppen",
    "ui.settings.restart_required": (
        "Einige Änderungen werden beim Neustart der App wirksam."
    ),
    "ui.settings.refresh": "Spieleliste neu laden",
    "ui.settings.refreshing": "Wird neu geladen…",
    "ui.settings.refresh_done": "Spieleliste aktualisiert.",
    "ui.settings.refresh_busy": (
        "Warte, bis die Uploads abgeschlossen sind, bevor du neu lädst."
    ),
    "ui.settings.session": "Sitzung",
    "ui.settings.logout": "Auf diesem Gerät abmelden",
    "ui.settings.logout_busy": (
        "Warte, bis die Uploads abgeschlossen sind, bevor du dich abmeldest."
    ),
    "ui.settings.logout_done": "Abgemeldet.",
    "ui.settings.version": "Version {version}",
    "ui.settings.busy": (
        "Warte, bis Upload oder Verschieben abgeschlossen ist"
    ),

    # -- Web UI: offline ---------------------------------------------------
    "ui.offline.title": "Keine Verbindung zur Konsole",
    "ui.offline.body": (
        "Prüfe, ob die Konsole eingeschaltet und mit demselben Wi-Fi-Netzwerk "
        "verbunden ist. Um WebDrop zu starten, öffne Tools → KNULLI WebDrop "
        "auf der Konsole. Der Server wird beendet, wenn du diesen Bildschirm "
        "schließt."
    ),
    "ui.offline.wifi": "Dein Gerät ist nicht mit Wi-Fi verbunden.",
    "ui.offline.retry": "Erneut versuchen",
    "ui.offline.reconnect": "Verbindung erneut versuchen",
    "ui.offline.retrying": "Verbindung wird geprüft…",
    "ui.offline.restored": "Verbindung wiederhergestellt.",
    "ui.offline.lost_title": "Verbindung zur Konsole verloren.",
    "ui.offline.lost_body": (
        "Wenn die App geschlossen ist, öffne Tools → KNULLI WebDrop auf der "
        "Konsole erneut."
    ),
    "ui.offline.cannot_reach": "Verbindung zur Konsole fehlgeschlagen.",

    # -- Web UI: notices, errors and live announcements --------------------
    "ui.notice.list_updated": "Liste aktualisiert",
    "ui.notice.moved": "Nach {system} verschoben.",
    "ui.notice.removed": "{file} aus der Liste entfernt.",
    "ui.notice.cleared": "Ablage geleert.",
    "ui.notice.moved_to": "{file} nach {system} verschoben.",
    "ui.notice.system_selected": "{system} ausgewählt.",
    "ui.error.missing_result": "Der Server hat kein Ergebnis zurückgegeben.",
    "ui.error.unauthorized": "Nicht autorisiert.",
    "ui.error.http": "Fehler {status}.",
    "ui.error.network": "Verbindung zur Konsole fehlgeschlagen.",
    "ui.error.server_stopped": (
        "KNULLI WebDrop läuft nicht. Öffne Tools → KNULLI WebDrop auf der "
        "Konsole, um es zu starten."
    ),
    "ui.error.es_down": (
        "EmulationStation hat nicht geantwortet: Das Spiel erscheint nach "
        "einem erneuten Scan."
    ),
    "ui.error.offline": "Verbindung zur Konsole fehlgeschlagen.",
    "ui.es.unavailable": (
        "EmulationStation hat nicht geantwortet; das Spiel erscheint nach dem "
        "Aktualisieren der Liste."
    ),
    "ui.live.lang_changed": "Sprache auf Deutsch geändert.",
    "ui.live.theme_changed": "Design {name} angewendet.",
    "ui.live.batch_start": {
        "one": "Lade {count} Datei hoch.",
        "other": "Lade {count} Dateien hoch.",
    },
    "ui.live.batch_done": (
        "Upload abgeschlossen: {saved} gespeichert, {failed} fehlgeschlagen."
    ),
    "ui.live.cleared": "Ablage geleert.",
    "ui.live.removed": "{file} aus der Liste entfernt.",
    "ui.live.selected": "{system} ausgewählt.",
    "ui.live.moved": "{file} nach {system} verschoben.",
    "ui.live.system_applied": {
        "one": "System auf {file} und {count} verknüpfte Datei angewendet",
        "other": "System auf {file} und {count} verknüpfte Dateien angewendet",
    },
    "ui.live.upload_done": "{file} in {system} gespeichert",
    "ui.live.conflict": "Konflikt bei {file}: existiert bereits in {system}",
    "ui.live.upload_failed": "{file} konnte nicht hochgeladen werden",
    "ui.live.move_failed": "{file} konnte nicht nach {system} verschoben werden",
    "ui.live.session_started": "Angemeldet.",
    "ui.live.session_ended": "Abgemeldet.",
}
