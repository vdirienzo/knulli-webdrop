"""Tests for the ES/EN/FR/IT/DE/PT-BR catalogs and locale negotiation."""

import json
import re
import unittest
from collections.abc import Mapping

from knulli_webdrop import i18n


PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")

REQUIRED_QR_KEYS = {
    "qr.footer.scan",
    "qr.footer.scan_or_pin",
    "qr.footer.back",
    "qr.pin.label",
    "qr.fallback.open",
    "qr.error.qr_failed",
    "qr.error.port_invalid",
    "qr.error.png_write_failed",
    "qr.error.missing_pin",
    "qr.state.no_network",
    "qr.state.no_network_body",
    "qr.state.port_busy",
    "qr.state.port_busy_body",
    "qr.state.bind_error",
    "qr.state.bind_error_body",
    "qr.state.config_error",
    "qr.state.config_error_body",
    "qr.state.table_error",
    "qr.state.table_error_body",
    "qr.state.server_error",
    "qr.state.server_error_body",
    "qr.state.screen_error_body",
    "qr.state.already_open",
    "qr.state.already_open_body",
    "qr.state.press_back",
}

REQUIRED_CLASSIFY_KEYS = {
    "classify.no_extension": set(),
    "classify.unknown_extension": {"ext"},
    "classify.single_owner": {"system", "ext"},
    "classify.md_not_rom": set(),
    "classify.default_shared": {"ext", "system"},
    "classify.ambiguous_shared": {"ext", "count"},
    "classify.signature_header": {"system"},
    "classify.no_inner_roms": set(),
    "classify.inner_mismatch": {"joined"},
    "classify.inner_single": {"joined", "system"},
    "classify.inner_header": {"ext", "system"},
    "classify.inner_default": {"ext", "system"},
    "classify.inner_ambiguous": {"joined", "count"},
    "classify.manual_system": {"system"},
    "classify.warning.container_extract": {"system", "ext"},
    "classify.warning.container_maybe": {"system", "ext"},
}

REQUIRED_ARCHIVE_KEYS = {
    "archive.zip.corrupt",
    "archive.zip.encrypted",
    "archive.zip.empty",
    "archive.zip.too_many",
    "archive.zip.too_large",
    "archive.7z.corrupt_or_encrypted",
    "archive.7z.encrypted",
    "archive.7z.empty",
    "archive.7z.too_many",
    "archive.7z.too_large",
    "archive.7z.unavailable",
    "archive.not_archive",
}

REQUIRED_STORAGE_KEYS = {
    "storage.empty_name",
    "storage.invalid_utf8",
    "storage.name_too_long",
    "storage.invalid_chars",
    "storage.dir_unreadable",
    "storage.exists_file",
    "storage.exists_dir",
    "storage.cross_device",
    "storage.save_failed",
    "storage.not_in_source",
    "storage.exists_dest",
    "storage.move_failed",
}

REQUIRED_SERVER_KEYS = {
    "server.too_many_connections",
    "server.internal_error",
    "server.not_found",
    "server.invalid_request",
    "server.unauthorized",
    "server.invalid_pin",
    "server.auth_disabled",
    "server.rate_limited",
    "server.pin_locked",
    "server.session_expired",
    "server.cross_origin",
    "server.unsupported_media_type",
    "server.invalid_config",
    "server.port_read_only",
    "server.config_write_failed",
    "server.unknown_system",
    "server.invalid_overwrite",
    "server.transfer_encoding",
    "server.missing_length",
    "server.invalid_length",
    "server.too_large",
    "server.no_space",
    "server.upload_interrupted",
    "server.upload_closing",
    "server.file_already_there",
    "server.es_unreachable",
    "server.overloaded",
    "server.already_open",
}

