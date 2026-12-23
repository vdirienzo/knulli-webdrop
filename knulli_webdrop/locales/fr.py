"""French (France) catalog for KNULLI WebDrop."""

CATALOG = {
    # -- QR screen ---------------------------------------------------------
    "qr.footer.scan": "Scannez le code avec votre téléphone",
    "qr.footer.scan_or_pin": "Scannez le code ou saisissez le PIN",
    "qr.footer.back": "Appuyez sur un bouton pour revenir",
    "qr.pin.label": "PIN {pin}",
    "qr.fallback.open": "Ouvrez cette adresse sur votre téléphone :",
    "qr.fallback.open_ascii": "Ouvrez cette adresse sur votre telephone :",
    "qr.error.qr_failed": "Impossible de générer le code QR.",
    "qr.error.port_invalid": "Le port doit être compris entre 1 et 65535.",
    "qr.error.png_write_failed": "Impossible d'écrire le PNG : {error}",
    "qr.error.missing_pin": "Le PIN de KNULLI WebDrop est introuvable.",
    "qr.state.no_network": "Aucune connexion Wi-Fi",
    "qr.state.no_network_body": (
        "Connectez la console à un réseau Wi-Fi pour afficher l'adresse."
    ),
    "qr.state.port_busy": "Le port est déjà utilisé.",
    "qr.state.port_busy_body": (
        "Le port {port} n'est pas disponible. Fermez l'autre application ou "
        "changez le port dans config.json."
    ),
    "qr.state.bind_error": "Impossible de démarrer le serveur.",
    "qr.state.bind_error_body": (
        "Impossible d'ouvrir le port {port} (erreur {errno})."
    ),
    "qr.state.config_error": "La configuration n'est pas valide.",
    "qr.state.config_error_body": (
        "Vérifiez le fichier config.json et rouvrez l'application."
    ),
    "qr.state.table_error": "La liste des systèmes est introuvable.",
    "qr.state.table_error_body": (
        "Vérifiez es_systems.cfg sur la console."
    ),
    "qr.state.server_error": "Le serveur s'est arrêté de façon inattendue.",
    "qr.state.server_error_body": (
        "Fermez l'application et rouvrez-la."
    ),
    "qr.state.screen_error_body": (
        "Vérifiez que SDL est disponible et réessayez."
    ),
    "qr.state.already_open": "KNULLI WebDrop est déjà ouvert.",
    "qr.state.already_open_body": (
        "Fermez l'autre fenêtre de KNULLI WebDrop avant de le rouvrir."
    ),
    "qr.state.press_back": "Appuyez sur un bouton pour revenir",

    # -- Classifier --------------------------------------------------------
    "classify.no_extension": "Le fichier n'a pas d'extension.",
    "classify.unknown_extension": (
        "L'extension .{ext} n'est pas répertoriée dans es_systems.cfg."
    ),
    "classify.single_owner": "Seul {system} accepte .{ext}.",
    "classify.md_not_rom": "Un fichier .md n'est pas une ROM Mega Drive.",
    "classify.md_not_megadrive": "Un fichier .md n'est pas une ROM Mega Drive.",
    "classify.default_shared": (
        ".{ext} est accepté par plusieurs systèmes ; {system} par défaut."
    ),
    "classify.ambiguous_shared": {
        "one": ".{ext} est accepté par {count} système.",
        "other": ".{ext} est accepté par {count} systèmes.",
    },
    "classify.signature_header": "L'en-tête du fichier indique {system}.",
    "classify.no_inner_roms": (
        "L'archive ne contient aucune ROM reconnaissable."
    ),
    "classify.inner_mismatch": (
        "Le contenu ({joined}) ne correspond à aucun système."
    ),
    "classify.inner_single": (
        "Il contient {joined} ; seul {system} accepte ce contenu."
    ),
    "classify.inner_header": (
        "Il contient un .{ext} avec un en-tête {system}."
    ),
    "classify.inner_default": "Il contient .{ext} ; {system} par défaut.",
    "classify.inner_ambiguous": {
        "one": "Il contient {joined} et {count} système l'accepte.",
        "other": "Il contient {joined} et {count} systèmes l'acceptent.",
    },
    "classify.manual_system": "Vous avez choisi {system}.",
    "classify.warning.container_extract": (
        "{system} n'accepte pas .{ext} : extrayez le fichier et envoyez son "
        "contenu."
    ),
    "classify.warning.container_maybe": (
        "{system} n'accepte pas .{ext} : il risque de ne pas apparaître."
    ),

    # -- Archives ----------------------------------------------------------
    "archive.zip.corrupt": "Le .zip est corrompu.",
    "archive.zip.encrypted": "Le .zip est chiffré.",
    "archive.zip.empty": "Le .zip est vide.",
    "archive.zip.too_many": "Le .zip contient trop de fichiers.",
    "archive.zip.too_large": "Le .zip contient des noms de fichiers trop longs.",
    "archive.7z.corrupt_or_encrypted": "Le .7z est corrompu ou chiffré.",
    "archive.7z.encrypted": "Le .7z est chiffré.",
    "archive.7z.empty": "Le .7z est vide.",
    "archive.7z.too_many": "Le .7z contient trop de fichiers.",
    "archive.7z.too_large": "Le .7z contient des noms de fichiers trop longs.",
    "archive.7z.unavailable": (
        "Impossible d'inspecter les fichiers .7z sur cette console."
    ),
    "archive.not_archive": "Ce n'est pas une archive.",

    # -- Storage -----------------------------------------------------------
    "storage.empty_name": "Le nom est vide.",
    "storage.invalid_utf8": "Le nom n'est pas un UTF-8 valide.",
    "storage.name_too_long": "Le nom est trop long.",
    "storage.invalid_chars": "Le nom contient des caractères non valides.",
    "storage.dir_unreadable": "Impossible de lire le dossier.",
    "storage.exists_file": "Un fichier portant ce nom existe déjà.",
    "storage.exists_dir": "Un dossier portant ce nom existe déjà.",
    "storage.cross_device": (
        "Impossible d'enregistrer le fichier : le dossier temporaire se trouve "
        "sur un autre disque."
    ),
    "storage.save_failed": "Impossible d'enregistrer le fichier.",
    "storage.not_in_source": "Le fichier ne se trouve plus dans ce système.",
    "storage.exists_dest": (
        "Un fichier portant ce nom existe déjà dans le système de destination."
    ),
    "storage.move_failed": "Impossible de déplacer le fichier.",

    # -- Server ------------------------------------------------------------
    "server.too_many_connections": "Trop de connexions. Réessayez.",
    "server.internal_error": "Erreur interne du serveur.",
    "server.not_found": "Introuvable.",
    "server.invalid_request": "Requête non valide.",
    "server.request_interrupted": "La requête a été interrompue.",
    "server.unauthorized": "Non autorisé.",
    "server.invalid_pin": "PIN incorrect ou expiré.",
    "server.auth_disabled": "La connexion par PIN est désactivée.",
    "server.rate_limited": {
        "one": "Trop de tentatives. Patientez {count} seconde.",
        "other": "Trop de tentatives. Patientez {count} secondes.",
    },
    "server.pin_locked": (
        "Trop de tentatives. Fermez puis rouvrez KNULLI WebDrop sur la console "
        "pour obtenir un nouveau PIN."
    ),
    "server.session_expired": "Votre session a expiré.",
    "server.cross_origin": "Origine non autorisée.",
    "server.unsupported_media_type": "Type de contenu non pris en charge.",
    "server.invalid_config": "Réglage non valide.",
    "server.settings_invalid": "Réglage non valide.",
    "server.port_read_only": (
        "Le port se modifie dans le fichier de configuration de la console."
    ),
    "server.config_write_failed": "Impossible d'enregistrer la configuration.",
    "server.unknown_system": "Système inconnu.",
    "server.invalid_overwrite": "Le paramètre overwrite n'est pas valide.",
    "server.bad_overwrite": "Le paramètre overwrite n'est pas valide.",
    "server.transfer_encoding": "Transfer-Encoding n'est pas pris en charge.",
    "server.missing_length": "L'envoi n'indique pas sa taille.",
    "server.invalid_length": "Longueur non valide.",
    "server.bad_length": "Longueur non valide.",
    "server.too_large": "Le fichier est trop volumineux.",
    "server.file_too_large": "Le fichier est trop volumineux.",
    "server.no_space": "Espace libre insuffisant.",
    "server.upload_interrupted": "L'envoi a été interrompu.",
    "server.upload_closing": (
        "Le serveur est en cours de fermeture et n'accepte plus d'envois."
    ),
    "server.file_already_there": "Le fichier est déjà dans ce système.",
    "server.already_in_system": "Le fichier est déjà dans ce système.",
    "server.es_unreachable": "EmulationStation n'a pas répondu.",
    "server.manual_system": "Vous avez choisi {system}.",
    "server.system_rejects_extension": (
        "{system} n'accepte pas .{ext} : il risque de ne pas apparaître."
    ),
    "server.unknown_error": "Erreur interne du serveur.",
    "server.overloaded": "Trop de connexions. Réessayez.",
    "server.already_open": "KNULLI WebDrop est déjà ouvert.",

    # -- Web UI: brand, header and common ---------------------------------
    "ui.brand": "KNULLI WebDrop",
    "ui.noscript": "KNULLI WebDrop nécessite JavaScript.",
    "ui.header.settings": "Paramètres",
    "ui.header.refresh": "Actualiser la liste",
    "ui.header.logout": "Se déconnecter",
    "ui.free_space": "{size} libres",
    "ui.header.free_space": "{size} libres",
    "ui.common.close": "Fermer",
    "ui.common.cancel": "Annuler",
    "ui.common.confirm": "Confirmer",
    "ui.common.retry": "Réessayer",
    "ui.common.done": "Terminé",
    "ui.language.label": "Langue",
    "ui.language.es": "Español",
    "ui.language.en": "English",
    "ui.language.fr": "Français",
    "ui.language.it": "Italiano",
    "ui.language.de": "Deutsch",
    "ui.language.pt-BR": "Português (Brasil)",
    "ui.theme.label": "Thème",
    "ui.theme.button": "Thème : {name}",

    # -- Web UI: bay / drop zone ------------------------------------------
    "ui.drop.aria": "Zone de dépôt de fichiers",
    "ui.drop.title": "Glissez vos ROMs ici ou touchez pour les choisir",
    "ui.drop.subtitle": (
        "Chaque fichier est placé automatiquement dans son système. Vous "
        "pouvez toujours le modifier."
    ),
    "ui.drop.choose": "Choisir des fichiers",
    "ui.drop.dragging": "Déposez pour ajouter",
    "ui.bay.title.desktop": "Glissez vos ROMs ici ou choisissez des fichiers",
    "ui.bay.title.touch": "Touchez pour choisir vos ROMs",
    "ui.bay.hint": (
        "Chaque fichier va dans le bon système. Vous pouvez le modifier avant "
        "ou après l'envoi."
    ),
    "ui.bay.choose": "Choisir des fichiers",
    "ui.bay.dragging": "Déposez pour ajouter",
    "ui.bay.systems": {
        "one": "{count} système",
        "other": "{count} systèmes",
    },

    # -- Web UI: tray and dock --------------------------------------------
    "ui.tray.title": "Panier",
    "ui.tray.aria": "Fichiers dans le panier",
    "ui.tray.clear": "Vider",
    "ui.tray.clear_busy": "Attendez la fin de l'envoi ou du déplacement",
    "ui.tray.empty.title": "Aucun fichier pour l'instant.",
    "ui.tray.empty.hint": "Choisissez vos ROMs ci-dessus pour les préparer.",
    "ui.tray.count": {
        "one": "{count} fichier",
        "other": "{count} fichiers",
    },
    "ui.tray.cleared": "Panier vidé.",
    "ui.tray.removed": "{file} retiré de la liste.",
    "ui.dock.upload_one": "Envoyer 1 fichier",
    "ui.dock.upload_many": "Envoyer {count} fichiers",
    "ui.dock.uploading": "Envoi…",
    "ui.dock.moving": "Déplacement…",
    "ui.dock.comparing": "Vérification des fichiers…",
    "ui.dock.ready": {
        "one": "{count} prêt",
        "other": "{count} prêts",
    },
    "ui.dock.attention": {
        "one": "{count} sans système",
        "other": "{count} sans système",
    },
    "ui.dock.saved": {
        "one": "{count} enregistré",
        "other": "{count} enregistrés",
    },
    "ui.dock.conflicts": {
        "one": "{count} conflit",
        "other": "{count} conflits",
    },
    "ui.dock.errors": {
        "one": "{count} erreur",
        "other": "{count} erreurs",
    },
    "ui.dock.review": {
        "one": "{count} à vérifier",
        "other": "{count} à vérifier",
    },
    "ui.dock.progress": "Envoi de {done} sur {total} · {percent}",
    "ui.dock.moving_progress": "Déplacement du fichier… {percent}",
    "ui.dock.offline": "Console injoignable",
    "ui.dock.busy_reason": "Attendez la fin de l'envoi ou du déplacement",
    "ui.dock.disabled.needs_system": (
        "Choisissez un système pour les fichiers en attente"
    ),
    "ui.dock.disabled.conflict": "Résolvez le conflit pour continuer",
    "ui.dock.disabled.errors": "Vérifiez les erreurs pour continuer",
    "ui.dock.disabled.none_ready": "Aucun fichier prêt",
    "ui.dock.progress.aria": "Progression de l'envoi",
    "ui.progress.aria": "Progression de l'envoi",
    "ui.progress.text": "{state}… {percent}",

    # -- Web UI: actions ---------------------------------------------------
    "ui.actions.upload": "Envoyer",
    "ui.actions.clear": "Effacer",
    "ui.action.replace": "Remplacer",
    "ui.action.skip": "Ignorer",
    "ui.action.retry": "Réessayer",
    "ui.actions.replace": "Remplacer",
    "ui.actions.skip": "Ignorer",
    "ui.actions.retry": "Réessayer",
    "ui.actions.retry_move": "Réessayer le déplacement",
    "ui.actions.remove": "Retirer",
    "ui.actions.remove_file": "Retirer {file}",
    "ui.actions.remove_saved": "Retirer {file} de la liste",
    "ui.actions.move_companion": "Déplacer aussi",

    # -- Web UI: order table labels (legacy table/mobile labels) -----------
    "ui.table.file": "Fichier",
    "ui.table.size": "Taille",
    "ui.table.system": "Système",
    "ui.table.status": "Statut",

    # -- Web UI: row states and substates ---------------------------------
    "state.clasificando": "Classification…",
    "state.listo": "Prêt à envoyer",
    "state.elige-sistema": "Choisissez un système",
    "state.elige_sistema": "Choisissez un système",
    "state.falta-sistema": "Système à choisir",
    "state.subiendo": "Envoi en cours",
    "state.guardado": "Enregistré",
    "state.revisar": "Enregistré ; vérifiez le système",
    "state.conflicto": "Conflit",
    "state.error": "Erreur",
    "state.omitido": "Ignoré",
    "state.moviendo": "Déplacement…",
    "state.error-mover": "Impossible de déplacer",
    "state.error_mover": "Impossible de déplacer",
    "ui.state.clasificando": "Classification…",
    "ui.state.listo": "Prêt à envoyer",
    "ui.state.elige-sistema": "Choisissez un système",
    "ui.state.subiendo": "Envoi en cours",
    "ui.state.guardado": "Enregistré",
    "ui.state.revisar": "Enregistré ; vérifiez le système",
    "ui.state.conflicto": "Conflit",
    "ui.state.error": "Erreur",
    "ui.state.omitido": "Ignoré",
    "ui.state.moviendo": "Déplacement…",
    "ui.state.error-mover": "Impossible de déplacer",
    "ui.badge.detected": "Détecté",
    "ui.badge.suggested": "Suggéré",
    "ui.badge.automatic": "Automatique",
    "ui.badge.review": "À vérifier",
    "ui.badge.conflict": "Conflit",
    "ui.badge.error": "Erreur",
    "ui.row.classifying": "Vérification du fichier…",
    "ui.row.reading_zip": "Lecture du ZIP…",
    "ui.row.searching_system": "Recherche du système…",
    "ui.row.ready": "Prêt à envoyer",
    "ui.row.auto.preview_reason": (
        "Semble correspondre à {system} ; sera confirmé à l'envoi."
    ),
    "ui.row.auto.deferred_reason": (
        "Le système sera déterminé lors de l'analyse du fichier."
    ),
    "ui.row.auto.sevenzip_reason": (
        "Les fichiers .7z sont analysés sur la console lors de l'envoi."
    ),
    "ui.row.missing_system": "Choisissez un système",
    "ui.row.missing_system.upload422": (
        "Impossible d'identifier le système. Choisissez-en un et renvoyez le "
        "fichier."
    ),
    "ui.row.candidates": {
        "one": "{count} système accepte ce fichier",
        "other": "{count} systèmes acceptent ce fichier",
    },
    "ui.row.uploading": "Envoi… {percent}",
    "ui.row.saved": "Enregistré dans {system}",
    "ui.row.review": "Enregistré dans {system} ; vérifiez le système",
    "ui.row.conflict": (
        "Un fichier portant ce nom existe déjà dans {system}"
    ),
    "ui.row.conflict_hint": "Le remplacer l'écrasera.",
    "ui.row.omitted": "Ignoré",
    "ui.row.failed_check": "Impossible de vérifier",
    "ui.row.failed_upload": "Impossible d'envoyer",
    "ui.row.moving_to": "Déplacement vers {system}…",
    "ui.row.move_failed": (
        "Impossible de déplacer vers {dest}. Le fichier reste dans {origin}."
    ),
    "ui.row.linked": "Lié à {files}",
    "ui.row.companion_away": "Son fichier associé est dans {system}.",
    "ui.row.session_expired": (
        "Session expirée. Reconnectez-vous et réessayez."
    ),
    "ui.row.upload_interrupted": (
        "Envoi interrompu. Vérifiez la connexion et réessayez."
    ),
    "ui.row.check_interrupted": (
        "Impossible de vérifier. Vérifiez la connexion et réessayez."
    ),
    "ui.row.no_space": "Espace insuffisant. Il reste {free}.",
    "ui.row.too_large": "Le fichier dépasse la taille maximale autorisée.",
    "ui.row.archive_error": (
        "Impossible de lire l'archive."
    ),
    "ui.row.archive_error_hint": (
        "Vous pouvez choisir un système manuellement ou retirer le fichier."
    ),
    "ui.row.preview_confirm": "Sera confirmé à l'envoi",
    "ui.row.preview_pending_header": (
        "Déterminé à l'envoi (d'après l'en-tête)"
    ),
    "ui.row.preview_fallback": (
        "Impossible de lire l'index du ZIP ; le système sera déterminé à "
        "l'envoi."
    ),
    "ui.row.preview_changed": (
        "Enregistré dans {system} ; l'aperçu indiquait {preview}."
    ),
    "ui.row.move_conflict": (
        "Un fichier existe déjà dans {system}. Choisissez un autre système."
    ),
    "ui.system.label": "Système",
    "ui.system.choose": "Choisir un système",
    "ui.system.choose_for": (
        "Changer le système de {file}. Système actuel : {system}"
    ),
    "ui.system.change_saved_for": (
        "Changer le système de {file}. Enregistré dans {system}"
    ),
    "ui.system.auto": "Automatique",
    "ui.system.auto_sub": "Déterminé à l'envoi",
    "ui.system.searching": "Recherche du système…",
    "ui.system.reading_zip": "Lecture du ZIP…",
    "ui.note.remembered": "Votre choix précédent",
    "ui.note.companion": "Son fichier associé est dans {system}.",
    "ui.note.system_applied": {
        "one": "Système appliqué à {file} et {count} fichier lié",
        "other": "Système appliqué à {file} et {count} fichiers liés",
    },

    # -- Web UI: system picker --------------------------------------------
    "ui.picker.title": "Choisissez un système",
    "ui.picker.aria": "Choisissez un système",
    "ui.picker.heading": "Choisir un système",
    "ui.picker.context": "Pour {file}",
    "ui.picker.auto_note": (
        "Automatique : la console choisit le système à l'envoi"
    ),
    "ui.picker.search": "Rechercher un système…",
    "ui.picker.search_aria": "Rechercher un système",
    "ui.picker.search_placeholder": "Nom, sigle ou extension",
    "ui.picker.search_hint": (
        "Filtrez par nom, sigle ou extension."
    ),
    "ui.picker.clear_search": "Effacer la recherche",
    "ui.picker.close": "Fermer",
    "ui.picker.automatic": "Automatique",
    "ui.picker.automatic_meta": "Déterminé à l'envoi",
    "ui.picker.suggested": "Suggérés",
    "ui.picker.recent": "Récents",
    "ui.picker.all": "Tous les systèmes",
    "ui.picker.results": "Résultats",
    "ui.picker.current": "Actuel",
    "ui.picker.selected": "Sélectionné",
    "ui.picker.selected_live": "{system} sélectionné",
    "ui.picker.empty": "Aucun système trouvé.",
    "ui.picker.empty_title": "Aucun système ne correspond à « {q} ».",
    "ui.picker.empty_hint": (
        "Essayez avec le nom, un sigle ou une extension (par exemple « snes » "
        "ou « .sfc »)."
    ),
    "ui.picker.empty_show_all": "Afficher tous les systèmes",
    "ui.picker.no_results": "Aucun résultat",
    "ui.picker.count": {
        "one": "{count} système",
        "other": "{count} systèmes",
    },
    "ui.picker.candidates_more": {
        "one": "{count} système accepte ce fichier ; 5 affichés.",
        "other": "{count} systèmes acceptent ce fichier ; 5 affichés.",
    },
    "ui.picker.linked_note": "Sera aussi modifié : {files}",
    "ui.select.placeholder": "Choisissez un système…",
    "ui.select.auto": "Déterminé à l'envoi",
    "ui.select.suggested": "Suggérés",
    "ui.select.all": "Tous",

    # -- Web UI: PIN login -------------------------------------------------
    "ui.login.heading": "Connexion",
    "ui.login.title": "Connectez-vous à votre console",
    "ui.login.lead": "Saisissez le PIN affiché sur la console.",
    "ui.login.label": (
        "Saisissez le PIN à 6 chiffres affiché sur la console dans "
        "Tools → KNULLI WebDrop."
    ),
    "ui.login.pin_label": "PIN à 6 chiffres",
    "ui.login.hint": (
        "Chiffres uniquement ; vous pouvez coller le PIN avec des espaces."
    ),
    "ui.login.pin_hint": "Chiffres uniquement, par exemple 482913.",
    "ui.login.submit": "Se connecter",
    "ui.login.checking": "Vérification…",
    "ui.login.submitting": "Vérification du PIN…",
    "ui.login.success": "Connecté.",
    "ui.login.format_error": "Saisissez les 6 chiffres du PIN.",
    "ui.login.missing": "Saisissez les 6 chiffres du PIN.",
    "ui.login.invalid": (
        "PIN incorrect ou expiré. Ouvrez Tools → KNULLI WebDrop sur la "
        "console pour voir le PIN actuel."
    ),
    "ui.login.wrong": (
        "PIN incorrect. Vérifiez les 6 chiffres affichés sur la console."
    ),
    "ui.login.rate_limited": {
        "one": "Trop de tentatives. Patientez {count} seconde.",
        "other": "Trop de tentatives. Patientez {count} secondes.",
    },
    "ui.login.too_many": (
        "Trop de tentatives. Patientez {seconds} s avant de réessayer."
    ),
    "ui.login.can_retry": "Vous pouvez réessayer.",
    "ui.login.locked": (
        "Trop de tentatives. Fermez puis rouvrez KNULLI WebDrop sur la console "
        "pour obtenir un nouveau PIN."
    ),
    "ui.login.rate_wait": (
        "Trop de tentatives. Patientez quelques minutes avant de réessayer."
    ),
    "ui.login.session_expired": (
        "Votre session a expiré. Saisissez le PIN affiché sur la console."
    ),
    "ui.login.session_expired_long": (
        "Votre session a expiré. Saisissez le PIN affiché sur la console pour "
        "continuer."
    ),
    "ui.login.network": "Impossible de se connecter à la console.",
    "ui.login.network_long": (
        "Impossible de joindre la console. Vérifiez le réseau Wi-Fi. Si "
        "l'application est fermée, ouvrez Tools → KNULLI WebDrop sur la "
        "console."
    ),
    "ui.login.server_stopped": (
        "KNULLI WebDrop n'est pas en cours d'exécution. Ouvrez "
        "Tools → KNULLI WebDrop sur la console pour le démarrer."
    ),
    "ui.login.instructions": (
        "Sur la console, ouvrez Tools → KNULLI WebDrop : le PIN à 6 chiffres "
        "apparaît sous le code QR."
    ),
    "ui.login.scan_alternative": (
        "Vous pouvez aussi scanner le code QR avec la caméra."
    ),
    "ui.login.logout": "Se déconnecter sur cet appareil",
    "ui.login.logout_busy": (
        "Attendez la fin des envois avant de vous déconnecter."
    ),
    "ui.login.logged_out": "Déconnecté.",

    # -- Web UI: settings --------------------------------------------------
    "ui.settings.open": "Ouvrir les paramètres",
    "ui.settings.heading": "Paramètres",
    "ui.settings.close": "Fermer",
    "ui.settings.done": "Terminé",
    "ui.settings.save": "Enregistrer",
    "ui.settings.saved": "Paramètres enregistrés.",
    "ui.settings.save_error": "Impossible d'enregistrer les paramètres.",
    "ui.settings.invalid": "Réglage non valide.",
    "ui.settings.language": "Langue",
    "ui.settings.language_browser": "Langue de ce navigateur",
    "ui.settings.language_console": (
        "Langue de la console et du code QR"
    ),
    "ui.settings.language_console_note": (
        "S'applique à l'écran de la console la prochaine fois que vous ouvrez "
        "l'application."
    ),
    "ui.settings.theme": "Thème",
    "ui.settings.theme_note": (
        "Le thème s'applique immédiatement sur le web et sur l'écran de la "
        "console la prochaine fois que vous ouvrez l'application."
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
    "ui.settings.security": "Sécurité",
    "ui.settings.pin_section": "PIN d'accès",
    "ui.settings.pin_toggle": "Demander un PIN à l'ouverture de l'application",
    "ui.settings.pin_toggle_short": "Demander un PIN à la connexion",
    "ui.settings.pin_off_warning": (
        "Le PIN est désactivé. Tout appareil sur ce réseau peut envoyer des "
        "fichiers et modifier les paramètres tant que l'application est "
        "ouverte."
    ),
    "ui.settings.pin_on_info": (
        "Le PIN change à chaque ouverture de l'application et s'affiche sur la "
        "console."
    ),
    "ui.settings.pin_off_help": (
        "Désactivé : toute personne sur votre Wi-Fi peut utiliser WebDrop tant "
        "que l'application est ouverte sur la console."
    ),
    "ui.settings.pin_on_help": (
        "Activé : la console affiche un PIN à 6 chiffres à chaque ouverture de "
        "l'application."
    ),
    "ui.settings.pin_enable_warn": (
        "Une fois activé, la console affichera un PIN à 6 chiffres à chaque "
        "ouverture de KNULLI WebDrop. Les appareils connectés devront saisir "
        "le nouveau PIN la prochaine fois."
    ),
    "ui.settings.pin_disable_warn": (
        "Une fois désactivé, toute personne sur votre Wi-Fi pourra ouvrir "
        "WebDrop et envoyer des fichiers sans PIN tant que l'application est "
        "ouverte sur la console."
    ),
    "ui.settings.pin_next_activation": (
        "Le changement s'applique la prochaine fois que vous ouvrez "
        "Tools → KNULLI WebDrop."
    ),
    "ui.settings.pin_enable_confirm": "Activer le PIN",
    "ui.settings.pin_disable_confirm": "Désactiver le PIN",
    "ui.settings.pin_enabled": "PIN activé.",
    "ui.settings.pin_disabled": "PIN désactivé.",
    "ui.settings.cancel": "Annuler",
    "ui.settings.confirm": "Confirmer",
    "ui.settings.server": "Serveur",
    "ui.settings.server_status": "Statut",
    "ui.settings.server_status_value": (
        "Actif tant que KNULLI WebDrop est ouvert sur la console"
    ),
    "ui.settings.port": "Port",
    "ui.settings.port_note": (
        "Le port se configure dans le fichier de configuration de la console. "
        "Redémarrez l'application pour appliquer les changements."
    ),
    "ui.settings.server_mode": "Mode",
    "ui.settings.mode_always_on": "Toujours actif",
    "ui.settings.mode_on_demand": "À la demande",
    "ui.settings.idle_timeout": "Arrêt après inactivité (minutes)",
    "ui.settings.server_status_label": "Statut du serveur",
    "ui.settings.running": "En cours d'exécution",
    "ui.settings.stopped": "Arrêté",
    "ui.settings.stop_server": "Arrêter le serveur",
    "ui.settings.restart_required": (
        "Certains changements s'appliquent au redémarrage de l'application."
    ),
    "ui.settings.refresh": "Recharger la liste des jeux",
    "ui.settings.refreshing": "Rechargement…",
    "ui.settings.refresh_done": "Liste des jeux mise à jour.",
    "ui.settings.refresh_busy": (
        "Attendez la fin des envois avant de recharger."
    ),
    "ui.settings.session": "Session",
    "ui.settings.logout": "Se déconnecter sur cet appareil",
    "ui.settings.logout_busy": (
        "Attendez la fin des envois avant de vous déconnecter."
    ),
    "ui.settings.logout_done": "Déconnecté.",
    "ui.settings.version": "Version {version}",
    "ui.settings.busy": (
        "Attendez la fin de l'envoi ou du déplacement"
    ),

    # -- Web UI: offline ---------------------------------------------------
    "ui.offline.title": "Console injoignable",
    "ui.offline.body": (
        "Vérifiez que la console est allumée et connectée au même réseau "
        "Wi-Fi. Pour activer WebDrop, ouvrez Tools → KNULLI WebDrop sur la "
        "console. Le serveur s'arrête lorsque vous fermez cet écran."
    ),
    "ui.offline.wifi": "Votre appareil n'est pas connecté au Wi-Fi.",
    "ui.offline.retry": "Réessayer",
    "ui.offline.reconnect": "Reconnecter",
    "ui.offline.retrying": "Vérification de la connexion…",
    "ui.offline.restored": "Connexion rétablie.",
    "ui.offline.lost_title": "Connexion à la console perdue.",
    "ui.offline.lost_body": (
        "Si l'application est fermée, rouvrez Tools → KNULLI WebDrop sur la "
        "console."
    ),
    "ui.offline.cannot_reach": "Impossible de se connecter à la console.",

    # -- Web UI: notices, errors and live announcements --------------------
    "ui.notice.list_updated": "Liste actualisée",
    "ui.notice.moved": "Déplacé vers {system}.",
    "ui.notice.removed": "{file} retiré de la liste.",
    "ui.notice.cleared": "Panier vidé.",
    "ui.notice.moved_to": "{file} déplacé vers {system}.",
    "ui.notice.system_selected": "{system} sélectionné.",
    "ui.error.missing_result": "Le serveur n'a pas renvoyé de résultat.",
    "ui.error.unauthorized": "Non autorisé.",
    "ui.error.http": "Erreur {status}.",
    "ui.error.network": "Impossible de se connecter à la console.",
    "ui.error.server_stopped": (
        "KNULLI WebDrop n'est pas en cours d'exécution. Ouvrez "
        "Tools → KNULLI WebDrop sur la console pour le démarrer."
    ),
    "ui.error.es_down": (
        "EmulationStation n'a pas répondu : le jeu apparaîtra après un "
        "nouveau scan."
    ),
    "ui.error.offline": "Impossible de se connecter à la console.",
    "ui.es.unavailable": (
        "EmulationStation n'a pas répondu ; le jeu apparaîtra après "
        "actualisation de la liste."
    ),
    "ui.live.lang_changed": "Langue changée en français.",
    "ui.live.theme_changed": "Thème {name} appliqué.",
    "ui.live.batch_start": {
        "one": "Envoi de {count} fichier.",
        "other": "Envoi de {count} fichiers.",
    },
    "ui.live.batch_done": (
        "Envoi terminé : {saved} enregistrés, {failed} en erreur."
    ),
    "ui.live.cleared": "Panier vidé.",
    "ui.live.removed": "{file} retiré de la liste.",
    "ui.live.selected": "{system} sélectionné.",
    "ui.live.moved": "{file} déplacé vers {system}.",
    "ui.live.system_applied": {
        "one": "Système appliqué à {file} et {count} fichier lié",
        "other": "Système appliqué à {file} et {count} fichiers liés",
    },
    "ui.live.upload_done": "{file} enregistré dans {system}",
    "ui.live.conflict": "Conflit dans {file} : existe déjà dans {system}",
    "ui.live.upload_failed": "Impossible d'envoyer {file}",
    "ui.live.move_failed": "Impossible de déplacer {file} vers {system}",
    "ui.live.session_started": "Connecté.",
    "ui.live.session_ended": "Déconnecté.",
}
