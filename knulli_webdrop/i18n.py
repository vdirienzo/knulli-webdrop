"""Spanish, English, French, Italian, German and Brazilian Portuguese catalogs.

The catalogs are flat semantic keys with named ``{placeholders}``.  Messages
that depend on a count are two-form plural mappings ``{"one": ..., "other": ...}``.
Everything here is pure and thread-safe: there is no process-global locale.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .locales import de as _de
from .locales import fr as _fr
from .locales import it as _it
from .locales import pt_br as _pt_br

SUPPORTED = ("es", "en", "fr", "it", "de", "pt-BR")
DEFAULT_LOCALE = "es"
NATIVE_NAMES = {
    "es": "Español",
    "en": "English",
    "fr": "Français",
    "it": "Italiano",
    "de": "Deutsch",
    "pt-BR": "Português (Brasil)",
}

_PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
_TEMPLATE = re.compile(r"\{\{([A-Za-z0-9_.-]+)\}\}")
_LANGUAGE_TAG = re.compile(r"^(?:\*|[A-Za-z]{1,8}(?:[-_][A-Za-z0-9]{1,8})*)$")

_ES = {
    # -- QR screen ---------------------------------------------------------
    "qr.footer.scan": "Escanea el código con tu teléfono",
    "qr.footer.scan_or_pin": "Escanea el código o introduce el PIN",
    "qr.footer.back": "Pulsa un botón para volver",
    "qr.pin.label": "PIN {pin}",
    "qr.fallback.open": "Abre esta dirección en tu teléfono:",
    "qr.fallback.open_ascii": "Abre esta direccion en tu telefono:",
    "qr.error.qr_failed": "No se pudo generar el código QR.",
    "qr.error.port_invalid": "El puerto debe estar entre 1 y 65535.",
    "qr.error.png_write_failed": "No se pudo escribir el PNG: {error}",
    "qr.error.missing_pin": "No se encontró el PIN de KNULLI WebDrop.",
    "qr.state.no_network": "Sin conexión Wi-Fi",
    "qr.state.no_network_body": (
        "Conecta la consola a una red Wi-Fi para mostrar la dirección."
    ),
    "qr.state.port_busy": "El puerto ya está en uso.",
    "qr.state.port_busy_body": (
        "El puerto {port} no está disponible. Ciérralo o cambia el puerto "
        "en config.json."
    ),
    "qr.state.bind_error": "No se pudo iniciar el servidor.",
    "qr.state.bind_error_body": (
        "No se pudo abrir el puerto {port} (error {errno})."
    ),
    "qr.state.config_error": "La configuración no es válida.",
    "qr.state.config_error_body": (
        "Revisa el archivo config.json y vuelve a abrir la aplicación."
    ),
    "qr.state.table_error": "No se encontró la lista de sistemas.",
    "qr.state.table_error_body": (
        "Revisa es_systems.cfg en la consola."
    ),
    "qr.state.server_error": "El servidor se detuvo inesperadamente.",
    "qr.state.server_error_body": (
        "Cierra la aplicación y vuelve a abrirla."
    ),
    "qr.state.screen_error_body": (
        "Comprueba que SDL esté disponible y vuelve a intentarlo."
    ),
    "qr.state.already_open": "KNULLI WebDrop ya está abierto.",
    "qr.state.already_open_body": (
        "Cierra la otra ventana de KNULLI WebDrop antes de volver a abrirla."
    ),
    "qr.state.press_back": "Pulsa un botón para volver",

    # -- Classifier --------------------------------------------------------
    "classify.no_extension": "El archivo no tiene extensión.",
    "classify.unknown_extension": (
        "La extensión .{ext} no figura en es_systems.cfg."
    ),
    "classify.single_owner": "Solo {system} acepta .{ext}.",
    "classify.md_not_rom": "Un archivo .md no es una ROM de Mega Drive.",
    "classify.md_not_megadrive": "Un archivo .md no es una ROM de Mega Drive.",
    "classify.default_shared": (
        ".{ext} lo aceptan varios sistemas; por defecto {system}."
    ),
    "classify.ambiguous_shared": {
        "one": ".{ext} lo acepta {count} sistema.",
        "other": ".{ext} lo aceptan {count} sistemas.",
    },
    "classify.signature_header": "La cabecera del archivo indica {system}.",
    "classify.no_inner_roms": (
        "El archivo comprimido no contiene ninguna ROM reconocible."
    ),
    "classify.inner_mismatch": (
        "El contenido ({joined}) no corresponde a ningún sistema."
    ),
    "classify.inner_single": (
        "Dentro hay {joined}; solo {system} acepta ese contenido."
    ),
    "classify.inner_header": (
        "Dentro hay un .{ext} con cabecera de {system}."
    ),
    "classify.inner_default": "Dentro hay .{ext} y por defecto {system}.",
    "classify.inner_ambiguous": {
        "one": "Dentro hay {joined} y lo acepta {count} sistema.",
        "other": "Dentro hay {joined} y lo aceptan {count} sistemas.",
    },
    "classify.manual_system": "Elegiste {system}.",
    "classify.warning.container_extract": (
        "{system} no acepta .{ext}: extrae el archivo y sube su contenido."
    ),
    "classify.warning.container_maybe": (
        "{system} no acepta .{ext}: es posible que no aparezca."
    ),

    # -- Archives ----------------------------------------------------------
    "archive.zip.corrupt": "El .zip está corrupto.",
    "archive.zip.encrypted": "El .zip está cifrado.",
    "archive.zip.empty": "El .zip está vacío.",
    "archive.zip.too_many": "El .zip tiene demasiados archivos.",
    "archive.zip.too_large": "El .zip tiene nombres demasiado largos.",
    "archive.7z.corrupt_or_encrypted": "El .7z está corrupto o cifrado.",
    "archive.7z.encrypted": "El .7z está cifrado.",
    "archive.7z.empty": "El .7z está vacío.",
    "archive.7z.too_many": "El .7z tiene demasiados archivos.",
    "archive.7z.too_large": "El .7z tiene nombres demasiado largos.",
    "archive.7z.unavailable": "No se puede inspeccionar .7z en esta consola.",
    "archive.not_archive": "No es un archivo comprimido.",

    # -- Storage -----------------------------------------------------------
    "storage.empty_name": "El nombre está vacío.",
    "storage.invalid_utf8": "El nombre no es UTF-8 válido.",
    "storage.name_too_long": "El nombre es demasiado largo.",
    "storage.invalid_chars": "El nombre tiene caracteres no válidos.",
    "storage.dir_unreadable": "No se pudo leer la carpeta.",
    "storage.exists_file": "Ya existe un archivo con ese nombre.",
    "storage.exists_dir": "Ya existe una carpeta con ese nombre.",
    "storage.cross_device": (
        "No se pudo guardar el archivo: la carpeta temporal está en otro disco."
    ),
    "storage.save_failed": "No se pudo guardar el archivo.",
    "storage.not_in_source": "El archivo ya no está en ese sistema.",
    "storage.exists_dest": (
        "Ya existe un archivo con ese nombre en el sistema destino."
    ),
    "storage.move_failed": "No se pudo mover el archivo.",

    # -- Server ------------------------------------------------------------
    "server.too_many_connections": "Demasiadas conexiones. Inténtalo de nuevo.",
    "server.internal_error": "Error interno del servidor.",
    "server.not_found": "No encontrado.",
    "server.invalid_request": "Solicitud no válida.",
    "server.request_interrupted": "La solicitud se interrumpió.",
    "server.unauthorized": "No autorizado.",
    "server.invalid_pin": "PIN incorrecto o caducado.",
    "server.auth_disabled": "El acceso con PIN está desactivado.",
    "server.rate_limited": {
        "one": "Demasiados intentos. Espera {count} segundo.",
        "other": "Demasiados intentos. Espera {count} segundos.",
    },
    "server.pin_locked": (
        "Demasiados intentos. Cierra y vuelve a abrir KNULLI WebDrop en la "
        "consola para obtener un PIN nuevo."
    ),
    "server.session_expired": "Tu sesión ha caducado.",
    "server.cross_origin": "Origen no permitido.",
    "server.unsupported_media_type": "Tipo de contenido no admitido.",
    "server.invalid_config": "Ajuste no válido.",
    "server.settings_invalid": "Ajuste no válido.",
    "server.port_read_only": (
        "El puerto se cambia en el archivo de configuración de la consola."
    ),
    "server.config_write_failed": "No se pudo guardar la configuración.",
    "server.unknown_system": "Sistema desconocido.",
    "server.invalid_overwrite": "El parámetro overwrite no es válido.",
    "server.bad_overwrite": "El parámetro overwrite no es válido.",
    "server.transfer_encoding": "No se admite Transfer-Encoding.",
    "server.missing_length": "La subida no indica su tamaño.",
    "server.invalid_length": "Longitud no válida.",
    "server.bad_length": "Longitud no válida.",
    "server.too_large": "El archivo es demasiado grande.",
    "server.file_too_large": "El archivo es demasiado grande.",
    "server.no_space": "No hay espacio suficiente.",
    "server.upload_interrupted": "La subida se interrumpió.",
    "server.upload_closing": (
        "El servidor se está cerrando y no admite más subidas."
    ),
    "server.file_already_there": "El archivo ya está en ese sistema.",
    "server.already_in_system": "El archivo ya está en ese sistema.",
    "server.es_unreachable": "EmulationStation no respondió.",
    "server.manual_system": "Elegiste {system}.",
    "server.system_rejects_extension": (
        "{system} no acepta .{ext}: es posible que no aparezca."
    ),
    "server.unknown_error": "Error interno del servidor.",
    "server.overloaded": "Demasiadas conexiones. Inténtalo de nuevo.",
    "server.already_open": "KNULLI WebDrop ya está abierto.",

    # -- Web UI: brand, header and common ---------------------------------
    "ui.brand": "KNULLI WebDrop",
    "ui.noscript": "KNULLI WebDrop necesita JavaScript.",
    "ui.header.settings": "Ajustes",
    "ui.header.refresh": "Actualizar lista",
    "ui.header.logout": "Salir",
    "ui.free_space": "{size} libres",
    "ui.header.free_space": "{size} libres",
    "ui.common.close": "Cerrar",
    "ui.common.cancel": "Cancelar",
    "ui.common.confirm": "Confirmar",
    "ui.common.retry": "Reintentar",
    "ui.common.done": "Listo",
    "ui.language.label": "Idioma",
    "ui.language.es": "Español",
    "ui.language.en": "English",
    "ui.language.fr": "Français",
    "ui.language.it": "Italiano",
    "ui.language.de": "Deutsch",
    "ui.language.pt-BR": "Português (Brasil)",
    "ui.theme.label": "Tema",
    "ui.theme.button": "Tema: {name}",

    # -- Web UI: bay / drop zone ------------------------------------------
    "ui.drop.aria": "Zona para arrastrar archivos",
    "ui.drop.title": "Arrastra aquí tus ROMs o pulsa para elegirlas",
    "ui.drop.subtitle": (
        "Cada archivo se coloca solo en su sistema. Siempre puedes cambiarlo."
    ),
    "ui.drop.choose": "Elegir archivos",
    "ui.drop.dragging": "Suelta para añadir",
    "ui.bay.title.desktop": "Arrastra tus ROMs aquí o elige archivos",
    "ui.bay.title.touch": "Toca para elegir tus ROMs",
    "ui.bay.hint": (
        "Cada archivo va al sistema correcto. Puedes cambiarlo antes o "
        "después de subir."
    ),
    "ui.bay.choose": "Elegir archivos",
    "ui.bay.dragging": "Suelta para añadir",
    "ui.bay.systems": {
        "one": "{count} sistema",
        "other": "{count} sistemas",
    },

    # -- Web UI: tray and dock --------------------------------------------
    "ui.tray.title": "Bandeja",
    "ui.tray.aria": "Archivos en la bandeja",
    "ui.tray.clear": "Vaciar",
    "ui.tray.clear_busy": "Espera a que termine la subida o el movimiento",
    "ui.tray.empty.title": "Aún no hay archivos.",
    "ui.tray.empty.hint": "Elige tus ROMs arriba para prepararlos.",
    "ui.tray.count": {
        "one": "{count} archivo",
        "other": "{count} archivos",
    },
    "ui.tray.cleared": "Bandeja vaciada.",
    "ui.tray.removed": "{file} quitado de la lista.",
    "ui.dock.upload_one": "Subir 1 archivo",
    "ui.dock.upload_many": "Subir {count} archivos",
    "ui.dock.uploading": "Subiendo…",
    "ui.dock.moving": "Moviendo…",
    "ui.dock.comparing": "Comprobando archivos…",
    "ui.dock.ready": {
        "one": "{count} listo",
        "other": "{count} listos",
    },
    "ui.dock.attention": {
        "one": "{count} falta sistema",
        "other": "{count} faltan sistema",
    },
    "ui.dock.saved": {
        "one": "{count} guardado",
        "other": "{count} guardados",
    },
    "ui.dock.conflicts": {
        "one": "{count} conflicto",
        "other": "{count} conflictos",
    },
    "ui.dock.errors": {
        "one": "{count} error",
        "other": "{count} errores",
    },
    "ui.dock.review": {
        "one": "{count} por revisar",
        "other": "{count} por revisar",
    },
    "ui.dock.progress": "Subiendo {done} de {total} · {percent}",
    "ui.dock.moving_progress": "Moviendo archivo… {percent}",
    "ui.dock.offline": "Sin conexión con la consola",
    "ui.dock.busy_reason": "Espera a que termine la subida o el movimiento",
    "ui.dock.disabled.needs_system": (
        "Elige un sistema para los archivos pendientes"
    ),
    "ui.dock.disabled.conflict": "Resuelve el conflicto para continuar",
    "ui.dock.disabled.errors": "Revisa los errores para continuar",
    "ui.dock.disabled.none_ready": "No hay archivos listos",
    "ui.dock.progress.aria": "Progreso de la subida",
    "ui.progress.aria": "Progreso de la subida",
    "ui.progress.text": "{state}… {percent}",

    # -- Web UI: actions ---------------------------------------------------
    "ui.actions.upload": "Subir",
    "ui.actions.clear": "Limpiar",
    "ui.action.replace": "Reemplazar",
    "ui.action.skip": "Omitir",
    "ui.action.retry": "Reintentar",
    "ui.actions.replace": "Reemplazar",
    "ui.actions.skip": "Omitir",
    "ui.actions.retry": "Reintentar",
    "ui.actions.retry_move": "Reintentar movimiento",
    "ui.actions.remove": "Quitar",
    "ui.actions.remove_file": "Quitar {file}",
    "ui.actions.remove_saved": "Quitar de la lista {file}",
    "ui.actions.move_companion": "Mover también",

    # -- Web UI: order table labels (legacy table/mobile labels) -----------
    "ui.table.file": "Archivo",
    "ui.table.size": "Tamaño",
    "ui.table.system": "Sistema",
    "ui.table.status": "Estado",

    # -- Web UI: row states and substates ---------------------------------
    "state.clasificando": "Clasificando…",
    "state.listo": "Listo para subir",
    "state.elige-sistema": "Elige un sistema",
    "state.elige_sistema": "Elige un sistema",
    "state.falta-sistema": "Falta elegir el sistema",
    "state.subiendo": "Subiendo",
    "state.guardado": "Guardado",
    "state.revisar": "Guardado; revisa el sistema",
    "state.conflicto": "Conflicto",
    "state.error": "Error",
    "state.omitido": "Omitido",
    "state.moviendo": "Moviendo…",
    "state.error-mover": "No se pudo mover",
    "state.error_mover": "No se pudo mover",
    "ui.state.clasificando": "Clasificando…",
    "ui.state.listo": "Listo para subir",
    "ui.state.elige-sistema": "Elige un sistema",
    "ui.state.subiendo": "Subiendo",
    "ui.state.guardado": "Guardado",
    "ui.state.revisar": "Guardado; revisa el sistema",
    "ui.state.conflicto": "Conflicto",
    "ui.state.error": "Error",
    "ui.state.omitido": "Omitido",
    "ui.state.moviendo": "Moviendo…",
    "ui.state.error-mover": "No se pudo mover",
    "ui.badge.detected": "Detectado",
    "ui.badge.suggested": "Sugerido",
    "ui.badge.automatic": "Automático",
    "ui.badge.review": "Revisar",
    "ui.badge.conflict": "Conflicto",
    "ui.badge.error": "Error",
    "ui.row.classifying": "Comprobando archivo…",
    "ui.row.reading_zip": "Leyendo el ZIP…",
    "ui.row.searching_system": "Buscando sistema…",
    "ui.row.ready": "Listo para subir",
    "ui.row.auto.preview_reason": (
        "Parece {system}; se confirmará al subir."
    ),
    "ui.row.auto.deferred_reason": (
        "El sistema se decide al analizar el archivo."
    ),
    "ui.row.auto.sevenzip_reason": (
        "Los .7z se analizan en la consola al subir."
    ),
    "ui.row.missing_system": "Falta elegir el sistema",
    "ui.row.missing_system.upload422": (
        "No se pudo identificar el sistema. Elige uno y vuelve a subir."
    ),
    "ui.row.candidates": {
        "one": "{count} sistema acepta este archivo",
        "other": "{count} sistemas aceptan este archivo",
    },
    "ui.row.uploading": "Subiendo… {percent}",
    "ui.row.saved": "Guardado en {system}",
    "ui.row.review": "Guardado en {system}; revisa el sistema",
    "ui.row.conflict": (
        "Ya existe un archivo con este nombre en {system}"
    ),
    "ui.row.conflict_hint": "Reemplazar lo sobrescribe.",
    "ui.row.omitted": "Omitido",
    "ui.row.failed_check": "No se pudo comprobar",
    "ui.row.failed_upload": "No se pudo subir",
    "ui.row.moving_to": "Moviendo a {system}…",
    "ui.row.move_failed": (
        "No se pudo mover a {dest}. Sigue en {origin}."
    ),
    "ui.row.linked": "Vinculado con {files}",
    "ui.row.companion_away": "Su compañero está en {system}.",
    "ui.row.session_expired": (
        "Sesión expirada. Vuelve a iniciar sesión y reintenta."
    ),
    "ui.row.upload_interrupted": (
        "Subida interrumpida. Comprueba la conexión y vuelve a intentarlo."
    ),
    "ui.row.check_interrupted": (
        "No se pudo comprobar. Comprueba la conexión y vuelve a intentarlo."
    ),
    "ui.row.no_space": "No hay espacio suficiente. Quedan {free}.",
    "ui.row.too_large": "El archivo supera el tamaño máximo permitido.",
    "ui.row.archive_error": (
        "No se pudo leer el archivo comprimido."
    ),
    "ui.row.archive_error_hint": (
        "Puedes elegir un sistema manualmente o quitar el archivo."
    ),
    "ui.row.preview_confirm": "Se confirmará al subir",
    "ui.row.preview_pending_header": (
        "Se decidirá al subir (según la cabecera)"
    ),
    "ui.row.preview_fallback": (
        "No se pudo leer el índice del ZIP; se decidirá al subir."
    ),
    "ui.row.preview_changed": (
        "Guardado en {system}; la vista previa decía {preview}."
    ),
    "ui.row.move_conflict": (
        "Ya existe un archivo en {system}. Elige otro sistema."
    ),
    "ui.system.label": "Sistema",
    "ui.system.choose": "Elegir sistema",
    "ui.system.choose_for": (
        "Cambiar sistema de {file}. Sistema actual: {system}"
    ),
    "ui.system.change_saved_for": (
        "Cambiar sistema de {file}. Guardado en {system}"
    ),
    "ui.system.auto": "Automático",
    "ui.system.auto_sub": "Se decide al subir",
    "ui.system.searching": "Buscando sistema…",
    "ui.system.reading_zip": "Leyendo el ZIP…",
    "ui.note.remembered": "Tu elección anterior",
    "ui.note.companion": "Su compañero está en {system}.",
    "ui.note.system_applied": {
        "one": "Sistema aplicado a {file} y {count} archivo vinculado",
        "other": "Sistema aplicado a {file} y {count} archivos vinculados",
    },

    # -- Web UI: system picker --------------------------------------------
    "ui.picker.title": "Elige un sistema",
    "ui.picker.aria": "Elige un sistema",
    "ui.picker.heading": "Elegir sistema",
    "ui.picker.context": "Para {file}",
    "ui.picker.auto_note": (
        "Automático: la consola decide el sistema al subir"
    ),
    "ui.picker.search": "Buscar sistema…",
    "ui.picker.search_aria": "Buscar sistema",
    "ui.picker.search_placeholder": "Nombre, sigla o extensión",
    "ui.picker.search_hint": (
        "Filtra por nombre, abreviatura o extensión."
    ),
    "ui.picker.clear_search": "Borrar búsqueda",
    "ui.picker.close": "Cerrar",
    "ui.picker.automatic": "Automático",
    "ui.picker.automatic_meta": "Se decide al subir",
    "ui.picker.suggested": "Sugeridos",
    "ui.picker.recent": "Recientes",
    "ui.picker.all": "Todos los sistemas",
    "ui.picker.results": "Resultados",
    "ui.picker.current": "Actual",
    "ui.picker.selected": "Seleccionado",
    "ui.picker.selected_live": "{system} seleccionado",
    "ui.picker.empty": "No se encontraron sistemas.",
    "ui.picker.empty_title": "No hay sistemas que coincidan con «{q}».",
    "ui.picker.empty_hint": (
        "Prueba con el nombre, una sigla o una extensión (por ejemplo "
        "«snes» o «.sfc»)."
    ),
    "ui.picker.empty_show_all": "Ver todos los sistemas",
    "ui.picker.no_results": "Sin resultados",
    "ui.picker.count": {
        "one": "{count} sistema",
        "other": "{count} sistemas",
    },
    "ui.picker.candidates_more": {
        "one": "{count} sistema acepta este archivo; muestra 5.",
        "other": "{count} sistemas aceptan este archivo; muestra 5.",
    },
    "ui.picker.linked_note": "También se cambiará: {files}",
    "ui.select.placeholder": "Elige un sistema…",
    "ui.select.auto": "Se decide al subir",
    "ui.select.suggested": "Sugeridos",
    "ui.select.all": "Todos",

    # -- Web UI: PIN login -------------------------------------------------
    "ui.login.heading": "Acceso",
    "ui.login.title": "Conecta con tu consola",
    "ui.login.lead": "Escribe el PIN que muestra la consola.",
    "ui.login.label": (
        "Escribe el PIN de 6 dígitos que muestra la consola en "
        "Tools → KNULLI WebDrop."
    ),
    "ui.login.pin_label": "PIN de 6 cifras",
    "ui.login.hint": (
        "Solo números; puedes pegar el PIN con espacios."
    ),
    "ui.login.pin_hint": "Solo números, por ejemplo 482913.",
    "ui.login.submit": "Entrar",
    "ui.login.checking": "Comprobando…",
    "ui.login.submitting": "Comprobando PIN…",
    "ui.login.success": "Sesión iniciada.",
    "ui.login.format_error": "Escribe los 6 dígitos del PIN.",
    "ui.login.missing": "Escribe los 6 dígitos del PIN.",
    "ui.login.invalid": (
        "PIN incorrecto o caducado. Abre Tools → KNULLI WebDrop en la "
        "consola para ver el PIN actual."
    ),
    "ui.login.wrong": (
        "PIN incorrecto. Comprueba los 6 dígitos que muestra la consola."
    ),
    "ui.login.rate_limited": {
        "one": "Demasiados intentos. Espera {count} segundo.",
        "other": "Demasiados intentos. Espera {count} segundos.",
    },
    "ui.login.too_many": (
        "Demasiados intentos. Espera {seconds} s antes de volver a probar."
    ),
    "ui.login.can_retry": "Puedes volver a intentarlo.",
    "ui.login.locked": (
        "Demasiados intentos. Cierra y vuelve a abrir KNULLI WebDrop en la "
        "consola para obtener un PIN nuevo."
    ),
    "ui.login.rate_wait": (
        "Demasiados intentos. Espera unos minutos antes de volver a probar."
    ),
    "ui.login.session_expired": (
        "Tu sesión ha caducado. Escribe el PIN que muestra la consola."
    ),
    "ui.login.session_expired_long": (
        "Tu sesión expiró. Escribe el PIN que muestra la consola para "
        "continuar."
    ),
    "ui.login.network": "No se pudo conectar con la consola.",
    "ui.login.network_long": (
        "No se pudo conectar con la consola. Comprueba la red Wi-Fi. Si la "
        "app está cerrada, abre Tools → KNULLI WebDrop en la consola."
    ),
    "ui.login.server_stopped": (
        "KNULLI WebDrop no está en marcha. Abre Tools → KNULLI WebDrop en "
        "la consola para iniciarlo."
    ),
    "ui.login.instructions": (
        "En la consola, abre Tools → KNULLI WebDrop: el PIN de 6 cifras "
        "aparece debajo del código QR."
    ),
    "ui.login.scan_alternative": (
        "También puedes escanear el código QR con la cámara."
    ),
    "ui.login.logout": "Cerrar sesión en este dispositivo",
    "ui.login.logout_busy": (
        "Espera a que termine la subida para cerrar sesión."
    ),
    "ui.login.logged_out": "Sesión cerrada.",

    # -- Web UI: settings --------------------------------------------------
    "ui.settings.open": "Abrir ajustes",
    "ui.settings.heading": "Ajustes",
    "ui.settings.close": "Cerrar",
    "ui.settings.done": "Listo",
    "ui.settings.save": "Guardar",
    "ui.settings.saved": "Ajustes guardados.",
    "ui.settings.save_error": "No se pudieron guardar los ajustes.",
    "ui.settings.invalid": "Ajuste no válido.",
    "ui.settings.language": "Idioma",
    "ui.settings.language_browser": "Idioma de este navegador",
    "ui.settings.language_console": (
        "Idioma de la consola y del código QR"
    ),
    "ui.settings.language_console_note": (
        "Se aplica a la pantalla de la consola la próxima vez que abras la app."
    ),
    "ui.settings.theme": "Tema",
    "ui.settings.theme_note": (
        "El tema se aplica al instante en la web y a la pantalla de la "
        "consola la próxima vez que abras la app."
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
    "ui.settings.security": "Seguridad",
    "ui.settings.pin_section": "PIN de acceso",
    "ui.settings.pin_toggle": "Pedir PIN al abrir la app",
    "ui.settings.pin_toggle_short": "Pedir PIN al conectar",
    "ui.settings.pin_off_warning": (
        "El PIN está desactivado. Cualquier dispositivo en esta red puede "
        "subir archivos y cambiar ajustes mientras la app esté abierta."
    ),
    "ui.settings.pin_on_info": (
        "El PIN cambia cada vez que abres la app y se muestra en la consola."
    ),
    "ui.settings.pin_off_help": (
        "Desactivado: cualquiera en tu red Wi-Fi puede usar WebDrop "
        "mientras la app esté abierta en la consola."
    ),
    "ui.settings.pin_on_help": (
        "Activado: la consola muestra un PIN de 6 cifras cada vez que "
        "abres la app."
    ),
    "ui.settings.pin_enable_warn": (
        "Al activarlo, la consola mostrará un PIN de 6 cifras cada vez que "
        "abras KNULLI WebDrop. Los dispositivos conectados tendrán que "
        "escribir el PIN nuevo la próxima vez."
    ),
    "ui.settings.pin_disable_warn": (
        "Al desactivarlo, cualquiera en tu red Wi-Fi podrá abrir WebDrop y "
        "subir archivos sin PIN mientras la app esté abierta en la consola."
    ),
    "ui.settings.pin_next_activation": (
        "El cambio se aplica la próxima vez que abras Tools → KNULLI WebDrop."
    ),
    "ui.settings.pin_enable_confirm": "Activar PIN",
    "ui.settings.pin_disable_confirm": "Desactivar PIN",
    "ui.settings.pin_enabled": "PIN activado.",
    "ui.settings.pin_disabled": "PIN desactivado.",
    "ui.settings.cancel": "Cancelar",
    "ui.settings.confirm": "Confirmar",
    "ui.settings.server": "Servidor",
    "ui.settings.server_status": "Estado",
    "ui.settings.server_status_value": (
        "Activo mientras KNULLI WebDrop esté abierto en la consola"
    ),
    "ui.settings.port": "Puerto",
    "ui.settings.port_note": (
        "El puerto se configura en el archivo de configuración de la "
        "consola. Reinicia la app para aplicar cambios."
    ),
    "ui.settings.server_mode": "Modo",
    "ui.settings.mode_always_on": "Siempre encendido",
    "ui.settings.mode_on_demand": "Bajo demanda",
    "ui.settings.idle_timeout": "Apagar tras inactividad (minutos)",
    "ui.settings.server_status_label": "Estado del servidor",
    "ui.settings.running": "En marcha",
    "ui.settings.stopped": "Detenido",
    "ui.settings.stop_server": "Detener servidor",
    "ui.settings.restart_required": (
        "Algunos cambios se aplican al reiniciar la app."
    ),
    "ui.settings.refresh": "Recargar lista de juegos",
    "ui.settings.refreshing": "Recargando…",
    "ui.settings.refresh_done": "Lista de juegos actualizada.",
    "ui.settings.refresh_busy": (
        "Espera a que termine la subida para recargar."
    ),
    "ui.settings.session": "Sesión",
    "ui.settings.logout": "Cerrar sesión en este dispositivo",
    "ui.settings.logout_busy": (
        "Espera a que termine la subida para cerrar sesión."
    ),
    "ui.settings.logout_done": "Sesión cerrada.",
    "ui.settings.version": "Versión {version}",
    "ui.settings.busy": (
        "Espera a que termine la subida o el movimiento"
    ),

    # -- Web UI: offline ---------------------------------------------------
    "ui.offline.title": "Sin conexión con la consola",
    "ui.offline.body": (
        "Comprueba que la consola esté encendida y en la misma red Wi-Fi. "
        "Para activar WebDrop, abre Tools → KNULLI WebDrop en la consola. "
        "El servidor se apaga cuando cierras esa pantalla."
    ),
    "ui.offline.wifi": "Tu dispositivo no tiene conexión Wi-Fi.",
    "ui.offline.retry": "Reintentar",
    "ui.offline.reconnect": "Reintentar conexión",
    "ui.offline.retrying": "Comprobando conexión…",
    "ui.offline.restored": "Conexión restablecida.",
    "ui.offline.lost_title": "Se perdió la conexión con la consola.",
    "ui.offline.lost_body": (
        "Si la app está cerrada, vuelve a abrir Tools → KNULLI WebDrop en "
        "la consola."
    ),
    "ui.offline.cannot_reach": "No se pudo conectar con la consola.",

    # -- Web UI: notices, errors and live announcements --------------------
    "ui.notice.list_updated": "Lista actualizada",
    "ui.notice.moved": "Movido a {system}.",
    "ui.notice.removed": "{file} quitado de la lista.",
    "ui.notice.cleared": "Bandeja vaciada.",
    "ui.notice.moved_to": "{file} movido a {system}.",
    "ui.notice.system_selected": "{system} seleccionado.",
    "ui.error.missing_result": "El servidor no devolvió un resultado.",
    "ui.error.unauthorized": "No autorizado.",
    "ui.error.http": "Error {status}.",
    "ui.error.network": "No se pudo conectar con la consola.",
    "ui.error.server_stopped": (
        "KNULLI WebDrop no está en marcha. Abre Tools → KNULLI WebDrop en "
        "la consola para iniciarlo."
    ),
    "ui.error.es_down": (
        "EmulationStation no respondió: el juego aparecerá tras un rescaneo."
    ),
    "ui.error.offline": "No se pudo conectar con la consola.",
    "ui.es.unavailable": (
        "EmulationStation no respondió; el juego aparecerá tras actualizar "
        "la lista."
    ),
    "ui.live.lang_changed": "Idioma cambiado a español.",
    "ui.live.theme_changed": "Tema {name} aplicado.",
    "ui.live.batch_start": {
        "one": "Subiendo {count} archivo.",
        "other": "Subiendo {count} archivos.",
    },
    "ui.live.batch_done": (
        "Subida terminada: {saved} guardados, {failed} con error."
    ),
    "ui.live.cleared": "Bandeja vaciada.",
    "ui.live.removed": "{file} quitado de la lista.",
    "ui.live.selected": "{system} seleccionado.",
    "ui.live.moved": "{file} movido a {system}.",
    "ui.live.system_applied": {
        "one": "Sistema aplicado a {file} y {count} archivo vinculado",
        "other": "Sistema aplicado a {file} y {count} archivos vinculados",
    },
    "ui.live.upload_done": "{file} guardado en {system}",
    "ui.live.conflict": "Conflicto en {file}: ya existe en {system}",
    "ui.live.upload_failed": "No se pudo subir {file}",
    "ui.live.move_failed": "No se pudo mover {file} a {system}",
    "ui.live.session_started": "Sesión iniciada.",
    "ui.live.session_ended": "Sesión cerrada.",
}

_EN = {
    # -- QR screen ---------------------------------------------------------
    "qr.footer.scan": "Scan the code with your phone",
    "qr.footer.scan_or_pin": "Scan the code or enter the PIN",
    "qr.footer.back": "Press any button to go back",
    "qr.pin.label": "PIN {pin}",
    "qr.fallback.open": "Open this address on your phone:",
    "qr.fallback.open_ascii": "Open this address on your phone:",
    "qr.error.qr_failed": "Could not generate the QR code.",
    "qr.error.port_invalid": "The port must be between 1 and 65535.",
    "qr.error.png_write_failed": "Could not write the PNG: {error}",
    "qr.error.missing_pin": "The KNULLI WebDrop PIN was not found.",
    "qr.state.no_network": "No Wi-Fi connection",
    "qr.state.no_network_body": (
        "Connect the console to a Wi-Fi network to show the address."
    ),
    "qr.state.port_busy": "The port is already in use.",
    "qr.state.port_busy_body": (
        "Port {port} is not available. Close the other app or change the "
        "port in config.json."
    ),
    "qr.state.bind_error": "Could not start the server.",
    "qr.state.bind_error_body": (
        "Could not open port {port} (error {errno})."
    ),
    "qr.state.config_error": "The configuration is invalid.",
    "qr.state.config_error_body": (
        "Check config.json and open the app again."
    ),
    "qr.state.table_error": "The system list was not found.",
    "qr.state.table_error_body": (
        "Check es_systems.cfg on the console."
    ),
    "qr.state.server_error": "The server stopped unexpectedly.",
    "qr.state.server_error_body": (
        "Close the app and open it again."
    ),
    "qr.state.screen_error_body": (
        "Check that SDL is available and try again."
    ),
    "qr.state.already_open": "KNULLI WebDrop is already open.",
    "qr.state.already_open_body": (
        "Close the other KNULLI WebDrop window before opening it again."
    ),
    "qr.state.press_back": "Press any button to go back",

    # -- Classifier --------------------------------------------------------
    "classify.no_extension": "The file has no extension.",
    "classify.unknown_extension": (
        "The .{ext} extension is not listed in es_systems.cfg."
    ),
    "classify.single_owner": "Only {system} accepts .{ext}.",
    "classify.md_not_rom": "A .md file is not a Mega Drive ROM.",
    "classify.md_not_megadrive": "A .md file is not a Mega Drive ROM.",
    "classify.default_shared": (
        ".{ext} is accepted by several systems; {system} by default."
    ),
    "classify.ambiguous_shared": {
        "one": ".{ext} is accepted by {count} system.",
        "other": ".{ext} is accepted by {count} systems.",
    },
    "classify.signature_header": "The file header indicates {system}.",
    "classify.no_inner_roms": (
        "The archive does not contain any recognizable ROM."
    ),
    "classify.inner_mismatch": (
        "The contents ({joined}) do not match any system."
    ),
    "classify.inner_single": (
        "It contains {joined}; only {system} accepts that content."
    ),
    "classify.inner_header": (
        "It contains a .{ext} with a {system} header."
    ),
    "classify.inner_default": "It contains .{ext}; {system} by default.",
    "classify.inner_ambiguous": {
        "one": "It contains {joined} and {count} system accepts it.",
        "other": "It contains {joined} and {count} systems accept it.",
    },
    "classify.manual_system": "You chose {system}.",
    "classify.warning.container_extract": (
        "{system} does not accept .{ext}: extract the file and upload its "
        "contents."
    ),
    "classify.warning.container_maybe": (
        "{system} does not accept .{ext}: it may not appear."
    ),

    # -- Archives ----------------------------------------------------------
    "archive.zip.corrupt": "The .zip is corrupt.",
    "archive.zip.encrypted": "The .zip is encrypted.",
    "archive.zip.empty": "The .zip is empty.",
    "archive.zip.too_many": "The .zip contains too many files.",
    "archive.zip.too_large": "The .zip has file names that are too long.",
    "archive.7z.corrupt_or_encrypted": "The .7z is corrupt or encrypted.",
    "archive.7z.encrypted": "The .7z is encrypted.",
    "archive.7z.empty": "The .7z is empty.",
    "archive.7z.too_many": "The .7z contains too many files.",
    "archive.7z.too_large": "The .7z has file names that are too long.",
    "archive.7z.unavailable": "This console cannot inspect .7z files.",
    "archive.not_archive": "It is not an archive.",

    # -- Storage -----------------------------------------------------------
    "storage.empty_name": "The name is empty.",
    "storage.invalid_utf8": "The name is not valid UTF-8.",
    "storage.name_too_long": "The name is too long.",
    "storage.invalid_chars": "The name has invalid characters.",
    "storage.dir_unreadable": "Could not read the folder.",
    "storage.exists_file": "A file with that name already exists.",
    "storage.exists_dir": "A folder with that name already exists.",
    "storage.cross_device": (
        "Could not save the file: the temporary folder is on another disk."
    ),
    "storage.save_failed": "Could not save the file.",
    "storage.not_in_source": "The file is no longer in that system.",
    "storage.exists_dest": (
        "A file with that name already exists in the destination system."
    ),
    "storage.move_failed": "Could not move the file.",

    # -- Server ------------------------------------------------------------
    "server.too_many_connections": "Too many connections. Try again.",
    "server.internal_error": "Internal server error.",
    "server.not_found": "Not found.",
    "server.invalid_request": "Invalid request.",
    "server.request_interrupted": "The request was interrupted.",
    "server.unauthorized": "Not authorized.",
    "server.invalid_pin": "Incorrect or expired PIN.",
    "server.auth_disabled": "PIN sign-in is disabled.",
    "server.rate_limited": {
        "one": "Too many attempts. Wait {count} second.",
        "other": "Too many attempts. Wait {count} seconds.",
    },
    "server.pin_locked": (
        "Too many attempts. Close and reopen KNULLI WebDrop on the console "
        "to get a new PIN."
    ),
    "server.session_expired": "Your session has expired.",
    "server.cross_origin": "Origin not allowed.",
    "server.unsupported_media_type": "Unsupported content type.",
    "server.invalid_config": "Invalid setting.",
    "server.settings_invalid": "Invalid setting.",
    "server.port_read_only": (
        "The port is set in the console's configuration file."
    ),
    "server.config_write_failed": "Could not save the configuration.",
    "server.unknown_system": "Unknown system.",
    "server.invalid_overwrite": "The overwrite parameter is not valid.",
    "server.bad_overwrite": "The overwrite parameter is not valid.",
    "server.transfer_encoding": "Transfer-Encoding is not supported.",
    "server.missing_length": "The upload does not specify its size.",
    "server.invalid_length": "Invalid length.",
    "server.bad_length": "Invalid length.",
    "server.too_large": "The file is too large.",
    "server.file_too_large": "The file is too large.",
    "server.no_space": "Not enough free space.",
    "server.upload_interrupted": "The upload was interrupted.",
    "server.upload_closing": (
        "The server is closing and is not accepting more uploads."
    ),
    "server.file_already_there": "The file is already in that system.",
    "server.already_in_system": "The file is already in that system.",
    "server.es_unreachable": "EmulationStation did not respond.",
    "server.manual_system": "You chose {system}.",
    "server.system_rejects_extension": (
        "{system} does not accept .{ext}: it may not appear."
    ),
    "server.unknown_error": "Internal server error.",
    "server.overloaded": "Too many connections. Try again.",
    "server.already_open": "KNULLI WebDrop is already open.",

    # -- Web UI: brand, header and common ---------------------------------
    "ui.brand": "KNULLI WebDrop",
    "ui.noscript": "KNULLI WebDrop needs JavaScript.",
    "ui.header.settings": "Settings",
    "ui.header.refresh": "Refresh list",
    "ui.header.logout": "Sign out",
    "ui.free_space": "{size} free",
    "ui.header.free_space": "{size} free",
    "ui.common.close": "Close",
    "ui.common.cancel": "Cancel",
    "ui.common.confirm": "Confirm",
    "ui.common.retry": "Retry",
    "ui.common.done": "Done",
    "ui.language.label": "Language",
    "ui.language.es": "Español",
    "ui.language.en": "English",
    "ui.language.fr": "Français",
    "ui.language.it": "Italiano",
    "ui.language.de": "Deutsch",
    "ui.language.pt-BR": "Português (Brasil)",
    "ui.theme.label": "Theme",
    "ui.theme.button": "Theme: {name}",

    # -- Web UI: bay / drop zone ------------------------------------------
    "ui.drop.aria": "File drop zone",
    "ui.drop.title": "Drag your ROMs here or tap to choose",
    "ui.drop.subtitle": (
        "Each file is placed in its system automatically. You can always "
        "change it."
    ),
    "ui.drop.choose": "Choose files",
    "ui.drop.dragging": "Drop to add",
    "ui.bay.title.desktop": "Drop your ROMs here or choose files",
    "ui.bay.title.touch": "Tap to choose your ROMs",
    "ui.bay.hint": (
        "Each file goes to the right system. You can change it before or "
        "after uploading."
    ),
    "ui.bay.choose": "Choose files",
    "ui.bay.dragging": "Drop to add",
    "ui.bay.systems": {
        "one": "{count} system",
        "other": "{count} systems",
    },

    # -- Web UI: tray and dock --------------------------------------------
    "ui.tray.title": "Tray",
    "ui.tray.aria": "Files in the tray",
    "ui.tray.clear": "Clear",
    "ui.tray.clear_busy": "Wait for the upload or move to finish",
    "ui.tray.empty.title": "No files yet.",
    "ui.tray.empty.hint": "Choose your ROMs above to get ready.",
    "ui.tray.count": {
        "one": "{count} file",
        "other": "{count} files",
    },
    "ui.tray.cleared": "Tray cleared.",
    "ui.tray.removed": "{file} removed from the list.",
    "ui.dock.upload_one": "Upload 1 file",
    "ui.dock.upload_many": "Upload {count} files",
    "ui.dock.uploading": "Uploading…",
    "ui.dock.moving": "Moving…",
    "ui.dock.comparing": "Checking files…",
    "ui.dock.ready": {
        "one": "{count} ready",
        "other": "{count} ready",
    },
    "ui.dock.attention": {
        "one": "{count} needs a system",
        "other": "{count} need a system",
    },
    "ui.dock.saved": {
        "one": "{count} saved",
        "other": "{count} saved",
    },
    "ui.dock.conflicts": {
        "one": "{count} conflict",
        "other": "{count} conflicts",
    },
    "ui.dock.errors": {
        "one": "{count} error",
        "other": "{count} errors",
    },
    "ui.dock.review": {
        "one": "{count} to review",
        "other": "{count} to review",
    },
    "ui.dock.progress": "Uploading {done} of {total} · {percent}",
    "ui.dock.moving_progress": "Moving file… {percent}",
    "ui.dock.offline": "Can't reach the console",
    "ui.dock.busy_reason": "Wait for the upload or move to finish",
    "ui.dock.disabled.needs_system": (
        "Choose a system for the waiting files"
    ),
    "ui.dock.disabled.conflict": "Resolve the conflict to continue",
    "ui.dock.disabled.errors": "Check the errors to continue",
    "ui.dock.disabled.none_ready": "No files are ready",
    "ui.dock.progress.aria": "Upload progress",
    "ui.progress.aria": "Upload progress",
    "ui.progress.text": "{state}… {percent}",

    # -- Web UI: actions ---------------------------------------------------
    "ui.actions.upload": "Upload",
    "ui.actions.clear": "Clear",
    "ui.action.replace": "Replace",
    "ui.action.skip": "Skip",
    "ui.action.retry": "Retry",
    "ui.actions.replace": "Replace",
    "ui.actions.skip": "Skip",
    "ui.actions.retry": "Retry",
    "ui.actions.retry_move": "Retry move",
    "ui.actions.remove": "Remove",
    "ui.actions.remove_file": "Remove {file}",
    "ui.actions.remove_saved": "Remove {file} from the list",
    "ui.actions.move_companion": "Move too",

    # -- Web UI: order table labels (legacy table/mobile labels) -----------
    "ui.table.file": "File",
    "ui.table.size": "Size",
    "ui.table.system": "System",
    "ui.table.status": "Status",

    # -- Web UI: row states and substates ---------------------------------
    "state.clasificando": "Classifying…",
    "state.listo": "Ready to upload",
    "state.elige-sistema": "Choose a system",
    "state.elige_sistema": "Choose a system",
    "state.falta-sistema": "Choose a system",
    "state.subiendo": "Uploading",
    "state.guardado": "Saved",
    "state.revisar": "Saved; check the system",
    "state.conflicto": "Conflict",
    "state.error": "Error",
    "state.omitido": "Skipped",
    "state.moviendo": "Moving…",
    "state.error-mover": "Could not move",
    "state.error_mover": "Could not move",
    "ui.state.clasificando": "Classifying…",
    "ui.state.listo": "Ready to upload",
    "ui.state.elige-sistema": "Choose a system",
    "ui.state.subiendo": "Uploading",
    "ui.state.guardado": "Saved",
    "ui.state.revisar": "Saved; check the system",
    "ui.state.conflicto": "Conflict",
    "ui.state.error": "Error",
    "ui.state.omitido": "Skipped",
    "ui.state.moviendo": "Moving…",
    "ui.state.error-mover": "Could not move",
    "ui.badge.detected": "Detected",
    "ui.badge.suggested": "Suggested",
    "ui.badge.automatic": "Automatic",
    "ui.badge.review": "Review",
    "ui.badge.conflict": "Conflict",
    "ui.badge.error": "Error",
    "ui.row.classifying": "Checking file…",
    "ui.row.reading_zip": "Reading the ZIP…",
    "ui.row.searching_system": "Finding system…",
    "ui.row.ready": "Ready to upload",
    "ui.row.auto.preview_reason": (
        "Looks like {system}; it will be confirmed on upload."
    ),
    "ui.row.auto.deferred_reason": (
        "The system is decided when the file is analyzed."
    ),
    "ui.row.auto.sevenzip_reason": (
        ".7z files are analyzed on the console when uploaded."
    ),
    "ui.row.missing_system": "Choose a system",
    "ui.row.missing_system.upload422": (
        "Couldn't identify the system. Choose one and upload again."
    ),
    "ui.row.candidates": {
        "one": "{count} system accepts this file",
        "other": "{count} systems accept this file",
    },
    "ui.row.uploading": "Uploading… {percent}",
    "ui.row.saved": "Saved to {system}",
    "ui.row.review": "Saved to {system}; check the system",
    "ui.row.conflict": (
        "A file with that name already exists in {system}"
    ),
    "ui.row.conflict_hint": "Replacing overwrites it.",
    "ui.row.omitted": "Skipped",
    "ui.row.failed_check": "Couldn't check",
    "ui.row.failed_upload": "Couldn't upload",
    "ui.row.moving_to": "Moving to {system}…",
    "ui.row.move_failed": (
        "Couldn't move to {dest}. It is still in {origin}."
    ),
    "ui.row.linked": "Linked with {files}",
    "ui.row.companion_away": "Its companion is in {system}.",
    "ui.row.session_expired": (
        "Session expired. Sign in again and retry."
    ),
    "ui.row.upload_interrupted": (
        "Upload interrupted. Check the connection and try again."
    ),
    "ui.row.check_interrupted": (
        "Couldn't check. Check the connection and try again."
    ),
    "ui.row.no_space": "Not enough space. {free} left.",
    "ui.row.too_large": "The file exceeds the maximum allowed size.",
    "ui.row.archive_error": "Could not read the archive.",
    "ui.row.archive_error_hint": (
        "You can choose a system manually or remove the file."
    ),
    "ui.row.preview_confirm": "Will be confirmed on upload",
    "ui.row.preview_pending_header": (
        "Decided on upload (from the header)"
    ),
    "ui.row.preview_fallback": (
        "Couldn't read the ZIP index; it will be decided on upload."
    ),
    "ui.row.preview_changed": (
        "Saved to {system}; the preview said {preview}."
    ),
    "ui.row.move_conflict": (
        "A file already exists in {system}. Choose another system."
    ),
    "ui.system.label": "System",
    "ui.system.choose": "Choose system",
    "ui.system.choose_for": (
        "Change system for {file}. Current system: {system}"
    ),
    "ui.system.change_saved_for": (
        "Change system for {file}. Saved to {system}"
    ),
    "ui.system.auto": "Automatic",
    "ui.system.auto_sub": "Chosen on upload",
    "ui.system.searching": "Finding system…",
    "ui.system.reading_zip": "Reading the ZIP…",
    "ui.note.remembered": "Your previous choice",
    "ui.note.companion": "Its companion is in {system}.",
    "ui.note.system_applied": {
        "one": "System applied to {file} and {count} linked file",
        "other": "System applied to {file} and {count} linked files",
    },

    # -- Web UI: system picker --------------------------------------------
    "ui.picker.title": "Choose a system",
    "ui.picker.aria": "Choose a system",
    "ui.picker.heading": "Choose system",
    "ui.picker.context": "For {file}",
    "ui.picker.auto_note": (
        "Automatic: the console decides the system on upload"
    ),
    "ui.picker.search": "Search systems…",
    "ui.picker.search_aria": "Search systems",
    "ui.picker.search_placeholder": "Name, alias or extension",
    "ui.picker.search_hint": (
        "Filter by name, alias or extension."
    ),
    "ui.picker.clear_search": "Clear search",
    "ui.picker.close": "Close",
    "ui.picker.automatic": "Automatic",
    "ui.picker.automatic_meta": "Chosen on upload",
    "ui.picker.suggested": "Suggested",
    "ui.picker.recent": "Recent",
    "ui.picker.all": "All systems",
    "ui.picker.results": "Results",
    "ui.picker.current": "Current",
    "ui.picker.selected": "Selected",
    "ui.picker.selected_live": "{system} selected",
    "ui.picker.empty": "No systems found.",
    "ui.picker.empty_title": "No systems match “{q}”.",
    "ui.picker.empty_hint": (
        "Try the name, an alias or an extension (for example “snes” or "
        "“.sfc”)."
    ),
    "ui.picker.empty_show_all": "Show all systems",
    "ui.picker.no_results": "No results",
    "ui.picker.count": {
        "one": "{count} system",
        "other": "{count} systems",
    },
    "ui.picker.candidates_more": {
        "one": "{count} system accepts this file; showing 5.",
        "other": "{count} systems accept this file; showing 5.",
    },
    "ui.picker.linked_note": "Also changes: {files}",
    "ui.select.placeholder": "Choose a system…",
    "ui.select.auto": "Decided on upload",
    "ui.select.suggested": "Suggested",
    "ui.select.all": "All",

    # -- Web UI: PIN login -------------------------------------------------
    "ui.login.heading": "Sign in",
    "ui.login.title": "Connect to your console",
    "ui.login.lead": "Enter the PIN shown on the console.",
    "ui.login.label": (
        "Enter the 6-digit PIN shown on the console under "
        "Tools → KNULLI WebDrop."
    ),
    "ui.login.pin_label": "6-digit PIN",
    "ui.login.hint": (
        "Digits only; you can paste the PIN with spaces."
    ),
    "ui.login.pin_hint": "Digits only, for example 482913.",
    "ui.login.submit": "Sign in",
    "ui.login.checking": "Checking…",
    "ui.login.submitting": "Checking PIN…",
    "ui.login.success": "Signed in.",
    "ui.login.format_error": "Enter the 6 digits of the PIN.",
    "ui.login.missing": "Enter the 6 digits of the PIN.",
    "ui.login.invalid": (
        "Incorrect or expired PIN. Open Tools → KNULLI WebDrop on the "
        "console to see the current PIN."
    ),
    "ui.login.wrong": (
        "Incorrect PIN. Check the 6 digits shown on the console."
    ),
    "ui.login.rate_limited": {
        "one": "Too many attempts. Wait {count} second.",
        "other": "Too many attempts. Wait {count} seconds.",
    },
    "ui.login.too_many": (
        "Too many attempts. Wait {seconds} s before trying again."
    ),
    "ui.login.can_retry": "You can try again.",
    "ui.login.locked": (
        "Too many attempts. Close and reopen KNULLI WebDrop on the console "
        "to get a new PIN."
    ),
    "ui.login.rate_wait": (
        "Too many attempts. Wait a few minutes before trying again."
    ),
    "ui.login.session_expired": (
        "Your session has expired. Enter the PIN shown on the console."
    ),
    "ui.login.session_expired_long": (
        "Your session expired. Enter the PIN shown on the console to "
        "continue."
    ),
    "ui.login.network": "Could not connect to the console.",
    "ui.login.network_long": (
        "Couldn't reach the console. Check Wi-Fi. If the app is closed, "
        "open Tools → KNULLI WebDrop on the console."
    ),
    "ui.login.server_stopped": (
        "KNULLI WebDrop is not running. Open Tools → KNULLI WebDrop on the "
        "console to start it."
    ),
    "ui.login.instructions": (
        "On the console, open Tools → KNULLI WebDrop: the 6-digit PIN "
        "appears below the QR code."
    ),
    "ui.login.scan_alternative": (
        "You can also scan the QR code with your camera."
    ),
    "ui.login.logout": "Sign out on this device",
    "ui.login.logout_busy": (
        "Wait for uploads to finish before signing out."
    ),
    "ui.login.logged_out": "Signed out.",

    # -- Web UI: settings --------------------------------------------------
    "ui.settings.open": "Open settings",
    "ui.settings.heading": "Settings",
    "ui.settings.close": "Close",
    "ui.settings.done": "Done",
    "ui.settings.save": "Save",
    "ui.settings.saved": "Settings saved.",
    "ui.settings.save_error": "Could not save the settings.",
    "ui.settings.invalid": "Invalid setting.",
    "ui.settings.language": "Language",
    "ui.settings.language_browser": "Language in this browser",
    "ui.settings.language_console": "Console and QR code language",
    "ui.settings.language_console_note": (
        "Applies to the console screen the next time you open the app."
    ),
    "ui.settings.theme": "Theme",
    "ui.settings.theme_note": (
        "The theme applies immediately on the web and on the console screen "
        "the next time you open the app."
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
    "ui.settings.security": "Security",
    "ui.settings.pin_section": "Access PIN",
    "ui.settings.pin_toggle": "Require a PIN when the app opens",
    "ui.settings.pin_toggle_short": "Ask for a PIN when connecting",
    "ui.settings.pin_off_warning": (
        "PIN is off. Anyone on this network can upload files and change "
        "settings while the app is open."
    ),
    "ui.settings.pin_on_info": (
        "The PIN changes every time you open the app and is shown on the "
        "console."
    ),
    "ui.settings.pin_off_help": (
        "Off: anyone on your Wi-Fi can use WebDrop while the app is open "
        "on the console."
    ),
    "ui.settings.pin_on_help": (
        "On: the console shows a 6-digit PIN each time you open the app."
    ),
    "ui.settings.pin_enable_warn": (
        "When enabled, the console will show a 6-digit PIN each time you "
        "open KNULLI WebDrop. Connected devices will need the new PIN next "
        "time."
    ),
    "ui.settings.pin_disable_warn": (
        "When disabled, anyone on your Wi-Fi can open WebDrop and upload "
        "files without a PIN while the app is open on the console."
    ),
    "ui.settings.pin_next_activation": (
        "The change applies the next time you open Tools → KNULLI WebDrop."
    ),
    "ui.settings.pin_enable_confirm": "Enable PIN",
    "ui.settings.pin_disable_confirm": "Disable PIN",
    "ui.settings.pin_enabled": "PIN enabled.",
    "ui.settings.pin_disabled": "PIN disabled.",
    "ui.settings.cancel": "Cancel",
    "ui.settings.confirm": "Confirm",
    "ui.settings.server": "Server",
    "ui.settings.server_status": "Status",
    "ui.settings.server_status_value": (
        "Active while KNULLI WebDrop is open on the console"
    ),
    "ui.settings.port": "Port",
    "ui.settings.port_note": (
        "The port is set in the console's configuration file. Restart the "
        "app to apply changes."
    ),
    "ui.settings.server_mode": "Mode",
    "ui.settings.mode_always_on": "Always on",
    "ui.settings.mode_on_demand": "On demand",
    "ui.settings.idle_timeout": "Stop after inactivity (minutes)",
    "ui.settings.server_status_label": "Server status",
    "ui.settings.running": "Running",
    "ui.settings.stopped": "Stopped",
    "ui.settings.stop_server": "Stop server",
    "ui.settings.restart_required": (
        "Some changes apply when the app restarts."
    ),
    "ui.settings.refresh": "Reload game list",
    "ui.settings.refreshing": "Reloading…",
    "ui.settings.refresh_done": "Game list updated.",
    "ui.settings.refresh_busy": (
        "Wait for uploads to finish before reloading."
    ),
    "ui.settings.session": "Session",
    "ui.settings.logout": "Sign out on this device",
    "ui.settings.logout_busy": (
        "Wait for uploads to finish before signing out."
    ),
    "ui.settings.logout_done": "Signed out.",
    "ui.settings.version": "Version {version}",
    "ui.settings.busy": "Wait for the upload or move to finish",

    # -- Web UI: offline ---------------------------------------------------
    "ui.offline.title": "Can't reach the console",
    "ui.offline.body": (
        "Check that the console is on and on the same Wi-Fi network. To "
        "start WebDrop, open Tools → KNULLI WebDrop on the console. The "
        "server stops when you close that screen."
    ),
    "ui.offline.wifi": "Your device isn't connected to Wi-Fi.",
    "ui.offline.retry": "Retry",
    "ui.offline.reconnect": "Reconnect",
    "ui.offline.retrying": "Checking connection…",
    "ui.offline.restored": "Connection restored.",
    "ui.offline.lost_title": "Lost connection to the console.",
    "ui.offline.lost_body": (
        "If the app is closed, open Tools → KNULLI WebDrop on the console "
        "again."
    ),
    "ui.offline.cannot_reach": "Could not connect to the console.",

    # -- Web UI: notices, errors and live announcements --------------------
    "ui.notice.list_updated": "List refreshed",
    "ui.notice.moved": "Moved to {system}.",
    "ui.notice.removed": "{file} removed from the list.",
    "ui.notice.cleared": "Tray cleared.",
    "ui.notice.moved_to": "{file} moved to {system}.",
    "ui.notice.system_selected": "{system} selected.",
    "ui.error.missing_result": "The server did not return a result.",
    "ui.error.unauthorized": "Not authorized.",
    "ui.error.http": "Error {status}.",
    "ui.error.network": "Could not connect to the console.",
    "ui.error.server_stopped": (
        "KNULLI WebDrop is not running. Open Tools → KNULLI WebDrop on the "
        "console to start it."
    ),
    "ui.error.es_down": (
        "EmulationStation did not respond: the game will appear after a "
        "rescan."
    ),
    "ui.error.offline": "Could not connect to the console.",
    "ui.es.unavailable": (
        "EmulationStation didn't respond; the game will appear after "
        "refreshing the list."
    ),
    "ui.live.lang_changed": "Language changed to English.",
    "ui.live.theme_changed": "Theme {name} applied.",
    "ui.live.batch_start": {
        "one": "Uploading {count} file.",
        "other": "Uploading {count} files.",
    },
    "ui.live.batch_done": (
        "Upload complete: {saved} saved, {failed} failed."
    ),
    "ui.live.cleared": "Tray cleared.",
    "ui.live.removed": "{file} removed from the list.",
    "ui.live.selected": "{system} selected.",
    "ui.live.moved": "{file} moved to {system}.",
    "ui.live.system_applied": {
        "one": "System applied to {file} and {count} linked file",
        "other": "System applied to {file} and {count} linked files",
    },
    "ui.live.upload_done": "{file} saved to {system}",
    "ui.live.conflict": "Conflict in {file}: already exists in {system}",
    "ui.live.upload_failed": "Couldn't upload {file}",
    "ui.live.move_failed": "Couldn't move {file} to {system}",
    "ui.live.session_started": "Signed in.",
    "ui.live.session_ended": "Signed out.",
}

CATALOGS = MappingProxyType(
    {
        "es": MappingProxyType(_ES),
        "en": MappingProxyType(_EN),
        "fr": MappingProxyType(_fr.CATALOG),
        "it": MappingProxyType(_it.CATALOG),
        "de": MappingProxyType(_de.CATALOG),
        "pt-BR": MappingProxyType(_pt_br.CATALOG),
    }
)


def normalize_locale(tag: object) -> str | None:
    """Return a supported locale code for a tag or prefix, else ``None``."""
    if not isinstance(tag, str):
        return None
    value = tag.strip().lower().replace("_", "-")
    if not value:
        return None
    if value == "pt" or value.startswith("pt-"):
        return "pt-BR"
    for locale in SUPPORTED:
        lowered = locale.lower()
        if value == lowered or value.startswith(lowered + "-"):
            return locale
    return None


def _parse_accept_language_entries(header: object) -> list[tuple[str, float]]:
    """Parse an Accept-Language header, keeping q=0 entries for exclusion logic."""
    if not isinstance(header, str) or not header:
        return []
    entries: list[tuple[str, float]] = []
    for raw_part in header.split(","):
        part = raw_part.strip()
        if not part:
            continue
        pieces = part.split(";")
        tag = pieces[0].strip().lower()
        if not tag or not _LANGUAGE_TAG.fullmatch(tag):
            continue
        quality = 1.0
        valid = True
        for parameter in pieces[1:]:
            parameter = parameter.strip()
            if not parameter:
                continue
            name, separator, value = parameter.partition("=")
            if name.strip().lower() != "q":
                continue
            if not separator:
                valid = False
                break
            try:
                quality = float(value.strip())
            except ValueError:
                valid = False
                break
            if not math.isfinite(quality) or not 0.0 <= quality <= 1.0:
                valid = False
                break
        if not valid:
            continue
        entries.append((tag, quality))
    return entries


def parse_accept_language(header: str | None) -> list[tuple[str, float]]:
    """Return positive-q Accept-Language ranges sorted by q descending.

    Ties keep their header order, tags are lowercased, ``q=0`` and malformed
    entries are excluded.
    """
    positive = [
        (tag, quality)
        for tag, quality in _parse_accept_language_entries(header)
        if quality > 0.0
    ]
    return sorted(positive, key=lambda item: -item[1])


def _resolve_accept_language(header: str | None, config_locale: object) -> str | None:
    entries = _parse_accept_language_entries(header)
    if not entries:
        return None
    excluded = {
        locale
        for tag, quality in entries
        if quality <= 0.0
        for locale in [normalize_locale(tag)]
        if locale is not None
    }
    positive = sorted(
        [(tag, quality) for tag, quality in entries if quality > 0.0],
        key=lambda item: -item[1],
    )
    for tag, _quality in positive:
        if tag == "*":
            configured = normalize_locale(config_locale)
            if configured is not None and configured not in excluded:
                return configured
            if DEFAULT_LOCALE not in excluded:
                return DEFAULT_LOCALE
            for candidate in SUPPORTED:
                if candidate not in excluded:
                    return candidate
            return DEFAULT_LOCALE
        locale = normalize_locale(tag)
        if locale is not None and locale not in excluded:
            return locale
    return None


def resolve_locale(
    query: object = None,
    cookie: object = None,
    accept_language: object = None,
    config_locale: object = None,
) -> str:
    """Resolve the web locale: query > cookie > Accept-Language > config > es."""
    locale = normalize_locale(query)
    if locale is not None:
        return locale
    locale = normalize_locale(cookie)
    if locale is not None:
        return locale
    if isinstance(accept_language, str):
        locale = _resolve_accept_language(accept_language, config_locale)
        if locale is not None:
            return locale
    locale = normalize_locale(config_locale)
    return locale if locale is not None else DEFAULT_LOCALE


def resolve_request_locale(headers, query, config_locale=None) -> str:
    """Resolve a locale from HTTP headers (Accept-Language, Cookie) and query."""
    def header(name: str) -> str | None:
        if headers is None:
            return None
        getter = getattr(headers, "get", None)
        if getter is not None:
            value = getter(name)
            if value is not None:
                return value
        items = getattr(headers, "items", None)
        if items is not None:
            wanted = name.lower()
            for key, value in items():
                if str(key).lower() == wanted:
                    return value
        return None

    def first(value):
        if isinstance(value, (list, tuple)):
            return value[0] if value else None
        return value

    lang = None
    if query is not None:
        if isinstance(query, Mapping):
            lang = first(query.get("lang"))
        else:
            lang = first(query)
    cookie_value = None
    cookie_header = header("Cookie")
    if isinstance(cookie_header, str):
        for part in cookie_header.split(";"):
            name, separator, value = part.strip().partition("=")
            if separator and name == "kw_lang":
                cookie_value = value.strip()
                break
    return resolve_locale(
        query=lang,
        cookie=cookie_value,
        accept_language=header("Accept-Language"),
        config_locale=config_locale,
    )


def plural_category(locale: object, count: object) -> str:
    """Return the ``one``/``other`` plural category for the supported locales."""
    normalize_locale(locale)  # unsupported locales follow the default rules
    return "one" if count == 1 else "other"


def format_list(locale: object, items) -> str:
    """Format a conjunction list: ``a, b y c`` / ``a, b, and c``."""
    resolved = normalize_locale(locale)
    values = [str(item) for item in items]
    if not values:
        return ""
    if len(values) == 1:
        return values[0]
    if resolved == "en":
        if len(values) == 2:
            return f"{values[0]} and {values[1]}"
        return f"{', '.join(values[:-1])}, and {values[-1]}"
    if len(values) == 2:
        return f"{values[0]} y {values[1]}"
    return f"{', '.join(values[:-1])} y {values[-1]}"


def _format_value(template: str, locale: str, params: dict) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in params:
            return match.group(0)
        value = params[name]
        if isinstance(value, (list, tuple)):
            return format_list(locale, value)
        if value is None:
            return ""
        return str(value)

    return _PLACEHOLDER.sub(replace, template)


def _has_key(locale: str, key: str) -> bool:
    return key in CATALOGS[locale] or key in CATALOGS[DEFAULT_LOCALE]


def translate(locale: object, key: str, **params) -> str:
    """Translate ``key`` in ``locale`` (falling back to Spanish), interpolating params."""
    resolved = normalize_locale(locale) or DEFAULT_LOCALE
    value = CATALOGS[resolved].get(key)
    if value is None:
        value = CATALOGS[DEFAULT_LOCALE].get(key)
    if value is None:
        return key
    if isinstance(value, Mapping):
        category = plural_category(resolved, params.get("count", 0))
        template = value.get(category, value["other"])
    else:
        template = value
    return _format_value(template, resolved, params)


def render_template(template: str, locale: object, *, theme: str | None = None) -> str:
    """Replace ``{{locale}}``, ``{{theme}}`` and ``{{catalog.key}}`` placeholders."""
    resolved = normalize_locale(locale) or DEFAULT_LOCALE

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name == "locale":
            return resolved
        if name == "theme":
            return theme if theme is not None else match.group(0)
        if _has_key(resolved, name):
            return translate(resolved, name)
        return match.group(0)

    return _TEMPLATE.sub(replace, template)


def render_index(locale: object, theme: str | None = "cyberpunk") -> bytes:
    """Render ``web/index.html`` for the locale and theme, returned as UTF-8 bytes."""
    path = Path(__file__).resolve().parent / "web" / "index.html"
    template = path.read_text(encoding="utf-8")
    return render_template(template, locale, theme=theme).encode("utf-8")


def catalog_for_js() -> bytes:
    """Return ``window.KW_I18N = {...};`` with both catalogs as UTF-8 bytes."""
    payload = {locale: dict(catalog) for locale, catalog in CATALOGS.items()}
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    text = text.replace("</", "<\\/")
    return f"window.KW_I18N = {text};\n".encode("utf-8")