REQUIRED_UI_KEYS = {
    "ui.brand",
    "ui.header.settings",
    "ui.header.refresh",
    "ui.header.logout",
    "ui.free_space",
    "ui.drop.aria",
    "ui.drop.title",
    "ui.drop.subtitle",
    "ui.bay.title.desktop",
    "ui.bay.title.touch",
    "ui.bay.hint",
    "ui.bay.choose",
    "ui.bay.dragging",
    "ui.tray.title",
    "ui.tray.clear",
    "ui.tray.clear_busy",
    "ui.tray.empty.title",
    "ui.tray.empty.hint",
    "ui.tray.count",
    "ui.actions.upload",
    "ui.actions.clear",
    "ui.actions.replace",
    "ui.actions.skip",
    "ui.actions.retry",
    "ui.actions.retry_move",
    "ui.actions.remove_file",
    "ui.actions.remove_saved",
    "ui.row.auto.preview_reason",
    "ui.row.auto.deferred_reason",
    "ui.row.auto.sevenzip_reason",
    "ui.row.missing_system",
    "ui.row.missing_system.upload422",
    "ui.row.candidates",
    "ui.row.saved",
    "ui.row.review",
    "ui.row.conflict",
    "ui.row.conflict_hint",
    "ui.row.failed_check",
    "ui.row.failed_upload",
    "ui.row.moving_to",
    "ui.row.move_failed",
    "ui.row.linked",
    "ui.row.companion_away",
    "ui.row.session_expired",
    "ui.row.upload_interrupted",
    "ui.row.preview_confirm",
    "ui.row.preview_pending_header",
    "ui.row.preview_fallback",
    "ui.row.preview_changed",
    "ui.row.move_conflict",
    "ui.row.no_space",
    "ui.row.too_large",
    "ui.row.archive_error",
    "ui.row.archive_error_hint",
    "ui.note.remembered",
    "ui.note.companion",
    "ui.picker.title",
    "ui.picker.context",
    "ui.picker.search",
    "ui.picker.search_aria",
    "ui.picker.automatic",
    "ui.picker.suggested",
    "ui.picker.recent",
    "ui.picker.all",
    "ui.picker.empty",
    "ui.picker.current",
    "ui.picker.linked_note",
    "ui.picker.count",
    "ui.picker.candidates_more",
    "ui.picker.selected",
    "ui.picker.close",
    "ui.login.heading",
    "ui.login.title",
    "ui.login.label",
    "ui.login.hint",
    "ui.login.submit",
    "ui.login.checking",
    "ui.login.format_error",
    "ui.login.invalid",
    "ui.login.rate_limited",
    "ui.login.locked",
    "ui.login.rate_wait",
    "ui.login.session_expired",
    "ui.login.network",
    "ui.login.server_stopped",
    "ui.login.instructions",
    "ui.login.logout",
    "ui.settings.heading",
    "ui.settings.close",
    "ui.settings.save",
    "ui.settings.saved",
    "ui.settings.save_error",
    "ui.settings.language_browser",
    "ui.settings.language_console",
    "ui.settings.theme",
    "ui.settings.theme_name.cyberpunk",
    "ui.settings.theme_name.matrix",
    "ui.settings.theme_name.amber_crt",
    "ui.settings.theme_name.synthwave",
    "ui.settings.theme_name.game_boy",
    "ui.settings.theme_name.knulli",
    "ui.settings.pin_section",
    "ui.settings.pin_toggle",
    "ui.settings.pin_off_warning",
    "ui.settings.pin_next_activation",
    "ui.settings.pin_on_info",
    "ui.settings.pin_enable_confirm",
    "ui.settings.pin_disable_confirm",
    "ui.settings.cancel",
    "ui.settings.server",
    "ui.settings.port",
    "ui.settings.port_note",
    "ui.settings.refresh",
    "ui.settings.refreshing",
    "ui.settings.session",
    "ui.settings.logout",
    "ui.offline.title",
    "ui.offline.body",
    "ui.offline.retry",
    "ui.offline.retrying",
    "ui.offline.lost_title",
    "ui.offline.lost_body",
    "ui.offline.wifi",
    "ui.language.label",
    "ui.language.es",
    "ui.language.en",
    "ui.language.fr",
    "ui.language.it",
    "ui.language.de",
    "ui.language.pt-BR",
    "ui.dock.upload_many",
    "ui.dock.progress",
    "ui.dock.disabled.needs_system",
    "ui.dock.disabled.conflict",
    "ui.dock.disabled.errors",
    "ui.dock.disabled.none_ready",
    "ui.dock.progress.aria",
    "ui.dock.conflicts",
    "ui.dock.errors",
    "ui.dock.review",
    "ui.progress.aria",
    "state.clasificando",
    "state.listo",
    "state.elige-sistema",
    "state.subiendo",
    "state.guardado",
    "state.revisar",
    "state.conflicto",
    "state.error",
    "state.omitido",
    "state.moviendo",
    "state.error-mover",
}


def placeholders(value):
    """The placeholder names in a catalog value (union of plural forms)."""
    if isinstance(value, Mapping):
        found = set()
        for form in value.values():
            found |= set(PLACEHOLDER.findall(form))
        return found
    return set(PLACEHOLDER.findall(value))


class CatalogParityTests(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(i18n.SUPPORTED, ("es", "en", "fr", "it", "de", "pt-BR"))
        self.assertEqual(i18n.DEFAULT_LOCALE, "es")
        self.assertEqual(
            i18n.NATIVE_NAMES,
            {
                "es": "Español",
                "en": "English",
                "fr": "Français",
                "it": "Italiano",
                "de": "Deutsch",
                "pt-BR": "Português (Brasil)",
            },
        )

    def test_catalogs_are_immutable_and_have_same_keys(self):
        self.assertEqual(set(i18n.CATALOGS), set(i18n.SUPPORTED))
        es = i18n.CATALOGS["es"]
        self.assertGreater(len(es), 200)
        for locale, catalog in i18n.CATALOGS.items():
            with self.subTest(locale=locale):
                self.assertEqual(set(catalog), set(es))
        with self.assertRaises(TypeError):
            es["ui.brand"] = "changed"
        with self.assertRaises(TypeError):
            i18n.CATALOGS["fr"] = {}

    def test_values_are_non_empty_strings_or_two_form_plurals(self):
        for locale, catalog in i18n.CATALOGS.items():
            for key, value in catalog.items():
                with self.subTest(locale=locale, key=key):
                    if isinstance(value, Mapping):
                        self.assertEqual(set(value), {"one", "other"})
                        for form, text in value.items():
                            self.assertIsInstance(text, str)
                            self.assertTrue(text.strip(), f"empty {form} form")
                    else:
                        self.assertIsInstance(value, str)
                        self.assertTrue(value.strip(), "empty value")

    def test_placeholders_match_between_locales_and_plural_forms(self):
        es = i18n.CATALOGS["es"]
        for locale in i18n.SUPPORTED:
            other = i18n.CATALOGS[locale]
            for key in es:
                with self.subTest(locale=locale, key=key):
                    es_value = es[key]
                    other_value = other[key]
                    self.assertEqual(
                        isinstance(es_value, Mapping),
                        isinstance(other_value, Mapping),
                        "plural shape differs",
                    )
                    self.assertEqual(placeholders(es_value), placeholders(other_value))
                    if isinstance(es_value, Mapping):
                        self.assertEqual(
                            placeholders(es_value["one"]),
                            placeholders(es_value["other"]),
                            "one/other placeholder mismatch",
                        )
                        self.assertEqual(
                            placeholders(other_value["one"]),
                            placeholders(other_value["other"]),
                            "one/other placeholder mismatch",
                        )
                        self.assertIn("count", placeholders(es_value))

    def test_no_voseo_or_movil_in_spanish_catalog(self):
        banned = re.compile(
            r"\b(arrastrá|tocá|elegí|subí|volvé|probá|tenés|podés|"
            r"cerrá|abrí|reintentá|esperá|escribí|pulsá|movil|móvil)\b",
            re.IGNORECASE,
        )
        for key, value in i18n.CATALOGS["es"].items():
            values = value.values() if isinstance(value, Mapping) else [value]
            for text in values:
                with self.subTest(key=key):
                    self.assertIsNone(banned.search(text), f"non-neutral Spanish: {text!r}")

    def test_required_code_keys_present_with_expected_placeholders(self):
        code_specs = {
            **{key: placeholders(i18n.CATALOGS["es"][key])
               for key in REQUIRED_QR_KEYS if key in i18n.CATALOGS["es"]},
            **REQUIRED_CLASSIFY_KEYS,
            **{key: set() for key in REQUIRED_ARCHIVE_KEYS},
            **{key: set() for key in REQUIRED_STORAGE_KEYS},
            **{key: ({"count"} if key == "server.rate_limited" else set())
               for key in REQUIRED_SERVER_KEYS},
        }
        for locale in i18n.SUPPORTED:
            catalog = i18n.CATALOGS[locale]
            for key in REQUIRED_QR_KEYS | REQUIRED_ARCHIVE_KEYS | REQUIRED_STORAGE_KEYS | REQUIRED_SERVER_KEYS:
                with self.subTest(locale=locale, key=key):
                    self.assertIn(key, catalog)
            for key, expected in code_specs.items():
                with self.subTest(locale=locale, key=key):
                    self.assertIn(key, catalog)
                    self.assertEqual(placeholders(catalog[key]), expected)

    def test_specific_code_placeholders(self):
        expected = {
            "qr.pin.label": {"pin"},
            "qr.error.png_write_failed": {"error"},
            "server.rate_limited": {"count"},
            **REQUIRED_CLASSIFY_KEYS,
        }
        for locale in i18n.SUPPORTED:
            for key, names in expected.items():
                with self.subTest(locale=locale, key=key):
                    self.assertEqual(placeholders(i18n.CATALOGS[locale][key]), names)

    def test_required_plural_code_keys_are_plural(self):
        for key in (
            "classify.ambiguous_shared",
            "classify.inner_ambiguous",
            "server.rate_limited",
        ):
            for locale in i18n.SUPPORTED:
                with self.subTest(locale=locale, key=key):
                    self.assertIsInstance(i18n.CATALOGS[locale][key], Mapping)

    def test_required_ui_keys_present_in_both_locales(self):
        for locale in i18n.SUPPORTED:
            catalog = i18n.CATALOGS[locale]
            for key in REQUIRED_UI_KEYS:
                with self.subTest(locale=locale, key=key):
                    self.assertIn(key, catalog)

    def test_language_names_and_theme_labels_are_native_and_identical(self):
        names = {
            "es": "Español",
            "en": "English",
            "fr": "Français",
            "it": "Italiano",
            "de": "Deutsch",
            "pt-BR": "Português (Brasil)",
        }
        for locale, catalog in i18n.CATALOGS.items():
            for language, native in names.items():
                with self.subTest(locale=locale, language=language):
                    self.assertEqual(catalog[f"ui.language.{language}"], native)
        themes = {
            "cyberpunk": "Cyberpunk",
            "matrix": "Matrix",
            "amber_crt": "Amber CRT",
            "synthwave": "Synthwave",
            "game_boy": "Game Boy",
            "knulli": "Knulli",
        }
        for locale, catalog in i18n.CATALOGS.items():
            for theme_id, label in themes.items():
                key = f"ui.settings.theme_name.{theme_id}"
                with self.subTest(locale=locale, theme=theme_id):
                    self.assertEqual(catalog[key], label)


class TranslationTests(unittest.TestCase):
    def test_spanish_and_english_samples(self):
        self.assertEqual(
            i18n.translate("es", "classify.single_owner", system="NES", ext="nes"),
            "Solo NES acepta .nes.",
        )
        self.assertEqual(
            i18n.translate("en", "classify.single_owner", system="NES", ext="nes"),
            "Only NES accepts .nes.",
        )
        self.assertEqual(
            i18n.translate("en", "storage.cross_device"),
            "Could not save the file: the temporary folder is on another disk.",
        )
        self.assertEqual(
            i18n.translate("es", "archive.zip.corrupt"), "El .zip está corrupto."
        )
        self.assertEqual(
            i18n.translate("en", "archive.zip.corrupt"), "The .zip is corrupt."
        )
        self.assertEqual(
            i18n.translate("es", "server.unknown_system"), "Sistema desconocido."
        )
        self.assertEqual(
            i18n.translate("en", "server.unknown_system"), "Unknown system."
        )
        self.assertEqual(
            i18n.translate("es", "qr.footer.scan"),
            "Escanea el código con tu teléfono",
        )
        self.assertEqual(
            i18n.translate("en", "qr.footer.scan"),
            "Scan the code with your phone",
        )
        self.assertEqual(
            i18n.translate("es", "server.overloaded"),
            i18n.translate("es", "server.too_many_connections"),
        )
        self.assertEqual(
            i18n.translate("en", "server.overloaded"),
            i18n.translate("en", "server.too_many_connections"),
        )

    def test_missing_key_returns_key_and_unknown_locale_falls_back(self):
        self.assertEqual(i18n.translate("es", "missing.key"), "missing.key")
        self.assertEqual(i18n.translate("en", "missing.key"), "missing.key")
        self.assertEqual(i18n.translate("xx", "classify.no_extension"), "El archivo no tiene extensión.")
        self.assertEqual(
            i18n.translate(None, "classify.no_extension"), "El archivo no tiene extensión."
        )

    def test_missing_placeholder_stays_visible_and_extra_params_are_ignored(self):
        self.assertEqual(
            i18n.translate("es", "classify.unknown_extension"),
            "La extensión .{ext} no figura en es_systems.cfg.",
        )
        self.assertEqual(
            i18n.translate("en", "classify.no_extension", extra="ignored"),
            "The file has no extension.",
        )

    def test_user_data_with_braces_is_not_reparsed(self):
        result = i18n.translate(
            "es", "classify.single_owner", system="{ext}", ext="zip"
        )
        self.assertEqual(result, "Solo {ext} acepta .zip.")

    def test_list_params_are_formatted_per_locale(self):
        self.assertEqual(
            i18n.translate("es", "classify.inner_mismatch", joined=[".nes", ".sms"]),
            "El contenido (.nes y .sms) no corresponde a ningún sistema.",
        )
        self.assertEqual(
            i18n.translate(
                "en", "classify.inner_mismatch", joined=[".nes", ".sms", ".sfc"]
            ),
            "The contents (.nes, .sms, and .sfc) do not match any system.",
        )

    def test_plural_translation(self):
        self.assertEqual(
            i18n.translate("es", "server.rate_limited", count=1),
            "Demasiados intentos. Espera 1 segundo.",
        )
        self.assertEqual(
            i18n.translate("es", "server.rate_limited", count=2),
            "Demasiados intentos. Espera 2 segundos.",
        )
        self.assertEqual(
            i18n.translate("en", "server.rate_limited", count=1),
            "Too many attempts. Wait 1 second.",
        )
        self.assertEqual(
            i18n.translate("en", "server.rate_limited", count=0),
            "Too many attempts. Wait 0 seconds.",
        )
        self.assertEqual(
            i18n.translate("es", "classify.ambiguous_shared", ext="bin", count=1),
            ".bin lo acepta 1 sistema.",
        )
        self.assertEqual(
            i18n.translate("es", "classify.ambiguous_shared", ext="bin", count=6),
            ".bin lo aceptan 6 sistemas.",
        )
        self.assertEqual(
            i18n.translate("en", "classify.inner_ambiguous", joined=".nes", count=1),
            "It contains .nes and 1 system accepts it.",
        )

    def test_plural_category(self):
        self.assertEqual(i18n.plural_category("es", 1), "one")
        self.assertEqual(i18n.plural_category("es", 0), "other")
        self.assertEqual(i18n.plural_category("es", 2), "other")
        self.assertEqual(i18n.plural_category("en", 1), "one")
        self.assertEqual(i18n.plural_category("en", 5), "other")
        self.assertEqual(i18n.plural_category("fr", 1), "one")

    def test_format_list(self):
        self.assertEqual(i18n.format_list("es", []), "")
        self.assertEqual(i18n.format_list("es", ["a"]), "a")
        self.assertEqual(i18n.format_list("es", ["a", "b"]), "a y b")
        self.assertEqual(i18n.format_list("es", ["a", "b", "c"]), "a, b y c")
        self.assertEqual(i18n.format_list("es", ["a", "b", "c", "d"]), "a, b, c y d")
        self.assertEqual(i18n.format_list("en", []), "")
        self.assertEqual(i18n.format_list("en", ["a"]), "a")
        self.assertEqual(i18n.format_list("en", ["a", "b"]), "a and b")
        self.assertEqual(i18n.format_list("en", ["a", "b", "c"]), "a, b, and c")
        self.assertEqual(i18n.format_list("en", (".nes", ".sfc")), ".nes and .sfc")
        self.assertEqual(i18n.format_list("xx", ["a", "b"]), "a y b")


class NegotiationTests(unittest.TestCase):
    def test_normalize_locale(self):
        self.assertEqual(i18n.normalize_locale("es"), "es")
        self.assertEqual(i18n.normalize_locale("EN"), "en")
        self.assertEqual(i18n.normalize_locale(" es-AR "), "es")
        self.assertEqual(i18n.normalize_locale("es_419"), "es")
        self.assertEqual(i18n.normalize_locale("en-GB"), "en")
        self.assertEqual(i18n.normalize_locale("en_US"), "en")
        self.assertEqual(i18n.normalize_locale("fr"), "fr")
        self.assertEqual(i18n.normalize_locale("fr-CA"), "fr")
        self.assertEqual(i18n.normalize_locale("it-IT"), "it")
        self.assertEqual(i18n.normalize_locale("de-AT"), "de")
        self.assertEqual(i18n.normalize_locale("pt"), "pt-BR")
        self.assertEqual(i18n.normalize_locale("pt-BR"), "pt-BR")
        self.assertEqual(i18n.normalize_locale("pt_PT"), "pt-BR")
        self.assertIsNone(i18n.normalize_locale("ja"))
        self.assertIsNone(i18n.normalize_locale("espanol"))
        self.assertIsNone(i18n.normalize_locale(""))
        self.assertIsNone(i18n.normalize_locale(None))

    def test_parse_accept_language_order_and_q_values(self):
        self.assertEqual(
            i18n.parse_accept_language("fr;q=0.5, en;q=0.9, es;q=0.8"),
            [("en", 0.9), ("es", 0.8), ("fr", 0.5)],
        )
        self.assertEqual(i18n.parse_accept_language(""), [])
        self.assertEqual(i18n.parse_accept_language(None), [])
        self.assertEqual(
            i18n.parse_accept_language("en-GB, es;q=0.5"),
            [("en-gb", 1.0), ("es", 0.5)],
        )
        self.assertEqual(
            i18n.parse_accept_language(" ES ; q=0.8 , EN ; q=1 "),
            [("en", 1.0), ("es", 0.8)],
        )
        self.assertEqual(
            i18n.parse_accept_language("es;q=0.5, en;q=0.5"),
            [("es", 0.5), ("en", 0.5)],
        )

    def test_parse_accept_language_q_zero_and_invalid_q(self):
        self.assertEqual(i18n.parse_accept_language("en;q=0, es;q=0.5"), [("es", 0.5)])
        self.assertEqual(
            i18n.parse_accept_language("en;q=abc, es;q=0.5"), [("es", 0.5)]
        )
        self.assertEqual(
            i18n.parse_accept_language("en;q=1.5, es;q=0.2"), [("es", 0.2)]
        )
        self.assertEqual(
            i18n.parse_accept_language("en;q=-1, es;q=0.4"), [("es", 0.4)]
        )
        self.assertEqual(i18n.parse_accept_language("en;q=0"), [])
        self.assertEqual(
            i18n.parse_accept_language("fr;q=1, *;q=0.5"),
            [("fr", 1.0), ("*", 0.5)],
        )
        self.assertEqual(i18n.parse_accept_language("*;q=0"), [])

    def test_resolve_locale_precedence(self):
        self.assertEqual(i18n.resolve_locale(), "es")
        self.assertEqual(i18n.resolve_locale(config_locale="en"), "en")
        self.assertEqual(
            i18n.resolve_locale(
                query="es",
                cookie="en",
                accept_language="en",
                config_locale="en",
            ),
            "es",
        )
        self.assertEqual(
            i18n.resolve_locale(
                query="ja",
                cookie="en",
                accept_language="es",
                config_locale="es",
            ),
            "en",
        )
        self.assertEqual(
            i18n.resolve_locale(
                query="fr",
                cookie="en",
                accept_language="es",
                config_locale="es",
            ),
            "fr",
        )
        self.assertEqual(
            i18n.resolve_locale(
                query="bad",
                cookie="bad",
                accept_language="en-US",
                config_locale="es",
            ),
            "en",
        )
        self.assertEqual(
            i18n.resolve_locale(query="en-GB", config_locale="es"), "en"
        )
        self.assertEqual(i18n.resolve_locale(cookie="EN", config_locale="es"), "en")

    def test_resolve_locale_accept_language_cases(self):
        self.assertEqual(
            i18n.resolve_locale(accept_language="es-AR", config_locale="en"), "es"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="es-419", config_locale="en"), "es"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="en-GB", config_locale="es"), "en"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="fr, en;q=0.5", config_locale="es"),
            "fr",
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="fr-CA", config_locale="en"), "fr"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="de-AT", config_locale="es"), "de"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="it-CH", config_locale="es"), "it"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="pt-PT", config_locale="en"), "pt-BR"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="pt", config_locale="en"), "pt-BR"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="ja, en;q=0.5", config_locale="es"),
            "en",
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="ja", config_locale="en"), "en"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="ja", config_locale="ja"), "es"
        )
        self.assertEqual(
            i18n.resolve_locale(
                accept_language="en;q=0, es;q=0.5", config_locale="en"
            ),
            "es",
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="es;q=0, en;q=0.1", config_locale="es"),
            "en",
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="en;q=oops, es;q=0.5"), "es"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="en;q=0.5, es;q=0.5"), "en"
        )
        self.assertEqual(
            i18n.resolve_locale(accept_language="es;q=0.5, en;q=0.5"), "es"
        )

    def test_resolve_locale_wildcard_falls_back_to_config_then_default(self):
        self.assertEqual(i18n.resolve_locale(accept_language="*"), "es")
        self.assertEqual(
            i18n.resolve_locale(accept_language="*", config_locale="en"), "en"
        )
        self.assertEqual(
            i18n.resolve_locale(
                accept_language="ja;q=1, *;q=0.5", config_locale="en"
            ),
            "en",
        )
        self.assertEqual(
            i18n.resolve_locale(
                accept_language="*;q=1, en;q=0.5", config_locale="es"
            ),
            "es",
        )
        self.assertEqual(
            i18n.resolve_locale(
                accept_language="en;q=0, *;q=0.5", config_locale="en"
            ),
            "es",
        )

    def test_resolve_request_locale_helper(self):
        headers = {
            "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
            "Cookie": "theme=matrix; kw_lang=en; other=1",
        }
        self.assertEqual(
            i18n.resolve_request_locale(headers, {"lang": ["es"]}, "es"), "es"
        )
        self.assertEqual(
            i18n.resolve_request_locale(headers, {}, "es"), "en"
        )
        self.assertEqual(
            i18n.resolve_request_locale(
                {"Accept-Language": "fr;q=1, en;q=0.5"}, {}, "es"
            ),
            "fr",
        )
        self.assertEqual(
            i18n.resolve_request_locale(
                {"Accept-Language": "ja;q=1, en;q=0.5"}, {}, "es"
            ),
            "en",
        )
        self.assertEqual(
            i18n.resolve_request_locale(
                {"Accept-Language": "en-US"}, {"lang": "fr"}, "es"
            ),
            "fr",
        )
        self.assertEqual(
            i18n.resolve_request_locale(
                {"Accept-Language": "en-US"}, {"lang": "ja"}, "es"
            ),
            "en",
        )
        # Header lookup is case-insensitive.
        self.assertEqual(
            i18n.resolve_request_locale({"accept-language": "en-GB"}, {}, "es"),
            "en",
        )


class TemplateAndJsTests(unittest.TestCase):
    def test_render_template_replaces_locale_theme_and_keys(self):
        template = (
            '<html lang="{{locale}}" data-theme="{{theme}}">'
            "<h1>{{ui.brand}}</h1>"
            "<p>{{ui.settings.heading}}</p>"
            "<p>{{missing.key}}</p>"
            "</html>"
        )
        rendered = i18n.render_template(template, "en", theme="matrix")
        self.assertEqual(
            rendered,
            '<html lang="en" data-theme="matrix">'
            "<h1>KNULLI WebDrop</h1>"
            "<p>Settings</p>"
            "<p>{{missing.key}}</p>"
            "</html>",
        )

    def test_render_template_locale_normalized_and_theme_optional(self):
        self.assertEqual(
            i18n.render_template('<html lang="{{locale}}">', "es-AR"),
            '<html lang="es">',
        )
        self.assertEqual(
            i18n.render_template('<html data-theme="{{theme}}">', "es"),
            '<html data-theme="{{theme}}">',
        )
        self.assertEqual(
            i18n.render_template(
                '<p>{{classify.unknown_extension}}</p>', "en"
            ),
            "<p>The .{ext} extension is not listed in es_systems.cfg.</p>",
        )

    def test_catalog_for_js_is_valid_javascript_json(self):
        data = i18n.catalog_for_js()
        self.assertIsInstance(data, bytes)
        text = data.decode("utf-8")
        self.assertTrue(text.startswith("window.KW_I18N = "))
        self.assertTrue(text.rstrip().endswith(";"))
        self.assertIn("Español", text)
        self.assertNotIn("\\u00f1", text)
        body = text[len("window.KW_I18N = "):].rstrip()
        self.assertTrue(body.endswith(";"))
        payload = json.loads(body[:-1])
        self.assertEqual(set(payload), set(i18n.SUPPORTED))
        for locale in i18n.SUPPORTED:
            self.assertEqual(set(payload[locale]), set(i18n.CATALOGS[locale]))
            self.assertEqual(
                payload[locale]["classify.single_owner"],
                i18n.CATALOGS[locale]["classify.single_owner"],
            )
            self.assertEqual(
                payload[locale]["server.rate_limited"],
                i18n.CATALOGS[locale]["server.rate_limited"],
            )


if __name__ == "__main__":
    unittest.main()
