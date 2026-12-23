/* KNULLI WebDrop front end: vanilla IIFE, no inline code, textContent only. */
(() => {
  'use strict';

  const LINKED_EXTENSIONS = new Set(['cue', 'bin', 'img', 'ccd', 'sub', 'gdi', 'raw', 'm3u', 'iso']);
  const ARCHIVE_EXTENSIONS = new Set(['zip', '7z']);
  const THEME_IDS = ['cyberpunk', 'matrix', 'amber_crt', 'synthwave', 'game_boy', 'knulli'];
  const RECENT_KEY = 'kw_recent_systems';
  const RECENT_MAX = 5;
  const PREVIEW_CONCURRENCY = 2;

  const CLASSIFY_MAX_ITEMS = 100;
  const CLASSIFY_MAX_BYTES = 256 * 1024;
  const CLASSIFY_MAX_TOTAL_ENTRIES = 10000;
  const PREVIEW_ERROR_CODES = new Set(['corrupt', 'encrypted', 'empty', 'too_many', 'too_large']);
  const PIN_AUTO_DELAY = 120;

  const ALIASES = {
    snes: ['snes', 'super nintendo', 'super nes', 'sfc'],
    nes: ['nes', 'famicom', 'fc'],
    fds: ['fds', 'famicom disk', 'famicom disk system'],
    psx: ['ps1', 'psx', 'playstation', 'playstation 1'],
    psp: ['psp'],
    megadrive: ['mega drive', 'megadrive', 'genesis', 'sega genesis', 'md'],
    pcengine: ['pce', 'pc engine', 'tg16', 'turbografx', 'turbografx-16'],
    pcenginecd: ['pce cd', 'pc engine cd', 'tgcd', 'turbografx cd'],
    gb: ['gb', 'game boy', 'gameboy', 'dmg'],
    gbc: ['gbc', 'game boy color'],
    gba: ['gba', 'game boy advance'],
    n64: ['n64', 'nintendo 64'],
    dreamcast: ['dreamcast', 'dc'],
    saturn: ['saturn', 'sega saturn'],
    neogeo: ['neogeo', 'neo geo', 'neo-geo'],
  };

  const encoder = new TextEncoder();
  const EMPTY_FILES_BYTES = encoder.encode(JSON.stringify({ files: [] })).length;
  const CATALOG = (window.KW_I18N && typeof window.KW_I18N === 'object') ? window.KW_I18N : { es: {}, en: {}, fr: {}, it: {}, de: {}, 'pt-BR': {} };

  const $ = (id) => document.getElementById(id);

  const ui = {
    metaThemeColor: $('meta-theme-color'),
    bootView: $('boot-view'),
    authView: $('auth-view'),
    login: $('login'),
    pin: $('pin'),
    pinError: $('pin-error'),
    pinSubmit: $('pin-submit'),
    loginStatus: $('login-status'),
    authExpired: $('auth-expired'),
    app: $('app'),
    appTitle: $('app-title'),
    offlineView: $('offline-view'),
    offlineRetry: $('offline-retry'),
    offlineTheme: $('offline-theme'),
    offlineThemeName: $('offline-theme-name'),
    offlineWifi: $('offline-wifi'),
    offlineStatus: $('offline-status'),
    free: $('free'),
    openSettings: $('open-settings'),
    connectionBanner: $('connection-banner'),
    bannerRetry: $('banner-retry'),
    notice: $('notice'),
    bay: $('bay'),
    bayTitle: $('bay-title'),
    chooseFiles: $('choose-files'),
    fileInput: $('file-input'),
    tray: $('tray'),
    trayTitle: $('tray-title'),
    trayCount: $('tray-count'),
    clearTray: $('clear-tray'),
    clearHint: $('clear-hint'),
    emptyState: $('empty-state'),
    rows: $('rows'),
    uploadDock: $('upload-dock'),
    uploadSummary: $('upload-summary'),
    overallProgress: $('overall-progress'),
    upload: $('upload'),
    systemPicker: $('system-picker'),
    pickerContext: $('picker-context'),
    pickerClose: $('picker-close'),
    pickerAutoNote: $('picker-auto-note'),
    systemSearch: $('system-search'),
    searchClear: $('search-clear'),
    resultCount: $('result-count'),
    systemListbox: $('system-listbox'),
    pickerEmpty: $('picker-empty'),
    pickerEmptyTitle: $('picker-empty-title'),
    searchReset: $('search-reset'),
    showAll: $('show-all'),
    pickerLinkedNote: $('picker-linked-note'),
    settingsDialog: $('settings-dialog'),
    settingsClose: $('settings-close'),
    settingsStatus: $('settings-status'),
    settingsError: $('settings-error'),
    settingsDone: $('settings-done'),
    pinToggle: $('pin-toggle'),
    pinHelp: $('pin-help'),
    pinOffWarning: $('pin-off-warning'),
    pinNextNote: $('pin-next-note'),
    pinBusyHint: $('pin-busy-hint'),
    pinConfirm: $('pin-confirm'),
    pinConfirmText: $('pin-confirm-text'),
    pinConfirmYes: $('pin-confirm-yes'),
    pinConfirmNo: $('pin-confirm-no'),
    pinStatus: $('pin-status'),
    serverPort: $('server-port'),
    serverVersion: $('server-version'),
    refreshList: $('refresh-list'),
    refreshBusyHint: $('refresh-busy-hint'),
    refreshStatus: $('refresh-status'),
    settingsSession: $('settings-session'),
    logout: $('logout'),
    logoutBusyHint: $('logout-busy-hint'),
    logoutStatus: $('logout-status'),
    themeDialog: $('theme-dialog'),
    themeDialogClose: $('theme-dialog-close'),
    themeDialogDone: $('theme-dialog-done'),
    themeStatus: $('theme-status'),
    liveStatus: $('live-status'),
    liveAlert: $('live-alert'),
  };

  function initialLocale() {
    const htmlLang = document.documentElement.lang;
    const normalized = normalizeLocale(htmlLang);
    if (normalized) return normalized;
    const languages = (navigator && Array.isArray(navigator.languages)) ? navigator.languages : [];
    for (const tag of languages) {
      const found = normalizeLocale(tag);
      if (found) return found;
    }
    return 'es';
  }

  function initialTheme() {
    const attr = document.documentElement.dataset.theme;
    if (THEME_IDS.includes(attr)) return attr;
    try {
      const stored = localStorage.getItem('kw_theme');
      if (THEME_IDS.includes(stored)) return stored;
    } catch (error) {
      /* storage unavailable */
    }
    return 'cyberpunk';
  }

  const state = {
    locale: initialLocale(),
    theme: initialTheme(),
    currentView: 'boot',
    online: true,
    loggedIn: false,
    authenticated: false,
    sessionValid: false,
    sessionExpired: false,
    pinRequired: false,
    currentPinEnabled: false,
    esEnabled: true,
    freeBytes: null,
    version: '',
    port: null,
    config: { schema: 1, port: null, pin_enabled: false, language: 'es', theme: initialTheme() },
    systems: [],
    systemById: new Map(),
    searchIndex: [],
    rows: [],
    nextRowId: 1,
    previewPending: 0,
    classifyPending: 0,
    uploading: false,
    uploadBatch: null,
    activeUploads: 0,
    movingCount: 0,
    refreshing: false,
    loggingOut: false,
    savingLanguage: false,
    pinSaving: false,
    pinPending: null,
    retryingConnection: false,
    offlineRetrying: false,
    offlineStatus: null,
    settingsStatus: null,
    settingsError: null,
    themeDialogStatus: null,
    pinStatus: null,
    refreshStatus: null,
    logoutStatus: null,
    notice: null,
    finePointer: true,
    picker: null,
    pickerComposing: false,
    loginSubmitting: false,
    loginSeq: 0,
    loginController: null,
    loginComposing: false,
    pinLastValue: '',
    lastRejected: '',
    pinAutoTimer: null,
    loginError: null,
    cooldownUntil: 0,
    cooldownTimer: null,
    cooldownKind: null,
    modal: null,
    ignorePopCount: 0,
    savedScrollY: 0,
    xhrs: new Set(),
    previewQueue: { queue: [], active: 0 },
    classifyQueue: { items: [], timer: null, sending: false },
  };

  /* ---------- i18n and formatting ---------- */

  function normalizeLocale(tag) {
    if (typeof tag !== 'string') return null;
    const value = tag.trim().toLowerCase().replace(/_/g, '-');
    if (!value) return null;
    if (value === 'pt' || value.startsWith('pt-')) return 'pt-BR';
    for (const locale of ['es', 'en', 'fr', 'it', 'de']) {
      if (value === locale || value.startsWith(locale + '-')) return locale;
    }
    return null;
  }

  function hasKey(key) {
    if (!key) return false;
    for (const catalog of Object.values(CATALOG)) {
      if (catalog && Object.prototype.hasOwnProperty.call(catalog, key)) return true;
    }
    return false;
  }

  function listFormat(items) {
    const values = (items || []).map((item) => String(item));
    if (!values.length) return '';
    try {
      return new Intl.ListFormat(state.locale, { style: 'long', type: 'conjunction' }).format(values);
    } catch (error) {
      const conjunctions = {
        es: ' y ', en: ' and ', fr: ' et ', it: ' e ', de: ' und ', 'pt-BR': ' e ',
      };
      const conjunction = conjunctions[state.locale] || ' and ';
      return values.length === 1
        ? values[0]
        : values.slice(0, -1).join(', ') + conjunction + values[values.length - 1];
    }
  }

  function t(key, params = {}) {
    if (!key) return '';
    const catalog = CATALOG[state.locale] || {};
    let value = Object.prototype.hasOwnProperty.call(catalog, key) ? catalog[key] : undefined;
    if (value === undefined) {
      const fallback = CATALOG.es || {};
      value = Object.prototype.hasOwnProperty.call(fallback, key) ? fallback[key] : undefined;
    }
    if (value === undefined) return key;
    let template = value;
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      let category = String(params.count) === '1' ? 'one' : 'other';
      try {
        category = new Intl.PluralRules(state.locale).select(Number(params.count));
      } catch (error) {
        category = String(params.count) === '1' ? 'one' : 'other';
      }
      template = value[category] || value.other || value.one || key;
    }
    return String(template).replace(/\{([a-zA-Z_][a-zA-Z0-9_]*)\}/g, (match, name) => {
      if (!Object.prototype.hasOwnProperty.call(params, name)) return match;
      const param = params[name];
      if (Array.isArray(param)) return listFormat(param);
      if (param === null || param === undefined) return '';
      return String(param);
    });
  }

  function formatBytes(bytes) {
    if (bytes === null || bytes === undefined || !Number.isFinite(Number(bytes))) return '—';
    let value = Number(bytes);
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    let unit = 0;
    while (value >= 1024 && unit < units.length - 1) {
      value /= 1024;
      unit += 1;
    }
    let formatted;
    try {
      formatted = new Intl.NumberFormat(state.locale, {
        maximumFractionDigits: unit === 0 ? 0 : 1,
      }).format(value);
    } catch (error) {
      formatted = unit === 0 ? String(Math.round(value)) : value.toFixed(1);
    }
    return `${formatted} ${units[unit]}`;
  }

  function formatPercent(ratio) {
    let clamped = Number(ratio);
    if (!Number.isFinite(clamped)) clamped = 0;
    clamped = Math.min(1, Math.max(0, clamped));
    const rounded = Math.round(clamped * 100);
    let formatted;
    try {
      formatted = new Intl.NumberFormat(state.locale, { maximumFractionDigits: 0 }).format(rounded);
    } catch (error) {
      formatted = String(rounded);
    }
    return `${formatted} %`;
  }

  function keyForCode(code) {
    if (!code || typeof code !== 'string') return null;
    if (hasKey(code)) return code;
    const prefixed = `server.${code}`;
    if (hasKey(prefixed)) return prefixed;
    const uiError = `ui.error.${code}`;
    if (hasKey(uiError)) return uiError;
    return null;
  }

  function descriptorFromCode(code, params, fallbackText) {
    const key = keyForCode(code);
    if (key) return { key, params: params || {} };
    if (typeof fallbackText === 'string' && fallbackText) return { text: fallbackText };
    if (code) return { text: String(code) };
    return null;
  }

  function messageOf(desc) {
    if (!desc) return '';
    if (typeof desc === 'string') return desc;
    if (desc.text !== undefined) return String(desc.text);
    if (desc.key) return t(desc.key, desc.params || {});
    if (desc.code) return descriptorFromCode(desc.code, desc.params, desc.error) ? t(desc.code, desc.params || {}) : String(desc.code);
    return '';
  }

  function resultReasonDescriptor(result) {
    if (!result) return null;
    const code = result.reason_code || null;
    if (code) {
      const key = keyForCode(code);
      if (key) return { key, params: result.reason_params || {} };
    }
    if (typeof result.reason === 'string' && result.reason) return { text: result.reason };
    return null;
  }

  function resultWarningDescriptors(result) {
    if (!result) return [];
    const meta = Array.isArray(result.warnings_meta) ? result.warnings_meta : [];
    const warnings = Array.isArray(result.warnings) ? result.warnings : [];
    const out = [];
    const count = Math.max(meta.length, warnings.length);
    for (let index = 0; index < count; index += 1) {
      const item = meta[index] || null;
      const fallback = typeof warnings[index] === 'string' ? warnings[index] : '';
      if (item && typeof item === 'object') {
        const key = keyForCode(item.code);
        if (key) {
          out.push({ key, params: item.params || {} });
          continue;
        }
      }
      if (fallback) out.push({ text: fallback });
      else if (item && item.code) out.push({ text: String(item.code) });
    }
    return out;
  }

  function errorDescriptor(error, fallbackKey) {
    if (!error) return fallbackKey ? { key: fallbackKey } : null;
    if (error.name === 'AbortError') return null;
    const data = error.data || {};
    if (error.status === 0) return { key: fallbackKey || 'ui.error.network' };
    const key = keyForCode(data.code);
    if (key) return { key, params: data.params || {} };
    if (typeof data.error === 'string' && data.error) return { text: data.error };
    if (fallbackKey) return { key: fallbackKey };
    if (error.status) return { key: 'ui.error.http', params: { status: error.status } };
    return { text: String(error.message || '') };
  }

  function apiErrorDescriptorFromResult(data, fallbackKey) {
    const payload = data || {};
    const reasonCode = payload.reason_code || null;
    if (reasonCode) {
      const key = keyForCode(reasonCode);
      if (key) return { key, params: payload.reason_params || payload.params || {} };
    }
    if (typeof payload.error === 'string' && payload.error) return { text: payload.error };
    const code = payload.code || null;
    if (code) {
      const key = keyForCode(code);
      if (key) return { key, params: payload.params || {} };
    }
    return { key: fallbackKey };
  }

  function applyStaticI18n() {
    document.documentElement.lang = state.locale;
    for (const el of document.querySelectorAll('[data-i18n]')) {
      const key = el.getAttribute('data-i18n');
      if (key) el.textContent = t(key);
    }
    for (const el of document.querySelectorAll('[data-i18n-attr]')) {
      const spec = el.getAttribute('data-i18n-attr') || '';
      for (const part of spec.split(';')) {
        const trimmed = part.trim();
        if (!trimmed) continue;
        const colon = trimmed.indexOf(':');
        if (colon < 1) continue;
        const attr = trimmed.slice(0, colon).trim();
        const key = trimmed.slice(colon + 1).trim();
        if (attr && key) el.setAttribute(attr, t(key));
      }
    }
  }

  function announce(message) {
    if (!message) return;
    ui.liveStatus.textContent = '';
    ui.liveStatus.textContent = String(message);
  }

  function alertLive(message) {
    if (!message) return;
    ui.liveAlert.textContent = '';
    ui.liveAlert.textContent = String(message);
  }

  function setNotice(desc, kind) {
    state.notice = desc ? { desc, kind: kind || '' } : null;
    renderNotice();
  }

  function renderNotice() {
    if (!state.notice) {
      ui.notice.hidden = true;
      ui.notice.textContent = '';
      ui.notice.removeAttribute('data-kind');
      return;
    }
    ui.notice.hidden = false;
    ui.notice.textContent = messageOf(state.notice.desc);
    if (state.notice.kind) ui.notice.dataset.kind = state.notice.kind;
    else ui.notice.removeAttribute('data-kind');
  }

  function renderDesc(el, desc, kind) {
    if (!desc) {
      el.hidden = true;
      el.textContent = '';
      el.removeAttribute('data-kind');
      return;
    }
    el.hidden = false;
    el.textContent = messageOf(desc);
    if (kind) el.dataset.kind = kind;
  }

  /* ---------- Theme handling ---------- */

  function themeName(id) {
    const key = `ui.theme.${id}`;
    return hasKey(key) ? t(key) : id;
  }

  function validTheme(id) {
    return typeof id === 'string' && THEME_IDS.includes(id);
  }

  function updateMetaThemeColor() {
    let bg = '';
    try {
      bg = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
    } catch (error) {
      bg = '';
    }
    if (bg) ui.metaThemeColor.setAttribute('content', bg);
  }

  function updateThemeCards() {
    for (const label of document.querySelectorAll('[data-theme-choice]')) {
      const id = label.getAttribute('data-theme-choice');
      const input = label.querySelector('input[type="radio"]');
      if (!input) continue;
      const selected = id === state.theme;
      input.checked = selected;
      label.classList.toggle('is-selected', selected);
    }
  }

  function updateThemeButton() {
    if (ui.offlineThemeName) ui.offlineThemeName.textContent = themeName(state.theme);
  }

  function applyThemeDom(theme) {
    const chosen = validTheme(theme) ? theme : 'cyberpunk';
    state.theme = chosen;
    document.documentElement.dataset.theme = chosen;
    updateMetaThemeColor();
    updateThemeCards();
    updateThemeButton();
  }

  function storeThemeFallback(theme) {
    try {
      localStorage.setItem('kw_theme', theme);
    } catch (error) {
      /* private mode: theme still applies in this page */
    }
  }

  async function setTheme(theme, options = {}) {
    if (!validTheme(theme)) return false;
    const source = options.source || 'settings';
    const previous = state.theme;
    const seq = (state.themeSeq || 0) + 1;
    state.themeSeq = seq;
    if (source === 'theme-dialog') state.themeDialogStatus = null;
    else state.settingsError = null;
    if (state.currentView === 'offline' || !state.online) {
      applyThemeDom(theme);
      storeThemeFallback(theme);
      state.config.theme = theme;
      return true;
    }
    applyThemeDom(theme);
    storeThemeFallback(theme);
    try {
      const data = await apiFetch('/api/config', {
        method: 'POST',
        jsonBody: { theme },
      });
      if (seq !== state.themeSeq) return false;
      if (data && data.config) mergeConfig(data.config);
      state.config.theme = theme;
      announce(t('ui.live.theme_changed', { name: themeName(theme) }));
      if (source === 'theme-dialog') {
        state.themeDialogStatus = { key: 'ui.live.theme_changed', params: { name: themeName(theme) } };
      } else {
        state.settingsStatus = { key: 'ui.settings.saved' };
        state.settingsError = null;
      }
      renderAllDynamic();
      return true;
    } catch (error) {
      if (seq !== state.themeSeq) return false;
      applyThemeDom(previous);
      storeThemeFallback(previous);
      const desc = errorDescriptor(error, 'ui.settings.save_error');
      if (source === 'theme-dialog') state.themeDialogStatus = desc;
      else {
        state.settingsError = desc;
        state.settingsStatus = null;
      }
      renderAllDynamic();
      return false;
    }
  }

  function mergeConfig(config) {
    if (!config || typeof config !== 'object') return;
    if (typeof config.pin_enabled === 'boolean') state.config.pin_enabled = config.pin_enabled;
    if (typeof config.language === 'string' && normalizeLocale(config.language)) {
      state.config.language = normalizeLocale(config.language);
    }
    if (typeof config.theme === 'string' && validTheme(config.theme)) state.config.theme = config.theme;
    if (typeof config.port === 'number') {
      state.config.port = config.port;
      if (state.port === null) state.port = config.port;
    }
    if (typeof config.schema === 'number') state.config.schema = config.schema;
  }

  /* ---------- Locale switching ---------- */

  function updateLangButtons() {
    for (const button of document.querySelectorAll('[data-lang-choice]')) {
      const active = button.getAttribute('data-lang-choice') === state.locale;
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    }
  }

  function writeLangCookie(locale) {
    document.cookie = `kw_lang=${locale}; Path=/; Max-Age=31536000; SameSite=Lax`;
  }

  function setLocale(locale, options = {}) {
    const next = normalizeLocale(locale);
    if (!next) return;
    const persist = options.persist !== false;
    const announceIt = options.announceIt !== false;
    const changed = next !== state.locale;
    state.locale = next;
    document.documentElement.lang = next;
    if (persist) {
      writeLangCookie(next);
      try {
        localStorage.setItem('kw_lang', next);
      } catch (error) {
        /* cookie is the server-visible source */
      }
    }
    renderAll();
    if (announceIt && changed) announce(t('ui.live.lang_changed'));
  }

  async function setConsoleLanguage(language) {
    const next = normalizeLocale(language);
    if (!next || state.savingLanguage) return;
    state.savingLanguage = true;
    state.settingsStatus = null;
    state.settingsError = null;
    renderSettingsDynamic();
    try {
      const data = await apiFetch('/api/config', {
        method: 'POST',
        jsonBody: { language: next },
      });
      if (data && data.config) mergeConfig(data.config);
      state.config.language = next;
      state.savingLanguage = false;
      state.settingsStatus = { key: 'ui.settings.saved' };
      state.settingsError = null;
      renderSettingsDynamic();
    } catch (error) {
      state.savingLanguage = false;
      state.settingsError = errorDescriptor(error, 'ui.settings.save_error');
      state.settingsStatus = null;
      renderSettingsDynamic();
    }
  }

  /* ---------- API ---------- */

  class ApiError extends Error {
    constructor(status, data, bodyText, retryAfter) {
      super((data && data.error) || `HTTP ${status}`);
      this.name = 'ApiError';
      this.status = status;
      this.data = data || {};
      this.bodyText = bodyText || '';
      this.retryAfter = retryAfter;
    }
  }

  function parseJson(text) {
    if (!text) return null;
    try {
      return JSON.parse(text);
    } catch (error) {
      return null;
    }
  }

  function parseRetryAfter(response, data) {
    let seconds = null;
    try {
      const header = response && response.headers ? response.headers.get('Retry-After') : null;
      if (header !== null && header !== undefined && header !== '') {
        const parsed = Number(header);
        if (Number.isFinite(parsed) && parsed >= 0) seconds = parsed;
      }
    } catch (error) {
      seconds = null;
    }
    if (seconds === null && data && (data.retry_after !== undefined || data.retry_after !== null)) {
      const parsed = Number(data.retry_after);
      if (Number.isFinite(parsed) && parsed >= 0) seconds = parsed;
    }
    return seconds;
  }

  async function apiFetch(path, options = {}) {
    const method = options.method || (options.jsonBody !== undefined || options.formBody !== undefined ? 'POST' : 'GET');
    const headers = Object.assign({ 'Accept-Language': state.locale }, options.headers || {});
    let body;
    if (options.jsonBody !== undefined) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(options.jsonBody);
    } else if (options.formBody !== undefined) {
      headers['Content-Type'] = 'application/x-www-form-urlencoded';
      body = options.formBody;
    }
    let response;
    try {
      response = await fetch(path, {
        method,
        headers,
        body,
        credentials: 'same-origin',
        signal: options.signal,
      });
    } catch (error) {
      if (error && error.name === 'AbortError') throw error;
      const failure = new ApiError(0, null, '', null);
      if (!options.noOfflineMark && state.currentView === 'app' && state.online) {
        markOfflineMidSession();
      }
      throw failure;
    }
    let text = '';
    try {
      text = await response.text();
    } catch (error) {
      text = '';
    }
    const data = parseJson(text);
    if (response.status === 401 && options.handle401 !== false) {
      handleUnauthorized(true);
    }
    if (!response.ok) {
      throw new ApiError(response.status, data, text, parseRetryAfter(response, data));
    }
    return data || {};
  }

  /* ---------- Scroll lock, modal manager, history and viewport ---------- */

  function isFocusableVisible(el) {
    if (!el || el.disabled) return false;
    if (el.hidden) return false;
    if (el.closest('[hidden]')) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  function lockScroll() {
    state.savedScrollY = window.scrollY || window.pageYOffset || 0;
    document.documentElement.style.setProperty('--scroll-y', `${state.savedScrollY}px`);
    document.documentElement.classList.add('modal-open');
    if (window.visualViewport) {
      const updateHeight = () => {
        if (!state.modal || !window.visualViewport) return;
        document.documentElement.style.setProperty('--vvh', `${window.visualViewport.height}px`);
      };
      state.viewportHandler = updateHeight;
      window.visualViewport.addEventListener('resize', updateHeight);
      window.visualViewport.addEventListener('scroll', updateHeight);
      updateHeight();
    }
  }

  function unlockScroll() {
    if (window.visualViewport && state.viewportHandler) {
      window.visualViewport.removeEventListener('resize', state.viewportHandler);
      window.visualViewport.removeEventListener('scroll', state.viewportHandler);
    }
    state.viewportHandler = null;
    document.documentElement.classList.remove('modal-open');
    document.documentElement.style.removeProperty('--scroll-y');
    document.documentElement.style.removeProperty('--vvh');
    window.scrollTo(0, state.savedScrollY);
  }

  function openModal(dialog, opener, options = {}) {
    if (state.modal) {
      closeModal({ restoreFocus: false, skipHistory: true });
    }
    state.modal = {
      dialog,
      opener: opener || null,
      pushed: false,
      onClose: options.onClose || null,
      historyId: dialog.id || 'dialog',
    };
    lockScroll();
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', '');
    }
    try {
      history.pushState({ kwModal: state.modal.historyId }, '');
      state.modal.pushed = true;
    } catch (error) {
      if (state.modal) state.modal.pushed = false;
    }
  }

  function closeModal(options = {}) {
    const modal = state.modal;
    if (!modal) return;
    const fromPop = Boolean(options.fromPop);
    const restoreFocus = options.restoreFocus !== false;
    const skipHistory = Boolean(options.skipHistory);
    state.modal = null;
    try {
      if (modal.dialog.open && typeof modal.dialog.close === 'function') modal.dialog.close();
      else modal.dialog.removeAttribute('open');
    } catch (error) {
      modal.dialog.removeAttribute('open');
    }
    if (modal.dialog === ui.systemPicker) ui.systemSearch.setAttribute('aria-expanded', 'false');
    unlockScroll();
    if (typeof modal.onClose === 'function') {
      try {
        modal.onClose();
      } catch (error) {
        /* cleanup must never break closing */
      }
    }
    if (modal.pushed && !fromPop && !skipHistory) {
      state.ignorePopCount += 1;
      try {
        history.back();
      } catch (error) {
        state.ignorePopCount = Math.max(0, state.ignorePopCount - 1);
      }
    }
    if (restoreFocus && modal.opener && document.contains(modal.opener)
      && !modal.opener.disabled && !modal.opener.closest('[hidden]')) {
      try {
        modal.opener.focus({ preventScroll: true });
      } catch (error) {
        modal.opener.focus();
      }
    }
  }

  function wireDialog(dialog) {
    dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      closeModal();
    });
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) closeModal();
    });
    dialog.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        closeModal();
        return;
      }
      if (event.key !== 'Tab') return;
      const focusables = Array.from(
        dialog.querySelectorAll('button, input, [href], select, textarea, [tabindex]:not([tabindex="-1"])')
      ).filter(isFocusableVisible);
      if (!focusables.length) {
        event.preventDefault();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      const active = document.activeElement;
      if (event.shiftKey) {
        if (active === first || !dialog.contains(active)) {
          event.preventDefault();
          last.focus();
        }
      } else if (active === last) {
        event.preventDefault();
        first.focus();
      }
    });
  }

  window.addEventListener('popstate', () => {
    if (state.ignorePopCount > 0) {
      state.ignorePopCount -= 1;
      if (state.modal && !state.modal.pushed) {
        try {
          history.pushState({ kwModal: state.modal.historyId }, '');
          state.modal.pushed = true;
        } catch (error) {
          state.modal.pushed = false;
        }
      }
      if (!state.modal) window.scrollTo(0, state.savedScrollY);
      return;
    }
    if (state.modal) closeModal({ fromPop: true });
  });

  /* ---------- Error and auth handling ---------- */

  function failRow(row, desc, options = {}) {
    if (!row || row.removed) return;
    row.state = 'error';
    row.error = desc;
    row.errorKind = options.kind || 'classify';
    row.retry = options.retry || null;
    row.retryKind = options.kind || 'classify';
    row.progress = 0;
    row.upload422 = false;
    row.movingTo = null;
    row.moveConflict = false;
    renderRow(row);
    refreshChrome();
  }

  function failPendingClassify(desc) {
    const items = state.classifyQueue.items;
    state.classifyQueue.items = [];
    for (const entry of items) {
      settleClassifyEntry(entry);
      if (!isRowAlive(entry.row, entry.token)) continue;
      if (entry.row.state === 'clasificando') {
        failRow(entry.row, desc, {
          kind: 'classify',
          retry: () => retryClassify(entry.row),
        });
      }
    }
  }

  function handleUnauthorized(expired) {
    if (state.currentView === 'auth' && !state.loggedIn) return;
    state.sessionValid = false;
    state.loggedIn = false;
    state.authenticated = false;
    state.sessionExpired = Boolean(expired);
    state.pinRequired = state.currentPinEnabled || state.pinRequired;
    state.uploading = false;
    state.uploadBatch = null;
    state.activeUploads = 0;
    state.movingCount = 0;
    if (state.xhrs.size) {
      for (const xhr of Array.from(state.xhrs)) {
        try {
          xhr.abort();
        } catch (error) {
          /* ignore */
        }
      }
      state.xhrs.clear();
    }
    if (state.modal) closeModal({ restoreFocus: false });
    const sessionDesc = { key: 'ui.row.session_expired' };
    for (const row of state.rows.slice()) {
      if (row.removed) continue;
      if (row.state === 'subiendo') {
        row.progress = 0;
        failRow(row, sessionDesc, {
          kind: 'upload',
          retry: () => uploadRow(row, Boolean(row.overwrite)),
        });
      } else if (row.state === 'moviendo') {
        const target = row.movingTo;
        row.state = 'error-mover';
        row.error = sessionDesc;
        row.errorKind = 'move';
        row.moveConflict = false;
        row.progress = 0;
        row.retry = () => moveRow(row, target, { pickedByUser: true });
        renderRow(row);
      } else if (row.state === 'clasificando' || row.previewState === 'parsing') {
        row.previewState = 'done';
        failRow(row, sessionDesc, {
          kind: 'classify',
          retry: () => retryClassify(row),
        });
      }
    }
    failPendingClassify(sessionDesc);
    cancelQueuedPreviews();
    renderAllDynamic();
    showAuth({ expired: true });
  }

  function markOfflineMidSession() {
    if (state.currentView !== 'app') return;
    state.online = false;
    state.uploading = false;
    state.uploadBatch = null;
    const interrupted = { key: 'ui.row.check_interrupted' };
    for (const row of state.rows.slice()) {
      if (row.removed) continue;
      if (row.state === 'clasificando' || row.previewState === 'parsing') {
        if (row.previewState !== 'done') row.previewState = 'none';
        failRow(row, interrupted, {
          kind: 'classify',
          retry: () => retryClassify(row),
        });
      }
    }
    failPendingClassify(interrupted);
    cancelQueuedPreviews();
    ui.connectionBanner.hidden = false;
    ui.bannerRetry.disabled = false;
    ui.bannerRetry.textContent = t('ui.common.retry');
    if (state.modal) closeModal({ restoreFocus: false });
    renderAllDynamic();
  }

  function resetLoginState() {
    cancelPinAutoSubmit();
    clearCooldown();
    state.loginSubmitting = false;
    state.loginError = null;
    state.lastRejected = '';
    state.pinLastValue = '';
    state.loginComposing = false;
    state.pinComposing = false;
    if (state.loginController) {
      try {
        state.loginController.abort();
      } catch (error) {
        /* ignore */
      }
      state.loginController = null;
    }
    ui.pin.value = '';
    ui.pin.setAttribute('aria-invalid', 'false');
    ui.pinError.hidden = true;
    ui.pinError.textContent = '';
    ui.loginStatus.textContent = '';
    ui.login.removeAttribute('aria-busy');
    updatePinSubmitState();
  }

  function showAuth(options = {}) {
    const expired = Boolean(options.expired);
    state.currentView = 'auth';
    state.offline = false;
    resetLoginState();
    state.sessionExpired = expired;
    ui.authExpired.hidden = !expired;
    ui.bootView.hidden = true;
    ui.app.hidden = true;
    ui.offlineView.hidden = true;
    ui.connectionBanner.hidden = true;
    ui.authView.hidden = false;
    ui.login.hidden = false;
    state.loginError = null;
    renderAll();
    if (options.focus !== false) {
      try {
        ui.pin.focus({ preventScroll: true });
      } catch (error) {
        ui.pin.focus();
      }
    }
  }

  function showOffline() {
    state.currentView = 'offline';
    state.online = false;
    state.loggedIn = false;
    state.authenticated = false;
    state.sessionValid = false;
    state.offlineRetrying = false;
    state.offlineStatus = null;
    ui.bootView.hidden = true;
    ui.authView.hidden = true;
    ui.login.hidden = true;
    ui.app.hidden = true;
    ui.offlineView.hidden = false;
    renderAllDynamic();
  }

  function showAppView(options = {}) {
    state.currentView = 'app';
    state.online = true;
    state.sessionExpired = false;
    ui.bootView.hidden = true;
    ui.authView.hidden = true;
    ui.login.hidden = true;
    ui.offlineView.hidden = true;
    ui.app.hidden = false;
    ui.connectionBanner.hidden = true;
    ui.authExpired.hidden = true;
    renderAll();
    if (options.focus) {
      try {
        ui.appTitle.focus({ preventScroll: true });
      } catch (error) {
        ui.appTitle.focus();
      }
    }
  }

  /* ---------- Boot and config loading ---------- */

  function rebuildSystemIndex() {
    const collator = new Intl.Collator(state.locale, { sensitivity: 'base' });
    state.systemById = new Map();
    for (const system of state.systems) {
      if (system && typeof system.id === 'string') state.systemById.set(system.id, system);
    }
    const aliasMap = new Map();
    for (const [id, aliases] of Object.entries(ALIASES)) {
      if (state.systemById.has(id)) aliasMap.set(id, aliases.slice());
    }
    const entries = [];
    for (const system of state.systems) {
      if (!system || typeof system.id !== 'string') continue;
      const name = typeof system.name === 'string' && system.name ? system.name : system.id;
      const aliases = aliasMap.get(system.id) || [];
      const extensions = Array.isArray(system.extensions) ? system.extensions.map((ext) => String(ext).toLowerCase().replace(/^\./, '')) : [];
      const normName = normalizeSearch(name);
      const normId = normalizeSearch(system.id);
      const normAliases = aliases.map(normalizeSearch);
      const fields = [normName, normId].concat(normAliases).filter(Boolean);
      const compactFields = fields.map(compactSearch).filter(Boolean);
      entries.push({
        id: system.id,
        system,
        name,
        fields,
        compactFields,
        extensions,
        collatorName: name,
      });
    }
    entries.sort((a, b) => collator.compare(a.collatorName, b.collatorName));
    state.searchIndex = entries;
  }

  async function loadAppData() {
    const [status, systemsData, config] = await Promise.all([
      apiFetch('/api/status', { handle401: false, noOfflineMark: true }),
      apiFetch('/api/systems', { handle401: false, noOfflineMark: true }),
      apiFetch('/api/config', { handle401: false, noOfflineMark: true }),
    ]);
    state.version = typeof status.version === 'string' ? status.version : '';
    state.freeBytes = typeof status.free_bytes === 'number' ? status.free_bytes : null;
    state.esEnabled = status.es_enabled !== false;
    state.currentPinEnabled = status.pin_enabled !== undefined
      ? Boolean(status.pin_enabled)
      : Boolean(config && config.pin_enabled);
    state.port = typeof status.port === 'number'
      ? status.port
      : (config && typeof config.port === 'number' ? config.port : null);
    state.systems = Array.isArray(systemsData.systems) ? systemsData.systems.slice() : [];
    rebuildSystemIndex();
    if (config && typeof config === 'object') {
      state.config = {
        schema: typeof config.schema === 'number' ? config.schema : 1,
        port: typeof config.port === 'number' ? config.port : state.port,
        pin_enabled: Boolean(config.pin_enabled),
        language: normalizeLocale(config.language) || 'es',
        theme: validTheme(config.theme) ? config.theme : state.theme,
      };
      if (validTheme(config.theme)) {
        applyThemeDom(config.theme);
        storeThemeFallback(config.theme);
      }
    }
    state.loggedIn = true;
    state.authenticated = true;
    state.sessionValid = true;
    state.online = true;
    state.sessionExpired = false;
    state.pinRequired = false;
  }

  async function boot() {
    try {
      const auth = await apiFetch('/api/auth', { handle401: false, noOfflineMark: true });
      if (auth && auth.pin_required && !auth.authenticated) {
        state.currentPinEnabled = true;
        state.pinRequired = true;
        state.currentView = 'boot';
        showAuth({ expired: Boolean(auth.session_expired) });
        applyAuthQueryMarker();
        return;
      }
      await loadAppData();
      showAppView();
      cleanAuthQuery();
    } catch (error) {
      if (error && error.status === 401) {
        showAuth({ expired: true });
        applyAuthQueryMarker();
        return;
      }
      showOffline();
    }
  }

  function cleanAuthQuery() {
    try {
      const params = new URLSearchParams(window.location.search);
      if (!params.has('auth')) return;
      params.delete('auth');
      const query = params.toString();
      const next = window.location.pathname + (query ? `?${query}` : '') + window.location.hash;
      history.replaceState(history.state, '', next);
    } catch (error) {
      /* ignore */
    }
  }

  function applyAuthQueryMarker() {
    let marker = null;
    try {
      marker = new URLSearchParams(window.location.search).get('auth');
    } catch (error) {
      marker = null;
    }
    if (!marker) return;
    if (!['invalid', 'rate', 'locked'].includes(marker)) {
      cleanAuthQuery();
      return;
    }
    if (marker === 'invalid') state.loginError = { key: 'ui.login.invalid' };
    else if (marker === 'rate') state.loginError = { key: 'ui.login.rate_wait' };
    else state.loginError = { key: 'ui.login.locked' };
    renderLoginError();
    cleanAuthQuery();
  }

  async function retryBoot() {
    if (state.offlineRetrying) return;
    state.offlineRetrying = true;
    state.offlineStatus = null;
    renderOfflineDynamic();
    try {
      const auth = await apiFetch('/api/auth', { handle401: false, noOfflineMark: true });
      state.offlineRetrying = false;
      if (auth && auth.pin_required && !auth.authenticated) {
        state.currentPinEnabled = true;
        state.pinRequired = true;
        showAuth({ expired: Boolean(auth.session_expired) });
        applyAuthQueryMarker();
        return;
      }
      await loadAppData();
      showAppView({ focus: true });
    } catch (error) {
      state.offlineRetrying = false;
      if (error && error.status === 401) {
        showAuth({ expired: true });
        return;
      }
      state.online = false;
      state.offlineStatus = errorDescriptor(error, 'ui.offline.cannot_reach');
      renderOfflineDynamic();
      try {
        ui.offlineRetry.focus({ preventScroll: true });
      } catch (focusError) {
        ui.offlineRetry.focus();
      }
    }
  }

  async function retryConnection() {
    if (state.retryingConnection) return;
    state.retryingConnection = true;
    ui.bannerRetry.disabled = true;
    ui.bannerRetry.textContent = t('ui.offline.retrying');
    try {
      const [status, systemsData] = await Promise.all([
        apiFetch('/api/status', { handle401: false, noOfflineMark: true }),
        apiFetch('/api/systems', { handle401: false, noOfflineMark: true }),
      ]);
      state.online = true;
      state.version = typeof status.version === 'string' ? status.version : state.version;
      state.freeBytes = typeof status.free_bytes === 'number' ? status.free_bytes : null;
      state.esEnabled = status.es_enabled !== false;
      if (typeof status.port === 'number') state.port = status.port;
      if (status.pin_enabled !== undefined) state.currentPinEnabled = Boolean(status.pin_enabled);
      state.systems = Array.isArray(systemsData.systems) ? systemsData.systems.slice() : state.systems;
      rebuildSystemIndex();
      state.retryingConnection = false;
      ui.connectionBanner.hidden = true;
      ui.bannerRetry.disabled = false;
      ui.bannerRetry.textContent = t('ui.common.retry');
      announce(t('ui.offline.restored'));
      renderAllDynamic();
    } catch (error) {
      state.retryingConnection = false;
      ui.bannerRetry.disabled = false;
      ui.bannerRetry.textContent = t('ui.common.retry');
      if (error && error.status === 401) {
        handleUnauthorized(true);
        return;
      }
      announce(t('ui.offline.cannot_reach'));
    }
  }

  /* ---------- Login ---------- */

  function sanitizePin(value) {
    return String(value === null || value === undefined ? '' : value)
      .normalize('NFKC')
      .replace(/[^0-9]/g, '')
      .slice(0, 6);
  }

  function cancelPinAutoSubmit() {
    if (state.pinAutoTimer !== null) {
      clearTimeout(state.pinAutoTimer);
      state.pinAutoTimer = null;
    }
  }

  function schedulePinAutoSubmit(value) {
    cancelPinAutoSubmit();
    state.pinAutoTimer = setTimeout(() => {
      state.pinAutoTimer = null;
      if (state.loginComposing || state.loginSubmitting || isCooldownActive()) return;
      if (ui.pin.value !== value || value.length !== 6 || value === state.lastRejected) return;
      submitPin(false, value);
    }, PIN_AUTO_DELAY);
  }

  function showPinError(desc, invalid = true) {
    state.loginError = desc;
    ui.pinError.hidden = false;
    ui.pinError.textContent = messageOf(desc);
    ui.pin.setAttribute('aria-invalid', invalid ? 'true' : 'false');
  }

  function hidePinError() {
    state.loginError = null;
    ui.pinError.hidden = true;
    ui.pinError.textContent = '';
    ui.pin.setAttribute('aria-invalid', 'false');
  }

  function renderLoginError() {
    if (!state.loginError) {
      ui.pinError.hidden = true;
      ui.pinError.textContent = '';
      return;
    }
    let desc = state.loginError;
    if (state.cooldownKind === 'too_many' && isCooldownActive()) {
      desc = { key: 'ui.login.too_many', params: { seconds: Math.max(1, Math.ceil((state.cooldownUntil - Date.now()) / 1000)) } };
    }
    const text = messageOf(desc);
    ui.pinError.hidden = false;
    if (ui.pinError.textContent !== text) ui.pinError.textContent = text;
  }

  function isCooldownActive() {
    return state.cooldownUntil > Date.now();
  }

  function clearCooldown() {
    if (state.cooldownTimer !== null) {
      clearInterval(state.cooldownTimer);
      state.cooldownTimer = null;
    }
    state.cooldownUntil = 0;
    state.cooldownKind = null;
  }

  function startCooldown(seconds, kind) {
    clearCooldown();
    const duration = Number(seconds);
    if (!Number.isFinite(duration) || duration <= 0) return;
    state.cooldownUntil = Date.now() + duration * 1000;
    state.cooldownKind = kind || 'too_many';
    state.loginError = state.cooldownKind === 'too_many'
      ? { key: 'ui.login.too_many', params: { seconds: Math.ceil(duration) } }
      : { key: state.cooldownKind === 'locked' ? 'ui.login.locked' : 'ui.login.rate_limited', params: { count: Math.ceil(duration) } };
    renderLoginError();
    updatePinSubmitState();
    state.cooldownTimer = setInterval(() => {
      if (!isCooldownActive()) {
        clearCooldown();
        state.loginError = { key: 'ui.login.can_retry' };
        renderLoginError();
        updatePinSubmitState();
        announce(t('ui.login.can_retry'));
        return;
      }
      if (state.cooldownKind === 'too_many') {
        renderLoginError();
      }
    }, 500);
  }

  function updatePinSubmitState() {
    ui.pinSubmit.disabled = state.loginSubmitting || isCooldownActive();
  }

  function handlePinInput(event) {
    if (state.loginComposing) return;
    const input = ui.pin;
    const raw = input.value;
    const start = input.selectionStart === null || input.selectionStart === undefined ? raw.length : input.selectionStart;
    const digitsBefore = (raw.slice(0, start).match(/[0-9]/g) || []).length;
    const clean = sanitizePin(raw);
    if (clean !== raw) {
      input.value = clean;
      let position = 0;
      let seen = 0;
      while (position < clean.length && seen < digitsBefore) {
        seen += 1;
        position += 1;
      }
      try {
        input.setSelectionRange(position, position);
      } catch (error) {
        /* ignore */
      }
    }
    if (clean !== state.pinLastValue) {
      state.lastRejected = '';
      if (state.loginError && !isCooldownActive()) hidePinError();
    }
    state.pinLastValue = clean;
    cancelPinAutoSubmit();
    if (clean.length === 6 && clean !== state.lastRejected && !state.loginSubmitting
      && !isCooldownActive() && !state.loginComposing) {
      schedulePinAutoSubmit(clean);
    }
  }

  function submitLoginEvent(event) {
    if (event) event.preventDefault();
    submitPin(false, null);
  }

  async function submitPin(auto, forcedValue) {
    if (state.loginComposing) return;
    const input = ui.pin;
    let value = forcedValue;
    if (value === null || value === undefined) {
      const clean = sanitizePin(input.value);
      if (clean !== input.value) input.value = clean;
      state.pinLastValue = clean;
      value = clean;
    }
    if (!value || value.length !== 6) {
      if (!auto) {
        showPinError({ key: 'ui.login.missing' });
        try {
          input.focus();
        } catch (error) {
          /* ignore */
        }
      }
      return;
    }
    if (isCooldownActive()) {
      renderLoginError();
      updatePinSubmitState();
      return;
    }
    if (state.loginSubmitting) {
      if (state.loginInFlightValue === value) return;
      state.loginSeq += 1;
      if (state.loginController) {
        try {
          state.loginController.abort();
        } catch (error) {
          /* ignore */
        }
      }
    }
    cancelPinAutoSubmit();
    const seq = ++state.loginSeq;
    const controller = new AbortController();
    state.loginController = controller;
    state.loginSubmitting = true;
    state.loginInFlightValue = value;
    state.lastRejected = '';
    ui.login.setAttribute('aria-busy', 'true');
    ui.loginStatus.textContent = t('ui.login.submitting');
    updatePinSubmitState();
    try {
      await apiFetch('/api/login', {
        method: 'POST',
        formBody: new URLSearchParams({ pin: value }).toString(),
        signal: controller.signal,
        handle401: false,
        noOfflineMark: true,
      });
      if (seq !== state.loginSeq) return;
      state.loginSubmitting = false;
      state.loginController = null;
      state.lastRejected = '';
      state.loginError = null;
      ui.login.removeAttribute('aria-busy');
      ui.loginStatus.textContent = '';
      ui.pin.value = '';
      state.pinLastValue = '';
      hidePinError();
      ui.authExpired.hidden = true;
      state.sessionExpired = false;
      state.loggedIn = true;
      state.authenticated = true;
      state.sessionValid = true;
      state.pinRequired = false;
      clearCooldown();
      announce(t('ui.login.success'));
      try {
        await loadAppData();
        showAppView({ focus: true });
      } catch (error) {
        if (error && error.status === 401) {
          showAuth({ expired: true });
        } else {
          showOffline();
        }
      }
    } catch (error) {
      if (seq !== state.loginSeq) return;
      if (error && error.name === 'AbortError') return;
      state.loginSubmitting = false;
      state.loginController = null;
      ui.login.removeAttribute('aria-busy');
      updatePinSubmitState();
      const status = error && error.status;
      if (status === 0) {
        state.lastRejected = value;
        showPinError({ key: 'ui.login.network_long' });
        if (!auto) ui.loginStatus.textContent = t('ui.login.network');
        return;
      }
      if (status === 403) {
        state.lastRejected = value;
        showPinError({ key: 'ui.login.wrong' });
        try {
          input.focus();
          input.select();
        } catch (fieldError) {
          /* ignore */
        }
        return;
      }
      if (status === 429) {
        state.lastRejected = value;
        const data = (error && error.data) || {};
        const locked = data.code === 'server.pin_locked' || data.code === 'pin_locked';
        const retry = error.retryAfter !== null && error.retryAfter !== undefined ? Number(error.retryAfter) : 0;
        if (locked) {
          showPinError({ key: 'ui.login.locked' });
        } else if (Number.isFinite(retry) && retry > 0) {
          startCooldown(retry, 'too_many');
        } else {
          showPinError({ key: 'ui.login.rate_wait' });
        }
        updatePinSubmitState();
        return;
      }
      if (status === 400) {
        state.lastRejected = value;
        showPinError({ key: 'ui.login.format_error' });
        return;
      }
      state.lastRejected = value;
      const desc = errorDescriptor(error, 'ui.login.network_long');
      showPinError(desc);
      ui.loginStatus.textContent = messageOf(desc);
    }
  }

  async function logout() {
    if (state.loggingOut || anyBusy()) return;
    if (!state.currentPinEnabled || !state.loggedIn) return;
    state.loggingOut = true;
    state.logoutStatus = null;
    renderSettingsDynamic();
    try {
      await apiFetch('/api/logout', { method: 'POST', handle401: false, noOfflineMark: true });
    } catch (error) {
      /* Logging out is local even if the console is unreachable. */
    }
    state.loggingOut = false;
    state.loggedIn = false;
    state.authenticated = false;
    state.sessionValid = false;
    state.pinRequired = state.currentPinEnabled;
    state.pinLastValue = '';
    state.lastRejected = '';
    clearCooldown();
    if (state.modal) closeModal({ restoreFocus: false });
    for (const row of state.rows) {
      row.removed = true;
      row.token = null;
    }
    state.rows = [];
    ui.rows.replaceChildren();
    ui.pin.value = '';
    renderTray();
    renderDock();
    renderSettingsDynamic();
    showAuth({ expired: false });
    announce(t('ui.live.session_ended'));
  }

  /* ---------- Rows and state model ---------- */

  function extension(name) {
    const dot = name.lastIndexOf('.');
    return dot > 0 && dot < name.length - 1 ? name.slice(dot + 1).toLowerCase() : '';
  }

  function baseName(name) {
    const dot = name.lastIndexOf('.');
    return (dot > 0 ? name.slice(0, dot) : name).toLowerCase();
  }

  function isArchiveExt(ext) {
    return ARCHIVE_EXTENSIONS.has(ext);
  }

  function displayName(id) {
    if (!id) return '';
    const system = state.systemById.get(id);
    return system && typeof system.name === 'string' && system.name ? system.name : String(id);
  }

  function isRowAlive(row, token) {
    if (!row || row.removed) return false;
    if (token && row.token !== token) return false;
    return state.rows.includes(row);
  }

  function isRowBusy(row) {
    return row.state === 'subiendo' || row.state === 'moviendo' || row.state === 'clasificando'
      || row.previewState === 'parsing';
  }

  function anyBusy() {
    if (state.uploading || state.activeUploads > 0 || state.movingCount > 0) return true;
    if (state.previewPending > 0 || state.classifyPending > 0) return true;
    return state.rows.some((row) => row.state === 'clasificando'
      || row.state === 'subiendo' || row.state === 'moviendo' || row.previewState === 'parsing');
  }

  function globalLocked() {
    return !state.online || state.loggingOut || state.uploading
      || state.activeUploads > 0 || state.movingCount > 0;
  }

  function canAddFiles() {
    return state.online && state.sessionValid && state.loggedIn && state.currentView === 'app';
  }

  function isRowLocked(row) {
    return globalLocked() || row.state === 'subiendo' || row.state === 'moviendo';
  }

  function uploadTargetLabel(row) {
    if (row.choice.mode === 'explicit' && row.choice.system) return displayName(row.choice.system);
    if (row.decision.system) return displayName(row.decision.system);
    return t('ui.system.auto');
  }

  function linkedRows(row) {
    if (!LINKED_EXTENSIONS.has(row.ext)) return [];
    const base = baseName(row.name);
    return state.rows.filter((other) => other !== row
      && LINKED_EXTENSIONS.has(other.ext)
      && baseName(other.name) === base);
  }

  function companionMismatch(row) {
    if (!row.placed) return null;
    for (const other of linkedRows(row)) {
      if (!other.placed) continue;
      if (other.decision.system && row.decision.system && other.decision.system !== row.decision.system) {
        return { row: other, system: other.decision.system };
      }
    }
    return null;
  }

  function rememberedChoice(ext) {
    if (!ext || isArchiveExt(ext)) return '';
    let stored = '';
    try {
      stored = localStorage.getItem(`kw_choice_${ext}`) || '';
    } catch (error) {
      stored = '';
    }
    return state.systemById.has(stored) ? stored : '';
  }

  function rememberChoice(row, system) {
    if (!system || isArchiveExt(row.ext)) return;
    const confidence = row.decision ? row.decision.confidence : '';
    if (confidence !== 'ambiguous' && confidence !== 'unknown') return;
    try {
      localStorage.setItem(`kw_choice_${row.ext}`, system);
    } catch (error) {
      /* storage unavailable: simply not remembered */
    }
  }

  function purgeLegacyChoiceKeys() {
    const remove = (key) => {
      try {
        localStorage.removeItem(key);
      } catch (error) {
        /* ignore */
      }
    };
    try {
      const keys = [];
      for (let index = 0; index < localStorage.length; index += 1) {
        const key = localStorage.key(index);
        if (key) keys.push(key);
      }
      for (const key of keys) {
        if (!key.toLowerCase().startsWith('kw_choice_')) continue;
        const suffix = key.slice('kw_choice_'.length).toLowerCase();
        if (ARCHIVE_EXTENSIONS.has(suffix)) remove(key);
      }
    } catch (error) {
      /* ignore */
    }
    remove('kw_choice_zip');
    remove('kw_choice_7z');
  }

  function recentSystems() {
    let raw = null;
    try {
      raw = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
    } catch (error) {
      raw = [];
    }
    if (!Array.isArray(raw)) return [];
    const seen = new Set();
    const result = [];
    for (const id of raw) {
      if (typeof id !== 'string' || seen.has(id) || !state.systemById.has(id)) continue;
      seen.add(id);
      result.push(id);
      if (result.length >= RECENT_MAX) break;
    }
    return result;
  }

  function recordRecent(systemId) {
    if (!state.systemById.has(systemId)) return;
    const current = recentSystems().filter((id) => id !== systemId);
    current.unshift(systemId);
    try {
      localStorage.setItem(RECENT_KEY, JSON.stringify(current.slice(0, RECENT_MAX)));
    } catch (error) {
      /* ignore */
    }
  }

  function plateInfo(row) {
    const label = t('ui.system.label');
    if (row.state === 'clasificando') {
      if (row.userChosen && row.choice.system) {
        const name = displayName(row.choice.system);
        return {
          label,
          value: name,
          sub: '',
          aria: t('ui.system.choose_for', { file: row.name, system: name }),
        };
      }
      const value = row.previewState === 'parsing' ? t('ui.system.reading_zip') : t('ui.system.searching');
      return {
        label,
        value,
        sub: '',
        aria: t('ui.system.choose_for', { file: row.name, system: value }),
      };
    }
    if (row.state === 'moviendo') {
      const target = displayName(row.movingTo || row.decision.system);
      return {
        label,
        value: target,
        sub: '',
        aria: t('ui.system.choose_for', { file: row.name, system: target }),
      };
    }
    const placed = row.placed && ['guardado', 'revisar', 'error-mover'].includes(row.state);
    if (placed) {
      const system = displayName(row.decision.system);
      return {
        label,
        value: system,
        sub: '',
        aria: t('ui.system.change_saved_for', { file: row.name, system }),
      };
    }
    if (isArchiveExt(row.ext) && row.choice.mode === 'auto') {
      let value = t('ui.system.auto');
      let sub = t('ui.system.auto_sub');
      if (row.decision.source === 'entries') {
        if (row.decision.system) {
          value = displayName(row.decision.system);
          sub = t('ui.row.preview_confirm');
        } else if (row.decision.confidence === 'ambiguous' && row.decision.candidates.length > 0) {
          sub = t('ui.row.preview_pending_header');
        }
      }
      return {
        label,
        value,
        sub,
        aria: t('ui.system.choose_for', { file: row.name, system: value }),
      };
    }
    if (row.choice.mode === 'explicit' && row.choice.system) {
      const system = displayName(row.choice.system);
      return {
        label,
        value: system,
        sub: '',
        aria: t('ui.system.choose_for', { file: row.name, system }),
      };
    }
    return {
      label,
      value: t('ui.system.choose'),
      sub: '',
      aria: t('ui.system.choose_for', { file: row.name, system: t('ui.system.choose') }),
    };
  }

  function rowStatusInfo(row) {
    const d = row.decision;
    switch (row.state) {
      case 'clasificando': {
        const text = row.previewState === 'parsing' ? t('ui.row.reading_zip') : t('ui.row.classifying');
        return { icon: '↻', text, chip: '' };
      }
      case 'listo': {
        let chip = '';
        if (isArchiveExt(row.ext)) {
          if (row.choice.mode === 'auto') chip = t('ui.badge.automatic');
          else if (!row.userChosen && row.choice.origin === 'server') chip = t('ui.badge.detected');
        } else if (row.choice.origin === 'server' || row.choice.origin === 'none') {
          if (d.confidence === 'certain') chip = t('ui.badge.detected');
          else if (d.confidence === 'probable') chip = t('ui.badge.suggested');
        }
        return { icon: '✓', text: t('ui.row.ready'), chip };
      }
      case 'elige-sistema':
        return { icon: '!', text: t('ui.row.missing_system'), chip: '' };
      case 'subiendo':
        return { icon: '↑', text: t('ui.row.uploading', { percent: formatPercent(row.progress) }), chip: '' };
      case 'guardado':
        return { icon: '✓', text: t('ui.row.saved', { system: displayName(d.system) }), chip: '' };
      case 'revisar':
        return { icon: '!', text: t('ui.row.review', { system: displayName(d.system) }), chip: t('ui.badge.review') };
      case 'conflicto':
        return { icon: '!', text: t('ui.row.conflict', { system: uploadTargetLabel(row) }), chip: '' };
      case 'error': {
        let title = t('ui.state.error');
        if (row.errorKind === 'upload') title = t('ui.row.failed_upload');
        else if (row.errorKind === 'classify') title = t('ui.row.failed_check');
        return { icon: '×', text: title, chip: '' };
      }
      case 'omitido':
        return { icon: '–', text: t('ui.row.omitted'), chip: '' };
      case 'moviendo':
        return { icon: '↻', text: t('ui.row.moving_to', { system: displayName(row.movingTo) }), chip: '' };
      case 'error-mover':
        return {
          icon: '!',
          text: t('ui.row.move_failed', {
            dest: displayName(row.movingTo),
            origin: displayName(d.system),
          }),
          chip: '',
        };
      default:
        return { icon: '•', text: t(`state.${row.state}`), chip: '' };
    }
  }

  function rowReasonText(row) {
    const d = row.decision;
    if (row.state === 'subiendo' || row.state === 'moviendo' || row.state === 'clasificando') return '';
    if (row.state === 'error') return messageOf(row.error);
    if (row.state === 'error-mover') return messageOf(row.error);
    if (row.state === 'conflicto') return t('ui.row.conflict_hint');
    let desc = d.reason;
    if (row.ext === '7z' && row.state === 'listo' && d.source === 'name' && !d.errorCode) {
      desc = { key: 'ui.row.auto.sevenzip_reason' };
    }
    let text = messageOf(desc);
    if (row.state === 'elige-sistema' && d.candidates && d.candidates.length > 0) {
      const candidateLine = t('ui.row.candidates', { count: d.candidates.length });
      text = text ? `${text} ${candidateLine}` : candidateLine;
    }
    return text;
  }

  function rowNoteDescriptor(row) {
    const mismatch = companionMismatch(row);
    if (mismatch) return { key: 'ui.note.companion', params: { system: displayName(mismatch.system) } };
    if (row.note) return row.note;
    if (row.upload422) return { key: 'ui.row.missing_system.upload422' };
    if (row.state === 'elige-sistema' && row.decision.source === 'archive-error') {
      return { key: 'ui.row.archive_error_hint' };
    }
    if (row.previewFallback && row.choice.mode === 'auto' && row.ext === 'zip') {
      return { key: 'ui.row.preview_fallback' };
    }
    if (row.choice.origin === 'remembered' && !isArchiveExt(row.ext)) {
      return { key: 'ui.note.remembered' };
    }
    return null;
  }

  function createRow(file) {
    const name = file && typeof file.name === 'string' && file.name ? file.name : 'file';
    const row = {
      id: state.nextRowId += 1,
      file,
      name,
      ext: extension(name),
      size: file && typeof file.size === 'number' ? file.size : 0,
      state: 'clasificando',
      decision: {
        system: null,
        confidence: '',
        reason: null,
        reasonCode: null,
        reasonParams: null,
        warnings: [],
        warningCodes: [],
        candidates: [],
        previewed: false,
        source: '',
        needsUpload: false,
        errorCode: null,
        provisional: false,
      },
      choice: { mode: 'auto', system: null, origin: 'none' },
      userChosen: false,
      previewFallback: false,
      previewTooBig: false,
      previewCache: null,
      previewState: 'none',
      progress: 0,
      placed: false,
      movingTo: null,
      moveConflict: false,
      retry: null,
      retryKind: null,
      error: null,
      errorKind: null,
      note: null,
      upload422: false,
      overwrite: false,
      token: {},
      removed: false,
      el: {},
    };

    const li = document.createElement('li');
    li.className = 'card';
    li.dataset.rowId = String(row.id);
    li.dataset.state = 'clasificando';

    const article = document.createElement('article');
    article.className = 'card-body';
    article.setAttribute('aria-labelledby', `row-${row.id}-name`);

    const head = document.createElement('div');
    head.className = 'card-head';
    const heading = document.createElement('div');
    heading.className = 'card-heading';
    const nameEl = document.createElement('h3');
    nameEl.className = 'card-name';
    nameEl.id = `row-${row.id}-name`;
    nameEl.textContent = name;
    const metaEl = document.createElement('p');
    metaEl.className = 'card-meta';
    heading.append(nameEl, metaEl);

    const removeBtn = document.createElement('button');
    removeBtn.type = 'button';
    removeBtn.className = 'btn btn-ghost row-remove';
    removeBtn.addEventListener('click', () => removeRow(row));
    head.append(heading, removeBtn);

    const plate = document.createElement('button');
    plate.type = 'button';
    plate.className = 'system-plate';
    plate.setAttribute('aria-haspopup', 'dialog');
    const plateMain = document.createElement('span');
    plateMain.className = 'plate-main';
    const plateLabel = document.createElement('span');
    plateLabel.className = 'plate-label';
    const plateValue = document.createElement('span');
    plateValue.className = 'plate-value';
    const plateSub = document.createElement('span');
    plateSub.className = 'plate-sub';
    plateMain.append(plateLabel, plateValue, plateSub);
    const chevron = document.createElement('span');
    chevron.className = 'plate-chevron';
    chevron.setAttribute('aria-hidden', 'true');
    plate.append(plateMain, chevron);
    plate.addEventListener('click', () => openPicker(row));

    const status = document.createElement('div');
    status.className = 'row-status';
    const stateIcon = document.createElement('span');
    stateIcon.className = 'state-icon';
    stateIcon.setAttribute('aria-hidden', 'true');
    const stateText = document.createElement('span');
    stateText.className = 'row-state-text';
    const chip = document.createElement('span');
    chip.className = 'row-chip';
    status.append(stateIcon, stateText, chip);

    const reasons = document.createElement('div');
    reasons.className = 'row-reasons';
    const reason = document.createElement('p');
    reason.className = 'row-reason';
    const warnings = document.createElement('ul');
    warnings.className = 'warnings';
    reasons.append(reason, warnings);

    const note = document.createElement('p');
    note.className = 'row-note';
    const linked = document.createElement('p');
    linked.className = 'row-linked';

    const progress = document.createElement('progress');
    progress.className = 'row-progress';
    progress.max = 100;
    progress.value = 0;

    const actions = document.createElement('div');
    actions.className = 'row-actions';
    const makeAction = (action, className, handler) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = className;
      button.dataset.action = action;
      button.hidden = true;
      button.addEventListener('click', handler);
      actions.appendChild(button);
      return button;
    };
    const replaceBtn = makeAction('replace', 'btn btn-danger', () => {
      if (row.state !== 'conflicto' || globalLocked()) return;
      uploadRow(row, true);
    });
    const skipBtn = makeAction('skip', 'btn btn-ghost', () => {
      if (row.state !== 'conflicto' || globalLocked()) return;
      row.state = 'omitido';
      row.error = null;
      row.errorKind = null;
      row.retry = null;
      renderRow(row);
      refreshChrome();
    });
    const retryBtn = makeAction('retry', 'btn btn-ghost', () => {
      if (!row.retry || globalLocked()) return;
      const callback = row.retry;
      callback();
    });
    const retryMoveBtn = makeAction('retry-move', 'btn btn-ghost', () => {
      if (row.state !== 'error-mover' || row.moveConflict || globalLocked()) return;
      const target = row.movingTo || row.decision.system;
      if (row.retry) row.retry();
      else moveRow(row, target, { pickedByUser: false });
    });
    const moveCompanionBtn = makeAction('move-companion', 'btn btn-ghost', () => {
      const mismatch = companionMismatch(row);
      if (!mismatch || !mismatch.row || isRowLocked(mismatch.row)) return;
      const target = row.decision.system;
      if (!target || target === mismatch.row.decision.system) return;
      moveRow(mismatch.row, target, { pickedByUser: false });
    });

    article.append(head, plate, status, reasons, note, linked, progress, actions);
    li.appendChild(article);

    row.el = {
      li,
      name: nameEl,
      meta: metaEl,
      remove: removeBtn,
      plate,
      plateLabel,
      plateValue,
      plateSub,
      stateIcon,
      stateText,
      chip,
      reasons,
      reason,
      warnings,
      note,
      linked,
      progress,
      actions,
      replace: replaceBtn,
      skip: skipBtn,
      retry: retryBtn,
      retryMove: retryMoveBtn,
      moveCompanion: moveCompanionBtn,
    };
    return row;
  }

  function renderRow(row) {
    if (!row || !row.el || !row.el.li) return;
    const el = row.el;
    el.li.dataset.state = row.state;
    el.li.dataset.busy = (row.state === 'clasificando' || row.state === 'subiendo'
      || row.state === 'moviendo') ? 'true' : 'false';
    el.meta.textContent = row.ext ? `${formatBytes(row.size)} · .${row.ext}` : formatBytes(row.size);

    const plate = plateInfo(row);
    el.plateLabel.textContent = plate.label;
    el.plateValue.textContent = plate.value;
    el.plateSub.textContent = plate.sub || '';
    el.plateSub.hidden = !plate.sub;
    el.plate.setAttribute('aria-label', plate.aria);
    el.plate.disabled = isRowLocked(row);

    const status = rowStatusInfo(row);
    el.stateIcon.textContent = status.icon;
    el.stateText.textContent = status.text;
    el.chip.textContent = status.chip || '';
    el.chip.hidden = !status.chip;

    const reasonText = rowReasonText(row);
    el.reason.textContent = reasonText;
    el.reason.hidden = !reasonText;
    const warningDescs = (row.decision.warnings || []).slice();
    if (row.state === 'subiendo' || row.state === 'moviendo' || row.state === 'clasificando') {
      el.warnings.replaceChildren();
    } else if (warningDescs.length) {
      const fragment = document.createDocumentFragment();
      for (const warning of warningDescs) {
        const item = document.createElement('li');
        item.textContent = messageOf(warning);
        fragment.appendChild(item);
      }
      el.warnings.replaceChildren(fragment);
    } else {
      el.warnings.replaceChildren();
    }
    el.reasons.hidden = !reasonText && el.warnings.childElementCount === 0;

    const noteDesc = rowNoteDescriptor(row);
    el.note.textContent = noteDesc ? messageOf(noteDesc) : '';
    el.note.hidden = !noteDesc;

    const linked = linkedRows(row);
    if (linked.length) {
      el.linked.textContent = t('ui.row.linked', { files: listFormat(linked.map((item) => item.name)) });
      el.linked.hidden = false;
    } else {
      el.linked.textContent = '';
      el.linked.hidden = true;
    }

    if (row.state === 'subiendo') {
      el.progress.hidden = false;
      el.progress.max = 100;
      el.progress.value = Math.round((row.progress || 0) * 100);
    } else if (row.state === 'moviendo') {
      el.progress.hidden = false;
      el.progress.removeAttribute('value');
    } else {
      el.progress.hidden = true;
      el.progress.value = 0;
    }
    el.progress.setAttribute('aria-label', t('ui.progress.aria'));

    el.remove.disabled = isRowLocked(row);
    el.remove.textContent = t('ui.actions.remove');
    const savedLabel = row.placed || row.state === 'guardado' || row.state === 'revisar';
    el.remove.setAttribute(
      'aria-label',
      savedLabel
        ? t('ui.actions.remove_saved', { file: row.name })
        : t('ui.actions.remove_file', { file: row.name })
    );

    const mismatch = companionMismatch(row);
    const actionLock = globalLocked();
    el.replace.hidden = row.state !== 'conflicto';
    el.replace.disabled = actionLock;
    el.replace.textContent = t('ui.action.replace');
    el.skip.hidden = row.state !== 'conflicto';
    el.skip.disabled = actionLock;
    el.skip.textContent = t('ui.action.skip');
    const showRetry = row.state === 'error' && Boolean(row.retry);
    el.retry.hidden = !showRetry;
    el.retry.disabled = actionLock;
    el.retry.textContent = t('ui.actions.retry');
    const showRetryMove = row.state === 'error-mover' && !row.moveConflict && Boolean(row.retry);
    el.retryMove.hidden = !showRetryMove;
    el.retryMove.disabled = actionLock;
    el.retryMove.textContent = t('ui.actions.retry_move');
    const showMoveCompanion = Boolean(mismatch) && ['guardado', 'revisar'].includes(row.state);
    el.moveCompanion.hidden = !showMoveCompanion;
    el.moveCompanion.disabled = actionLock;
    el.moveCompanion.textContent = t('ui.actions.move_companion');
    el.actions.hidden = el.replace.hidden && el.skip.hidden && el.retry.hidden
      && el.retryMove.hidden && el.moveCompanion.hidden;
  }

  function renderRows() {
    for (const row of state.rows) renderRow(row);
  }

  function renderHeader() {
    ui.free.textContent = (!state.online || state.freeBytes === null)
      ? '—'
      : t('ui.free_space', { size: formatBytes(state.freeBytes) });
    ui.openSettings.disabled = !state.online || state.loggingOut || state.currentView !== 'app';
    ui.chooseFiles.disabled = !canAddFiles();
  }

  function updateBayTitle() {
    if (!ui.bayTitle) return;
    ui.bayTitle.removeAttribute('data-i18n');
    if (ui.bay.classList.contains('is-dragging')) {
      ui.bayTitle.textContent = t('ui.bay.dragging');
    } else {
      ui.bayTitle.textContent = state.finePointer ? t('ui.bay.title.desktop') : t('ui.bay.title.touch');
    }
  }

  function renderTray() {
    const count = state.rows.length;
    ui.trayCount.textContent = t('ui.tray.count', { count });
    ui.emptyState.hidden = count > 0;
    ui.bay.dataset.empty = count > 0 ? 'false' : 'true';
    const busy = anyBusy();
    const clearDisabled = count === 0 || busy || !state.online || state.loggingOut;
    ui.clearTray.disabled = clearDisabled;
    ui.clearHint.textContent = busy && state.online ? t('ui.tray.clear_busy') : '';
    ui.clearTray.title = busy && state.online ? t('ui.tray.clear_busy') : '';
    updateBayTitle();
  }

  function activeUploadRows() {
    return state.rows.filter((row) => row.state === 'subiendo');
  }

  function batchProgress() {
    const batch = state.uploadBatch;
    if (batch) {
      const active = activeUploadRows();
      let loaded = batch.completedBytes;
      for (const row of active) {
        loaded += Math.max(0, Math.min(1, row.progress || 0)) * (row.size || 0);
      }
      const totalBytes = batch.totalBytes > 0 ? batch.totalBytes : 1;
      const ratio = Math.min(1, Math.max(0, loaded / totalBytes));
      const done = Math.min(batch.rows.length, batch.completed + (active.length ? 1 : 0));
      return {
        done: Math.max(1, done),
        total: batch.rows.length,
        ratio,
      };
    }
    const active = activeUploadRows();
    let loaded = 0;
    let totalBytes = 0;
    for (const row of active) {
      totalBytes += row.size || 0;
      loaded += Math.max(0, Math.min(1, row.progress || 0)) * (row.size || 0);
    }
    const ratio = totalBytes > 0 ? loaded / totalBytes : 0;
    return {
      done: active.length ? 1 : 0,
      total: active.length || state.activeUploads || 1,
      ratio,
    };
  }

  function renderDock() {
    const count = state.rows.length;
    if (count === 0) {
      ui.uploadDock.hidden = true;
      return;
    }
    ui.uploadDock.hidden = false;
    const ready = state.rows.filter((row) => row.state === 'listo');
    const needsSystem = state.rows.filter((row) => row.state === 'elige-sistema').length;
    const conflicts = state.rows.filter((row) => row.state === 'conflicto').length;
    const errors = state.rows.filter((row) => row.state === 'error' || row.state === 'error-mover').length;
    const review = state.rows.filter((row) => row.state === 'revisar').length;
    const saved = state.rows.filter((row) => row.state === 'guardado').length;
    const activeUploads = activeUploadRows();
    const activeMoves = state.rows.filter((row) => row.state === 'moviendo');

    let summary = '';
    let label = t('ui.actions.upload');
    let disabled = true;
    let busy = false;
    let progressVisible = false;
    let progressValue = 0;
    let progressIndeterminate = false;

    if (!state.online) {
      summary = t('ui.dock.offline');
      label = t('ui.actions.upload');
      disabled = true;
    } else if (activeUploads.length > 0 || state.uploading || state.activeUploads > 0) {
      const progress = batchProgress();
      summary = t('ui.dock.progress', {
        done: progress.done,
        total: progress.total,
        percent: formatPercent(progress.ratio),
      });
      label = t('ui.dock.uploading');
      disabled = true;
      busy = true;
      progressVisible = true;
      progressValue = Math.round(progress.ratio * 100);
    } else if (activeMoves.length > 0 || state.movingCount > 0) {
      summary = t('ui.dock.moving_progress', { percent: formatPercent(0) });
      label = t('ui.dock.moving');
      disabled = true;
      busy = true;
      progressVisible = true;
      progressIndeterminate = true;
    } else if (anyBusy() && ready.length === 0) {
      summary = t('ui.dock.comparing');
      label = t('ui.actions.upload');
      disabled = true;
    } else {
      const parts = [];
      if (ready.length) parts.push(t('ui.dock.ready', { count: ready.length }));
      if (needsSystem) parts.push(t('ui.dock.attention', { count: needsSystem }));
      if (conflicts) parts.push(t('ui.dock.conflicts', { count: conflicts }));
      if (errors) parts.push(t('ui.dock.errors', { count: errors }));
      if (review) parts.push(t('ui.dock.review', { count: review }));
      if (ready.length > 0) {
        summary = parts.join(' · ');
      } else if (needsSystem > 0) {
        summary = t('ui.dock.disabled.needs_system');
      } else if (conflicts > 0) {
        summary = t('ui.dock.disabled.conflict');
      } else if (errors > 0) {
        summary = t('ui.dock.disabled.errors');
      } else if (review > 0) {
        summary = t('ui.dock.review', { count: review });
      } else if (saved > 0) {
        summary = t('ui.dock.saved', { count: saved });
      } else if (anyBusy()) {
        summary = t('ui.dock.comparing');
      } else {
        summary = t('ui.dock.disabled.none_ready');
      }
      disabled = globalLocked() || ready.length === 0 || anyBusy();
      if (ready.length === 1) label = t('ui.dock.upload_one');
      else if (ready.length > 1) label = t('ui.dock.upload_many', { count: ready.length });
      else label = t('ui.actions.upload');
    }

    ui.uploadSummary.textContent = summary;
    ui.upload.textContent = label;
    ui.upload.disabled = disabled;
    ui.upload.setAttribute('aria-busy', busy ? 'true' : 'false');
    ui.upload.setAttribute('aria-describedby', 'upload-summary');
    ui.overallProgress.hidden = !progressVisible;
    if (progressVisible) {
      if (progressIndeterminate) ui.overallProgress.removeAttribute('value');
      else ui.overallProgress.value = progressValue;
    }
  }

  function refreshChrome() {
    renderHeader();
    renderTray();
    renderDock();
    if (state.modal && state.modal.dialog === ui.settingsDialog) renderSettingsDynamic();
  }

  function updateRowProgress(row) {
    if (!row.el) return;
    const percent = Math.round(Math.max(0, Math.min(1, row.progress || 0)) * 100);
    if (row.state === 'subiendo') {
      row.el.progress.hidden = false;
      row.el.progress.max = 100;
      row.el.progress.value = percent;
      row.el.stateText.textContent = t('ui.row.uploading', { percent: formatPercent(row.progress) });
    }
    renderDock();
  }

  function removeRow(row, options = {}) {
    if (!row || row.removed) return;
    if (isRowLocked(row) || row.state === 'subiendo' || row.state === 'moviendo') return;
    const index = state.rows.indexOf(row);
    if (index < 0) return;
    row.removed = true;
    row.token = null;
    state.rows.splice(index, 1);
    const li = row.el.li;
    li.remove();
    if (options.announceIt !== false) announce(t('ui.live.removed', { file: row.name }));
    renderTray();
    renderDock();
    let target = null;
    if (state.rows.length) {
      const nextIndex = Math.min(index, state.rows.length - 1);
      target = state.rows[nextIndex].el.remove;
    } else {
      target = ui.chooseFiles;
    }
    if (target && !target.disabled) {
      try {
        target.focus({ preventScroll: true });
      } catch (error) {
        target.focus();
      }
    }
  }

  function clearTray() {
    if (state.rows.length === 0 || anyBusy() || !state.online || state.loggingOut) return;
    for (const row of state.rows) {
      row.removed = true;
      row.token = null;
    }
    state.rows = [];
    ui.rows.replaceChildren();
    announce(t('ui.live.cleared'));
    renderTray();
    renderDock();
    try {
      ui.chooseFiles.focus({ preventScroll: true });
    } catch (error) {
      ui.chooseFiles.focus();
    }
  }

  /* ---------- Preview and classification queues ---------- */

  function enqueuePreview(taskFn) {
    return new Promise((resolve) => {
      state.previewPending += 1;
      state.previewQueue.queue.push({ fn: taskFn, resolve });
      pumpPreviewQueue();
    });
  }

  function pumpPreviewQueue() {
    while (state.previewQueue.active < PREVIEW_CONCURRENCY && state.previewQueue.queue.length) {
      const task = state.previewQueue.queue.shift();
      state.previewQueue.active += 1;
      Promise.resolve()
        .then(task.fn)
        .then(
          (result) => task.resolve(result),
          () => task.resolve({ ok: false, code: 'unsupported' })
        )
        .finally(() => {
          state.previewQueue.active -= 1;
          state.previewPending = Math.max(0, state.previewPending - 1);
          renderTray();
          renderDock();
          pumpPreviewQueue();
        });
    }
  }

  function cancelQueuedPreviews() {
    const queued = state.previewQueue.queue;
    state.previewQueue.queue = [];
    for (const task of queued) {
      state.previewPending = Math.max(0, state.previewPending - 1);
      task.resolve(null);
    }
  }
  function normalizeSearch(value) {
    return String(value === null || value === undefined ? '' : value)
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLocaleLowerCase(state.locale)
      .replace(/[_\-/+.&]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function compactSearch(value) {
    return normalizeSearch(value).replace(/\s+/g, '');
  }

  function wordStarts(field, token) {
    const parts = field.split(' ');
    for (const part of parts) {
      if (part.startsWith(token)) return true;
    }
    return false;
  }

  function matchEntry(entry, query) {
    const q = normalizeSearch(query);
    if (!q) return 0;
    const compactQ = compactSearch(q);
    const tokens = q.split(' ').filter(Boolean);
    for (const field of entry.fields) {
      if (field === q) return 100;
    }
    for (const compact of entry.compactFields) {
      if (compact === compactQ) return 100;
    }
    for (const field of entry.fields) {
      if (field.startsWith(q)) return 80;
    }
    for (const compact of entry.compactFields) {
      if (compact.startsWith(compactQ)) return 80;
    }
    let allWordStart = true;
    let allSubstring = true;
    for (const token of tokens) {
      const compactToken = compactSearch(token);
      let best = 0;
      for (const field of entry.fields) {
        if (field === token) best = Math.max(best, 100);
        else if (field.startsWith(token)) best = Math.max(best, 80);
        else if (wordStarts(field, token)) best = Math.max(best, 60);
        else if (field.includes(token)) best = Math.max(best, 40);
      }
      for (const compact of entry.compactFields) {
        if (compact === compactToken) best = Math.max(best, 100);
        else if (compact.startsWith(compactToken)) best = Math.max(best, 80);
        else if (compact.includes(compactToken)) best = Math.max(best, 40);
      }
      const extToken = token.startsWith('.') ? token.slice(1) : token;
      if (entry.extensions.includes(extToken) || entry.extensions.includes(token)) {
        best = Math.max(best, 20);
      }
      if (best === 0) return 0;
      if (best < 60) allWordStart = false;
      if (best < 40) allSubstring = false;
    }
    if (allWordStart) return 60;
    if (allSubstring) return 40;
    return 20;
  }

  function buildClassifyItem(row) {
    let item = { name: row.name };
    let entriesCount = 0;
    if (row.ext === 'zip' && row.previewCache && !row.previewTooBig) {
      if (row.previewCache.error) {
        item = { name: row.name, error: row.previewCache.error };
      } else if (Array.isArray(row.previewCache.entries) && !row.previewFallback) {
        item = {
          name: row.name,
          entries: row.previewCache.entries,
          total_entries: row.previewCache.totalEntries,
        };
        entriesCount = row.previewCache.entries.length;
      }
    }
    let serialized = JSON.stringify(item);
    let bytes = encoder.encode(serialized).length;
    const singleBody = EMPTY_FILES_BYTES + bytes;
    if (row.ext === 'zip' && row.previewCache && Array.isArray(row.previewCache.entries)
      && !row.previewCache.error && !row.previewFallback
      && (singleBody > CLASSIFY_MAX_BYTES || entriesCount > CLASSIFY_MAX_TOTAL_ENTRIES)) {
      row.previewTooBig = true;
      row.previewFallback = true;
      item = { name: row.name };
      entriesCount = 0;
      serialized = JSON.stringify(item);
      bytes = encoder.encode(serialized).length;
    }
    return { item, bytes, entries: entriesCount };
  }

  function settleClassifyEntry(entry) {
    if (!entry || entry.settled) return;
    entry.settled = true;
    state.classifyPending = Math.max(0, state.classifyPending - 1);
  }

  function scheduleClassifyFlush(delay) {
    if (state.classifyQueue.timer !== null) {
      if (delay >= 25) return;
      clearTimeout(state.classifyQueue.timer);
    }
    state.classifyQueue.timer = setTimeout(() => {
      state.classifyQueue.timer = null;
      flushClassifyQueue();
    }, delay);
  }

  function enqueueClassifyRow(row) {
    if (!isRowAlive(row) || row.placed) return;
    if (!state.sessionValid) return;
    row.state = 'clasificando';
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.upload422 = false;
    row.progress = 0;
    renderRow(row);
    refreshChrome();
    const built = buildClassifyItem(row);
    const entry = {
      row,
      item: built.item,
      bytes: built.bytes,
      entries: built.entries,
      token: row.token,
      settled: false,
    };
    state.classifyQueue.items.push(entry);
    state.classifyPending += 1;
    const pendingBytes = state.classifyQueue.items.reduce((sum, item) => sum + item.bytes + 1, EMPTY_FILES_BYTES);
    const pendingEntries = state.classifyQueue.items.reduce((sum, item) => sum + item.entries, 0);
    if (state.classifyQueue.items.length >= CLASSIFY_MAX_ITEMS
      || pendingBytes >= CLASSIFY_MAX_BYTES
      || pendingEntries >= CLASSIFY_MAX_TOTAL_ENTRIES) {
      scheduleClassifyFlush(0);
    } else {
      scheduleClassifyFlush(25);
    }
  }

  async function flushClassifyQueue() {
    if (state.classifyQueue.sending) return;
    if (!state.classifyQueue.items.length) return;
    state.classifyQueue.sending = true;
    try {
      while (state.classifyQueue.items.length && state.sessionValid && state.online) {
        const batch = [];
        let bytes = EMPTY_FILES_BYTES;
        let entries = 0;
        while (state.classifyQueue.items.length) {
          const entry = state.classifyQueue.items[0];
          const dead = !isRowAlive(entry.row, entry.token) || entry.row.placed
            || ['subiendo', 'moviendo', 'guardado', 'revisar', 'error-mover'].includes(entry.row.state);
          if (dead) {
            state.classifyQueue.items.shift();
            settleClassifyEntry(entry);
            continue;
          }
          let itemBytes = entry.bytes;
          let itemEntries = entry.entries;
          const count = batch.length;
          let newBytes = bytes + itemBytes + (count > 0 ? 1 : 0);
          if (count > 0 && (count >= CLASSIFY_MAX_ITEMS || newBytes > CLASSIFY_MAX_BYTES
            || entries + itemEntries > CLASSIFY_MAX_TOTAL_ENTRIES)) {
            break;
          }
          if (count === 0 && newBytes > CLASSIFY_MAX_BYTES) {
            entry.item = { name: entry.row.name };
            entry.row.previewFallback = true;
            entry.row.previewTooBig = true;
            itemBytes = encoder.encode(JSON.stringify(entry.item)).length;
            entry.bytes = itemBytes;
            entry.entries = 0;
            itemEntries = 0;
            newBytes = EMPTY_FILES_BYTES + itemBytes;
          }
          state.classifyQueue.items.shift();
          batch.push(entry);
          bytes = newBytes;
          entries += itemEntries;
          if (batch.length >= CLASSIFY_MAX_ITEMS || bytes >= CLASSIFY_MAX_BYTES
            || entries >= CLASSIFY_MAX_TOTAL_ENTRIES) break;
        }
        if (!batch.length) break;
        await sendClassifyBatch(batch);
      }
    } finally {
      state.classifyQueue.sending = false;
      if (state.classifyQueue.items.length && state.sessionValid && state.online) {
        scheduleClassifyFlush(0);
      }
    }
  }

  function failClassifyEntry(entry, desc) {
    settleClassifyEntry(entry);
    const row = entry.row;
    if (!isRowAlive(row, entry.token)) return;
    failRow(row, desc, {
      kind: 'classify',
      retry: () => retryClassify(row),
    });
  }

  async function sendClassifyBatch(batch) {
    try {
      const data = await apiFetch('/api/classify', {
        method: 'POST',
        jsonBody: { files: batch.map((entry) => entry.item) },
        handle401: false,
        noOfflineMark: true,
      });
      const results = data && Array.isArray(data.results) ? data.results : [];
      for (let index = 0; index < batch.length; index += 1) {
        const entry = batch[index];
        settleClassifyEntry(entry);
        if (!isRowAlive(entry.row, entry.token)) continue;
        const result = results[index];
        if (!result || typeof result !== 'object') {
          failRow(entry.row, { key: 'ui.error.missing_result' }, {
            kind: 'classify',
            retry: () => retryClassify(entry.row),
          });
          continue;
        }
        applyResult(entry.row, result);
      }
      refreshChrome();
    } catch (error) {
      if (error && error.name === 'AbortError') {
        for (const entry of batch) settleClassifyEntry(entry);
        return;
      }
      if (error && error.status === 401) {
        for (const entry of batch) failClassifyEntry(entry, { key: 'ui.row.session_expired' });
        failPendingClassify({ key: 'ui.row.session_expired' });
        handleUnauthorized(true);
        return;
      }
      if (!error || error.status === 0) {
        for (const entry of batch) failClassifyEntry(entry, { key: 'ui.row.check_interrupted' });
        failPendingClassify({ key: 'ui.row.check_interrupted' });
        markOfflineMidSession();
        refreshChrome();
        return;
      }
      const desc = errorDescriptor(error, 'ui.error.http');
      for (const entry of batch) failClassifyEntry(entry, desc);
      refreshChrome();
    }
  }

  function applyResult(row, result) {
    if (!isRowAlive(row)) return;
    if (row.placed) return;
    const decision = {
      system: result.system || null,
      confidence: result.confidence || '',
      reason: resultReasonDescriptor(result),
      reasonCode: result.reason_code || null,
      reasonParams: result.reason_params || null,
      warnings: resultWarningDescriptors(result),
      warningCodes: (Array.isArray(result.warnings_meta) ? result.warnings_meta : [])
        .map((item) => item && item.code).filter(Boolean),
      candidates: Array.isArray(result.candidates) ? result.candidates.slice() : [],
      previewed: Boolean(result.previewed),
      source: result.source || 'name',
      needsUpload: Boolean(result.needs_upload) || Boolean(result.inspect && isArchiveExt(row.ext)),
      errorCode: result.error_code || null,
      provisional: Boolean(result.needs_upload),
    };
    row.decision = decision;
    if (row.state === 'subiendo' || row.state === 'moviendo') {
      renderRow(row);
      refreshChrome();
      return;
    }
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.progress = 0;
    row.note = null;
    row.upload422 = false;
    if (row.userChosen) {
      row.state = row.choice.mode === 'explicit' && row.choice.system ? 'listo' : 'elige-sistema';
      if (row.choice.mode === 'explicit' && row.choice.system) {
        row.state = 'listo';
        if (!isArchiveExt(row.ext)) rememberChoice(row, row.choice.system);
      }
      renderRow(row);
      return;
    }
    row.placed = false;
    if (isArchiveExt(row.ext)) {
      if (decision.source === 'archive-error') {
        row.choice = { mode: 'explicit', system: null, origin: 'none' };
        row.state = 'elige-sistema';
      } else if (decision.source === 'entries') {
        if (decision.system) {
          row.choice = { mode: 'auto', system: null, origin: 'none' };
          row.state = 'listo';
        } else if (decision.confidence === 'ambiguous' && decision.candidates.length > 0) {
          row.choice = { mode: 'auto', system: null, origin: 'none' };
          row.state = 'listo';
        } else {
          row.choice = { mode: 'explicit', system: null, origin: 'none' };
          row.state = 'elige-sistema';
        }
      } else {
        if (decision.system || (decision.confidence === 'ambiguous' && decision.candidates.length > 0)) {
          row.choice = { mode: 'auto', system: null, origin: 'none' };
          row.state = 'listo';
        } else {
          row.choice = { mode: 'explicit', system: null, origin: 'none' };
          row.state = 'elige-sistema';
        }
      }
    } else if (decision.system) {
      row.choice = { mode: 'explicit', system: decision.system, origin: 'server' };
      row.state = 'listo';
    } else {
      const remembered = (decision.confidence === 'ambiguous' || decision.confidence === 'unknown')
        ? rememberedChoice(row.ext)
        : '';
      if (remembered) {
        row.choice = { mode: 'explicit', system: remembered, origin: 'remembered' };
        row.state = 'listo';
        row.note = { key: 'ui.note.remembered' };
      } else {
        row.choice = { mode: 'explicit', system: null, origin: 'none' };
        row.state = 'elige-sistema';
      }
    }
    row.userChosen = false;
    row.progress = 0;
    renderRow(row);
  }

  function retryClassify(row) {
    if (!isRowAlive(row) || isRowLocked(row) || !state.online || !state.sessionValid) return;
    if (row.placed) return;
    row.state = 'clasificando';
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.upload422 = false;
    row.progress = 0;
    renderRow(row);
    if (row.previewState === 'done') {
      enqueueClassifyRow(row);
    } else {
      prepareRow(row);
    }
  }

  async function prepareRow(row) {
    const token = row.token;
    if (!isRowAlive(row, token)) return;
    row.state = 'clasificando';
    row.previewState = 'none';
    row.previewCache = null;
    renderRow(row);
    refreshChrome();
    if (row.ext === 'zip' && window.KWZip && typeof window.KWZip.inspect === 'function') {
      row.previewState = 'parsing';
      renderRow(row);
      const result = await enqueuePreview(async () => {
        if (!isRowAlive(row, token)) return null;
        try {
          return await window.KWZip.inspect(row.file);
        } catch (error) {
          return { ok: false, code: 'unsupported' };
        }
      });
      if (!isRowAlive(row, token)) return;
      if (row.state === 'error') {
        renderRow(row);
        return;
      }
      row.previewState = 'done';
      if (!state.sessionValid) {
        failRow(row, { key: 'ui.row.session_expired' }, {
          kind: 'classify',
          retry: () => retryClassify(row),
        });
        return;
      }
      if (result && result.ok) {
        row.previewCache = {
          entries: Array.isArray(result.entries) ? result.entries.slice() : [],
          totalEntries: Number.isFinite(result.totalEntries) ? result.totalEntries : 0,
        };
      } else if (result && result.ok === false && PREVIEW_ERROR_CODES.has(result.code)) {
        row.previewCache = { error: result.code };
      } else {
        row.previewFallback = true;
        row.previewCache = null;
      }
    } else if (row.ext === 'zip') {
      row.previewFallback = true;
      row.previewState = 'done';
      row.previewCache = null;
    } else {
      row.previewState = 'done';
      row.previewCache = null;
    }
    if (!isRowAlive(row, token)) return;
    if (row.placed || row.state === 'subiendo' || row.state === 'moviendo'
      || row.state === 'guardado' || row.state === 'revisar' || row.state === 'error-mover') {
      renderRow(row);
      return;
    }
    enqueueClassifyRow(row);
  }

  function addFiles(fileList) {
    if (!canAddFiles()) return;
    const files = Array.from(fileList || []).filter((file) => file && typeof file.name === 'string');
    if (!files.length) return;
    const newRows = files.map(createRow);
    state.rows.push(...newRows);
    const fragment = document.createDocumentFragment();
    for (const row of newRows) fragment.appendChild(row.el.li);
    ui.rows.appendChild(fragment);
    for (const row of newRows) renderRow(row);
    refreshChrome();
    for (const row of newRows) {
      prepareRow(row);
    }
  }

  /* ---------- Upload ---------- */

  async function refreshStatusQuietly() {
    try {
      const status = await apiFetch('/api/status', { handle401: false, noOfflineMark: true });
      if (typeof status.free_bytes === 'number') state.freeBytes = status.free_bytes;
      if (typeof status.port === 'number') state.port = status.port;
      if (typeof status.version === 'string') state.version = status.version;
      renderHeader();
      if (state.modal) renderSettingsDynamic();
    } catch (error) {
      /* quiet status refresh never interrupts the UI */
    }
  }

  function uploadRow(row, overwrite) {
    if (!row || row.removed) return Promise.resolve();
    if (!state.online || !state.loggedIn) return Promise.resolve();
    if (row.state === 'subiendo' || row.state === 'moviendo') return Promise.resolve();
    state.activeUploads += 1;
    row.overwrite = Boolean(overwrite);
    row.state = 'subiendo';
    row.progress = 0;
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.upload422 = false;
    row.note = null;
    renderRow(row);
    refreshChrome();
    return new Promise((resolve) => {
      let settled = false;
      let responded = false;
      const xhr = new XMLHttpRequest();
      row.xhr = xhr;
      state.xhrs.add(xhr);
      const finish = () => {
        if (settled) return;
        settled = true;
        row.xhr = null;
        state.xhrs.delete(xhr);
        state.activeUploads = Math.max(0, state.activeUploads - 1);
        renderRow(row);
        renderTray();
        renderDock();
        if (state.modal && state.modal.dialog === ui.settingsDialog) renderSettingsDynamic();
        resolve();
      };
      const target = row.choice.mode === 'explicit' && row.choice.system ? row.choice.system : 'auto';
      const url = `/api/upload?name=${encodeURIComponent(row.name)}&system=${encodeURIComponent(target)}&overwrite=${overwrite ? 1 : 0}`;
      const handleNetworkError = () => {
        failRow(row, { key: 'ui.row.upload_interrupted' }, {
          kind: 'upload',
          retry: () => uploadRow(row, row.overwrite),
        });
        markOfflineMidSession();
        announce(t('ui.live.upload_failed', { file: row.name }));
        renderRow(row);
        refreshChrome();
      };
      xhr.open('PUT', url);
      xhr.setRequestHeader('Accept-Language', state.locale);
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          row.progress = Math.min(1, event.loaded / event.total);
          updateRowProgress(row);
        }
      };
      xhr.onload = () => {
        responded = true;
        const data = parseJson(xhr.responseText) || {};
        handleUploadResponse(row, xhr.status, data, overwrite);
        finish();
      };
      xhr.onerror = () => {
        if (responded) return;
        responded = true;
        if (row.state === 'subiendo') handleNetworkError();
        finish();
      };
      xhr.onabort = () => {
        if (responded) return;
        responded = true;
        if (row.state === 'subiendo') handleNetworkError();
        finish();
      };
      xhr.onloadend = () => {
        if (!responded) {
          responded = true;
          if (row.state === 'subiendo') handleNetworkError();
          finish();
        }
      };
      try {
        xhr.send(row.file);
      } catch (error) {
        if (!responded) {
          responded = true;
          if (row.state === 'subiendo') handleNetworkError();
          finish();
        }
      }
    });
  }

  function handleUploadResponse(row, status, data, overwrite) {
    if (status === 201) {
      applyUpload(row, data);
      return;
    }
    if (status === 422) {
      applyUpload422(row, data);
      return;
    }
    if (status === 409) {
      row.state = 'conflicto';
      row.placed = false;
      row.error = apiErrorDescriptorFromResult(data, 'ui.row.conflict');
      row.errorKind = null;
      row.retry = null;
      row.progress = 0;
      renderRow(row);
      refreshChrome();
      announce(t('ui.live.conflict', { file: row.name, system: uploadTargetLabel(row) }));
      return;
    }
    if (status === 401) {
      handleUnauthorized(true);
      return;
    }
    if (status === 507) {
      if (typeof data.free_bytes === 'number') {
        state.freeBytes = data.free_bytes;
        renderHeader();
      }
      const desc = typeof data.free_bytes === 'number'
        ? { key: 'ui.row.no_space', params: { free: formatBytes(data.free_bytes) } }
        : apiErrorDescriptorFromResult(data, 'ui.row.no_space');
      failRow(row, desc, {
        kind: 'upload',
        retry: () => uploadRow(row, overwrite),
      });
      return;
    }
    if (status === 413) {
      failRow(row, { key: 'ui.row.too_large' }, { kind: 'upload', retry: null });
      announce(t('ui.live.upload_failed', { file: row.name }));
      return;
    }
    const desc = apiErrorDescriptorFromResult(data, 'ui.error.http');
    failRow(row, desc, {
      kind: 'upload',
      retry: status === 429 ? null : () => uploadRow(row, overwrite),
    });
    announce(t('ui.live.upload_failed', { file: row.name }));
  }

  function applyUpload(row, data) {
    const previous = row.decision || {};
    const previousSystem = previous.provisional && previous.system ? previous.system : null;
    const finalSystem = data.system || row.choice.system || previous.system || null;
    const confidence = data.confidence || 'certain';
    const warnings = resultWarningDescriptors(data);
    const warningCodes = (Array.isArray(data.warnings_meta) ? data.warnings_meta : [])
      .map((item) => item && item.code).filter(Boolean);
    if (data.es === false && state.esEnabled && !warnings.some((w) => w.key === 'ui.es.unavailable')) {
      warnings.push({ key: 'ui.es.unavailable' });
    }
    row.decision = {
      system: finalSystem,
      confidence,
      reason: resultReasonDescriptor(data),
      reasonCode: data.reason_code || null,
      reasonParams: data.reason_params || null,
      warnings,
      warningCodes,
      candidates: Array.isArray(data.candidates) ? data.candidates.slice() : (finalSystem ? [finalSystem] : []),
      previewed: false,
      source: 'server',
      needsUpload: false,
      errorCode: data.error_code || null,
      provisional: false,
    };
    row.placed = true;
    row.choice = { mode: 'explicit', system: finalSystem, origin: 'server' };
    row.userChosen = false;
    row.previewCache = null;
    row.previewState = 'done';
    row.previewFallback = false;
    row.previewTooBig = false;
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.progress = 0;
    row.upload422 = false;
    row.movingTo = null;
    row.moveConflict = false;
    row.note = null;
    if (previous.provisional && previousSystem && finalSystem && previousSystem !== finalSystem) {
      row.note = {
        key: 'ui.row.preview_changed',
        params: { system: displayName(finalSystem), preview: displayName(previousSystem) },
      };
    }
    const archiveWarning = warningCodes.some((code) => typeof code === 'string' && code.startsWith('archive.'));
    row.state = confidence === 'ambiguous' || archiveWarning ? 'revisar' : 'guardado';
    renderRow(row);
    afterPlacement(row);
    refreshChrome();
    if (!state.uploading) refreshStatusQuietly();
    announce(t('ui.live.upload_done', {
      file: row.name,
      system: displayName(finalSystem),
    }));
  }

  function applyUpload422(row, data) {
    const reason = apiErrorDescriptorFromResult(data, 'ui.row.missing_system.upload422');
    const warnings = resultWarningDescriptors(data);
    row.decision = {
      system: null,
      confidence: 'unknown',
      reason,
      reasonCode: data.reason_code || null,
      reasonParams: data.reason_params || null,
      warnings,
      warningCodes: (Array.isArray(data.warnings_meta) ? data.warnings_meta : [])
        .map((item) => item && item.code).filter(Boolean),
      candidates: Array.isArray(data.candidates) ? data.candidates.slice() : [],
      previewed: false,
      source: 'server',
      needsUpload: false,
      errorCode: data.error_code || null,
      provisional: false,
    };
    row.choice = { mode: 'explicit', system: null, origin: 'none' };
    row.userChosen = false;
    row.placed = false;
    row.state = 'elige-sistema';
    row.upload422 = true;
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.progress = 0;
    row.note = null;
    renderRow(row);
    refreshChrome();
  }

  function afterPlacement(row) {
    for (const other of linkedRows(row)) {
      if (isRowBusy(other)) continue;
      if (!other.placed && other.state === 'elige-sistema' && !other.userChosen
        && (other.choice.origin === 'none' || other.choice.origin === 'linked')) {
        other.choice = { mode: 'explicit', system: row.decision.system, origin: 'linked' };
        other.userChosen = false;
        other.state = 'listo';
        other.note = null;
        other.upload422 = false;
        other.error = null;
        other.errorKind = null;
        other.retry = null;
        renderRow(other);
      } else if (other.placed) {
        renderRow(other);
      }
    }
  }

  async function moveLinkedCompanions(row, target) {
    if (!row || !row.placed) return;
    for (const other of linkedRows(row)) {
      if (!other || other === row || other.removed) continue;
      if (!other.placed || !other.decision) continue;
      if (other.userChosen) continue;
      if (!['guardado', 'revisar'].includes(other.state)) continue;
      if (isRowBusy(other)) continue;
      if (other.decision.system === target) continue;
      if (!state.online || state.loggingOut) break;
      await moveRow(other, target, {
        pickedByUser: false,
        internal: true,
        propagate: false,
      });
    }
  }

  async function moveRow(row, target, options = {}) {
    if (!row || row.removed || !row.placed) return;
    if (!target || !state.systemById.has(target)) return;
    if (target === row.decision.system) return;
    if (!state.online || state.loggingOut) return;
    const internal = Boolean(options.internal);
    if (internal) {
      if (isRowBusy(row)) return;
    } else if (isRowLocked(row)) {
      return;
    }
    const pickedByUser = options.pickedByUser !== false;
    const propagate = options.propagate !== false && !internal;
    const sourceSystem = row.decision.system;
    state.movingCount += 1;
    row.state = 'moviendo';
    row.movingTo = target;
    row.moveConflict = false;
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.progress = 0;
    row.note = null;
    renderRow(row);
    refreshChrome();
    let failure = null;
    try {
      const data = await apiFetch('/api/move', {
        method: 'POST',
        jsonBody: { name: row.name, from: sourceSystem, to: target },
        handle401: false,
        noOfflineMark: true,
      });
      const finalSystem = data.system || target;
      const warnings = [];
      if (data.es === false && state.esEnabled) warnings.push({ key: 'ui.es.unavailable' });
      row.decision = {
        system: finalSystem,
        confidence: 'certain',
        reason: { key: 'ui.notice.moved', params: { system: displayName(finalSystem) } },
        reasonCode: null,
        reasonParams: null,
        warnings,
        warningCodes: [],
        candidates: [finalSystem],
        previewed: false,
        source: 'server',
        needsUpload: false,
        errorCode: null,
        provisional: false,
      };
      row.choice = {
        mode: 'explicit',
        system: finalSystem,
        origin: pickedByUser ? 'user' : (row.choice.origin || 'server'),
      };
      row.userChosen = pickedByUser && row.choice.origin === 'user';
      row.placed = true;
      row.state = 'guardado';
      row.movingTo = null;
      row.moveConflict = false;
      row.error = null;
      row.errorKind = null;
      row.retry = null;
      row.retryKind = null;
      row.progress = 0;
      row.note = null;
      announce(t('ui.live.moved', { file: row.name, system: displayName(finalSystem) }));
      afterPlacement(row);
      if (propagate) {
        await moveLinkedCompanions(row, finalSystem);
      }
    } catch (error) {
      failure = error;
      if (error && error.status === 401) {
        row.state = 'error-mover';
        row.error = { key: 'ui.row.session_expired' };
        row.errorKind = 'move';
        row.moveConflict = false;
        row.movingTo = target;
        row.retry = () => moveRow(row, target, { pickedByUser });
        row.progress = 0;
      } else if (error && error.status === 409) {
        row.state = 'error-mover';
        row.error = { key: 'ui.row.move_conflict', params: { system: displayName(target) } };
        row.errorKind = 'move';
        row.moveConflict = true;
        row.movingTo = target;
        row.retry = null;
        row.progress = 0;
        announce(t('ui.live.move_failed', { file: row.name, system: displayName(target) }));
      } else {
        row.state = 'error-mover';
        row.error = errorDescriptor(error, 'ui.error.network') || { key: 'ui.error.network' };
        row.errorKind = 'move';
        row.moveConflict = false;
        row.movingTo = target;
        row.retry = () => moveRow(row, target, { pickedByUser });
        row.progress = 0;
        announce(t('ui.live.move_failed', { file: row.name, system: displayName(target) }));
        if (error && error.status === 0) markOfflineMidSession();
      }
    } finally {
      state.movingCount = Math.max(0, state.movingCount - 1);
      if (failure && failure.status === 401) {
        handleUnauthorized(true);
      } else {
        renderRow(row);
        refreshChrome();
      }
    }
  }

  async function runUpload() {
    if (state.uploading || globalLocked() || !state.online) return;
    const ready = state.rows.filter((row) => row.state === 'listo');
    if (!ready.length) return;
    state.uploading = true;
    state.uploadBatch = {
      rows: ready.slice(),
      totalBytes: ready.reduce((sum, row) => sum + (row.size || 0), 0),
      completed: 0,
      completedBytes: 0,
      saved: 0,
      failed: 0,
    };
    announce(t('ui.live.batch_start', { count: ready.length }));
    renderRows();
    renderTray();
    renderDock();
    try {
      for (const row of ready) {
        if (!state.online || !state.sessionValid || !state.rows.includes(row)) break;
        if (row.state !== 'listo') {
          state.uploadBatch.completed += 1;
          continue;
        }
        await uploadRow(row, false);
        const batch = state.uploadBatch;
        if (!batch) break;
        batch.completed += 1;
        batch.completedBytes += row.size || 0;
        if (row.state === 'guardado' || row.state === 'revisar') batch.saved += 1;
        else batch.failed += 1;
        renderDock();
      }
    } finally {
      const result = state.uploadBatch;
      state.uploading = false;
      state.uploadBatch = null;
      state.rows.forEach(renderRow);
      renderTray();
      renderDock();
      if (state.modal && state.modal.dialog === ui.settingsDialog) renderSettingsDynamic();
      if (result) {
        announce(t('ui.live.batch_done', { saved: result.saved, failed: result.failed }));
      }
      if (state.online) refreshStatusQuietly();
    }
  }

  /* ---------- Picker ---------- */

  function pickerAllowAuto(row) {
    if (!isArchiveExt(row.ext) || row.placed) return false;
    if (['guardado', 'revisar', 'moviendo', 'conflicto', 'error-mover'].includes(row.state)) return false;
    const d = row.decision;
    if (d.source === 'archive-error') return false;
    if (d.source === 'entries') {
      if (d.confidence === 'unknown' && !d.system) return false;
      return true;
    }
    if (d.source === 'name') {
      if (d.system) return true;
      if (d.confidence === 'ambiguous' && d.candidates.length > 0) return true;
      return false;
    }
    return false;
  }

  function pickerSuggestions(row) {
    if (!row.decision) return [];
    if (isArchiveExt(row.ext) && row.decision.source !== 'entries' && row.decision.source !== 'server') return [];
    return Array.isArray(row.decision.candidates) ? row.decision.candidates.slice() : [];
  }

  function openPicker(row) {
    if (!row || row.removed) return;
    if (row.state === 'subiendo' || row.state === 'moviendo' || globalLocked()) return;
    const allowAuto = pickerAllowAuto(row);
    let current = null;
    if (allowAuto && row.choice.mode === 'auto') current = 'auto';
    else if (row.choice.mode === 'explicit' && row.choice.system) current = row.choice.system;
    else if (row.placed && row.decision.system) current = row.decision.system;
    const suggestions = pickerSuggestions(row);
    const linked = (row.placed || isArchiveExt(row.ext)) ? [] : linkedRows(row);
    state.picker = {
      row,
      allowAuto,
      current,
      suggestions,
      query: '',
      options: [],
      activeIndex: -1,
      linkedNames: linked.map((item) => item.name),
    };
    ui.pickerContext.textContent = t('ui.picker.context', { file: row.name });
    ui.systemSearch.value = '';
    ui.systemSearch.setAttribute('aria-expanded', 'true');
    if (state.picker.linkedNames.length) {
      ui.pickerLinkedNote.hidden = false;
      ui.pickerLinkedNote.textContent = t('ui.picker.linked_note', {
        files: listFormat(state.picker.linkedNames),
      });
    } else {
      ui.pickerLinkedNote.hidden = true;
      ui.pickerLinkedNote.textContent = '';
    }
    openModal(ui.systemPicker, row.el.plate, {
      onClose: () => {
        ui.systemListbox.replaceChildren();
        for (const extra of ui.systemPicker.querySelectorAll('.picker-more')) extra.remove();
        state.picker = null;
        state.pickerComposing = false;
      },
    });
    renderPickerOptions('', true);
    ui.systemSearch.focus({ preventScroll: true });
  }

  function optionElement(option, index) {
    const el = document.createElement('div');
    el.className = 'option';
    el.id = `sys-opt-${index}`;
    el.setAttribute('role', 'option');
    el.setAttribute('aria-selected', option.selected ? 'true' : 'false');
    el.dataset.value = option.value;
    const main = document.createElement('span');
    main.className = 'option-main';
    const name = document.createElement('span');
    name.className = 'option-name';
    name.textContent = option.name;
    const meta = document.createElement('span');
    meta.className = 'option-meta';
    meta.textContent = option.meta;
    main.append(name, meta);
    el.appendChild(main);
    if (option.suggested) {
      const chip = document.createElement('span');
      chip.className = 'option-chip';
      chip.textContent = t('ui.badge.suggested');
      el.appendChild(chip);
    }
    if (option.selected) {
      const flag = document.createElement('span');
      flag.className = 'option-flag';
      flag.textContent = t('ui.picker.current');
      el.appendChild(flag);
      const checkSpan = document.createElement('span');
      checkSpan.className = 'option-check';
      checkSpan.textContent = '✓';
      checkSpan.setAttribute('aria-hidden', 'true');
      el.appendChild(checkSpan);
    }
    return el;
  }

  function makeGroup(label, options, startIndex) {
    const group = document.createElement('div');
    group.className = 'opt-group';
    group.setAttribute('role', 'group');
    const labelId = `opt-group-${startIndex}`;
    const labelEl = document.createElement('div');
    labelEl.className = 'opt-group-label';
    labelEl.id = labelId;
    labelEl.setAttribute('role', 'presentation');
    labelEl.textContent = label;
    group.setAttribute('aria-labelledby', labelId);
    group.appendChild(labelEl);
    options.forEach((option, offset) => {
      const optionEl = optionElement(option, startIndex + offset);
      group.appendChild(optionEl);
      state.picker.options.push({ id: optionEl.id, value: option.value });
    });
    return group;
  }

  function buildSystemOption(systemId, current, suggestedIds, queryActive) {
    const system = state.systemById.get(systemId);
    const name = system ? (system.name || systemId) : systemId;
    return {
      value: systemId,
      name,
      meta: system ? systemId : '',
      selected: current === systemId,
      suggested: Boolean(queryActive && suggestedIds.has(systemId)),
    };
  }

  function renderPickerOptions(query, preserveCurrent = false) {
    const picker = state.picker;
    if (!picker) return;
    picker.query = query;
    picker.options = [];
    picker.activeIndex = -1;
    const fragment = document.createDocumentFragment();
    const suggestionIds = new Set(picker.suggestions.filter((id) => state.systemById.has(id)));
    const recents = recentSystems().filter((id) => state.systemById.has(id) && !suggestionIds.has(id)).slice(0, 5);
    const extraNotes = [];
    const activeQuery = normalizeSearch(query);
    let optionIndex = 0;

    ui.pickerAutoNote.hidden = !picker.allowAuto;

    if (!activeQuery) {
      if (picker.allowAuto) {
        const autoOption = {
          value: 'auto',
          name: t('ui.picker.automatic'),
          meta: t('ui.picker.automatic_meta'),
          selected: picker.current === 'auto',
          suggested: false,
        };
        const autoEl = optionElement(autoOption, optionIndex);
        state.picker.options.push({ id: autoEl.id, value: 'auto' });
        fragment.appendChild(autoEl);
        optionIndex += 1;
      }
      const shown = new Set();
      const suggestedList = [];
      for (const id of picker.suggestions) {
        if (suggestedList.length >= 5) break;
        if (!state.systemById.has(id) || shown.has(id)) continue;
        shown.add(id);
        suggestedList.push(buildSystemOption(id, picker.current, suggestionIds, false));
      }
      if (suggestedList.length) {
        fragment.appendChild(makeGroup(t('ui.picker.suggested'), suggestedList, optionIndex));
        optionIndex += suggestedList.length;
        if (picker.suggestions.length > suggestedList.length) {
          extraNotes.push(t('ui.picker.candidates_more', { count: picker.suggestions.length }));
        }
      }
      const recentList = [];
      for (const id of recents) {
        if (recentList.length >= 5 || shown.has(id)) continue;
        shown.add(id);
        recentList.push(buildSystemOption(id, picker.current, suggestionIds, false));
      }
      if (recentList.length) {
        fragment.appendChild(makeGroup(t('ui.picker.recent'), recentList, optionIndex));
        optionIndex += recentList.length;
      }
      const allList = [];
      for (const entry of state.searchIndex) {
        if (shown.has(entry.id)) continue;
        shown.add(entry.id);
        allList.push(buildSystemOption(entry.id, picker.current, suggestionIds, false));
      }
      if (allList.length) {
        fragment.appendChild(makeGroup(t('ui.picker.all'), allList, optionIndex));
        optionIndex += allList.length;
      }
      const systemCount = optionIndex - (picker.allowAuto ? 1 : 0);
      ui.resultCount.textContent = systemCount > 0 ? t('ui.picker.count', { count: systemCount }) : t('ui.picker.no_results');
    } else {
      const matches = [];
      for (const entry of state.searchIndex) {
        const rank = matchEntry(entry, activeQuery);
        if (rank <= 0) continue;
        matches.push({
          entry,
          rank,
          suggestedIndex: picker.suggestions.indexOf(entry.id),
          recentIndex: recents.indexOf(entry.id) >= 0
            ? recents.indexOf(entry.id)
            : Number.MAX_SAFE_INTEGER,
        });
      }
      const collator = new Intl.Collator(state.locale, { sensitivity: 'base' });
      matches.sort((a, b) => {
        if (b.rank !== a.rank) return b.rank - a.rank;
        const aSuggested = a.suggestedIndex >= 0 ? a.suggestedIndex : Number.MAX_SAFE_INTEGER;
        const bSuggested = b.suggestedIndex >= 0 ? b.suggestedIndex : Number.MAX_SAFE_INTEGER;
        if (aSuggested !== bSuggested) return aSuggested - bSuggested;
        if (a.recentIndex !== b.recentIndex) return a.recentIndex - b.recentIndex;
        return collator.compare(a.entry.name, b.entry.name);
      });
      const resultOptions = matches.map((match) => buildSystemOption(
        match.entry.id,
        picker.current,
        suggestionIds,
        true
      ));
      if (resultOptions.length) {
        fragment.appendChild(makeGroup(t('ui.picker.results'), resultOptions, 0));
        optionIndex = resultOptions.length;
      }
      ui.resultCount.textContent = resultOptions.length
        ? t('ui.picker.count', { count: resultOptions.length })
        : t('ui.picker.no_results');
    }

    ui.systemListbox.replaceChildren(fragment);
    for (const node of ui.systemPicker.querySelectorAll('.picker-more')) node.remove();
    for (const note of extraNotes) {
      const more = document.createElement('p');
      more.className = 'hint picker-more';
      more.textContent = note;
      ui.systemPicker.querySelector('.picker-scroll').insertBefore(more, ui.systemListbox);
    }

    const isEmpty = state.picker.options.length === 0;
    ui.pickerEmpty.hidden = !isEmpty;
    ui.systemListbox.hidden = isEmpty;
    if (isEmpty) {
      ui.pickerEmptyTitle.textContent = t('ui.picker.empty_title', { q: query.trim() });
      ui.systemSearch.removeAttribute('aria-activedescendant');
      state.picker.activeIndex = -1;
    } else {
      const currentIndex = preserveCurrent
        ? state.picker.options.findIndex((option) => option.value === picker.current)
        : -1;
      const start = currentIndex >= 0 ? currentIndex : 0;
      setActivePickerIndex(start, false);
    }
  }

  function setActivePickerIndex(index, scroll = true) {
    const picker = state.picker;
    if (!picker) return;
    const options = picker.options;
    if (!options.length) {
      picker.activeIndex = -1;
      ui.systemSearch.removeAttribute('aria-activedescendant');
      return;
    }
    const clamped = Math.min(options.length - 1, Math.max(0, index));
    if (picker.activeIndex >= 0 && options[picker.activeIndex]) {
      const previous = document.getElementById(options[picker.activeIndex].id);
      if (previous) previous.classList.remove('is-active');
    }
    picker.activeIndex = clamped;
    const current = options[clamped];
    const element = document.getElementById(current.id);
    if (element) {
      element.classList.add('is-active');
      if (scroll && typeof element.scrollIntoView === 'function') {
        element.scrollIntoView({ block: 'nearest' });
      }
    }
    ui.systemSearch.setAttribute('aria-activedescendant', current.id);
  }

  function selectPickerValue(value) {
    const picker = state.picker;
    if (!picker) return;
    const row = picker.row;
    closeModal();
    applySystemSelection(row, value);
  }

  function selectPickerActive() {
    const picker = state.picker;
    if (!picker || picker.activeIndex < 0) return;
    const option = picker.options[picker.activeIndex];
    if (option) selectPickerValue(option.value);
  }

  function applySystemSelection(row, value) {
    if (!row || row.removed) return;
    if (value === 'auto') {
      if (!isArchiveExt(row.ext)) return;
      row.choice = { mode: 'auto', system: null, origin: 'none' };
      row.userChosen = false;
      row.upload422 = false;
      row.note = null;
      row.error = null;
      row.errorKind = null;
      row.retry = null;
      row.retryKind = null;
      row.state = 'listo';
      renderRow(row);
      refreshChrome();
      announce(t('ui.live.selected', { system: t('ui.system.auto') }));
      return;
    }
    if (!state.systemById.has(value)) return;
    recordRecent(value);
    row.userChosen = true;
    if (row.placed) {
      if (value === row.decision.system) return;
      moveRow(row, value, { pickedByUser: true });
      return;
    }
    if (row.state === 'conflicto') {
      row.choice = { mode: 'explicit', system: value, origin: 'user' };
      row.state = 'listo';
      row.placed = false;
      row.error = null;
      row.errorKind = null;
      row.retry = null;
      row.retryKind = null;
      row.note = null;
      row.upload422 = false;
      rememberChoice(row, value);
      renderRow(row);
      refreshChrome();
      announce(t('ui.live.selected', { system: displayName(value) }));
      return;
    }
    if (row.state === 'error-mover') {
      if (value === row.decision.system) return;
      row.choice = { mode: 'explicit', system: value, origin: 'user' };
      moveRow(row, value, { pickedByUser: true });
      return;
    }
    row.choice = { mode: 'explicit', system: value, origin: 'user' };
    row.userChosen = true;
    row.state = 'listo';
    row.placed = false;
    row.error = null;
    row.errorKind = null;
    row.retry = null;
    row.retryKind = null;
    row.note = null;
    row.upload422 = false;
    rememberChoice(row, value);
    let propagated = 0;
    if (!isArchiveExt(row.ext)) {
      for (const other of linkedRows(row)) {
        if (isRowBusy(other) || other.userChosen || other.placed) continue;
        if (['conflicto', 'error', 'omitido', 'error-mover'].includes(other.state)) continue;
        if (other.choice && other.choice.origin === 'user') continue;
        other.choice = { mode: 'explicit', system: value, origin: 'linked' };
        other.userChosen = false;
        other.state = 'listo';
        other.error = null;
        other.errorKind = null;
        other.retry = null;
        other.note = null;
        other.upload422 = false;
        propagated += 1;
        renderRow(other);
      }
    }
    renderRow(row);
    refreshChrome();
    if (propagated > 0) {
      announce(t('ui.live.system_applied', { file: row.name, count: propagated }));
    } else {
      announce(t('ui.live.selected', { system: displayName(value) }));
    }
  }

  function pickerKeydown(event) {
    if (!state.picker) return;
    if (event.isComposing || event.keyCode === 229 || state.pickerComposing) return;
    const key = event.key;
    const options = state.picker.options;
    if (key === 'ArrowDown') {
      event.preventDefault();
      if (!options.length) return;
      setActivePickerIndex(state.picker.activeIndex < 0 ? 0 : state.picker.activeIndex + 1);
    } else if (key === 'ArrowUp') {
      event.preventDefault();
      if (!options.length) return;
      setActivePickerIndex(state.picker.activeIndex <= 0 ? 0 : state.picker.activeIndex - 1);
    } else if (key === 'Home') {
      event.preventDefault();
      if (options.length) setActivePickerIndex(0);
    } else if (key === 'End') {
      event.preventDefault();
      if (options.length) setActivePickerIndex(options.length - 1);
    } else if (key === 'PageDown') {
      event.preventDefault();
      if (options.length) setActivePickerIndex(Math.min(options.length - 1, Math.max(0, state.picker.activeIndex) + 6));
    } else if (key === 'PageUp') {
      event.preventDefault();
      if (options.length) setActivePickerIndex(Math.max(0, Math.max(0, state.picker.activeIndex) - 6));
    } else if (key === 'Enter') {
      event.preventDefault();
      if (state.picker.activeIndex >= 0) selectPickerActive();
    } else if (key === 'Escape') {
      event.preventDefault();
      closeModal();
    }
  }

  function resetPickerSearch() {
    if (!state.picker) return;
    ui.systemSearch.value = '';
    state.picker.query = '';
    renderPickerOptions('', true);
    try {
      ui.systemSearch.focus();
    } catch (error) {
      /* ignore */
    }
  }

  /* ---------- Settings ---------- */

  function openSettings() {
    if (state.currentView !== 'app' || !state.online || state.loggingOut) return;
    state.pinPending = null;
    state.settingsStatus = null;
    state.settingsError = null;
    state.pinStatus = null;
    state.refreshStatus = null;
    state.logoutStatus = null;
    state.pinSaving = false;
    state.savingLanguage = false;
    renderSettingsDynamic();
    openModal(ui.settingsDialog, ui.openSettings, {
      onClose: () => {
        if (state.pinPending !== null) {
          state.pinPending = null;
          ui.pinToggle.checked = Boolean(state.config.pin_enabled);
          ui.pinConfirm.hidden = true;
        }
      },
    });
    try {
      ui.settingsClose.focus({ preventScroll: true });
    } catch (error) {
      ui.settingsClose.focus();
    }
  }

  function renderSettingsDynamic() {
    for (const input of document.querySelectorAll('input[name="browser-lang"]')) {
      input.checked = input.value === state.locale;
    }
    for (const input of document.querySelectorAll('input[name="console-lang"]')) {
      input.checked = input.value === state.config.language;
      input.disabled = state.savingLanguage || !state.online || state.loggingOut;
    }
    updateThemeCards();

    const busy = anyBusy();
    ui.pinToggle.checked = Boolean(state.config.pin_enabled);
    ui.pinToggle.disabled = state.pinSaving || busy || !state.online || state.loggingOut;
    ui.pinHelp.textContent = t(state.config.pin_enabled ? 'ui.settings.pin_on_help' : 'ui.settings.pin_off_help');
    ui.pinOffWarning.hidden = Boolean(state.config.pin_enabled);
    ui.pinNextNote.hidden = Boolean(state.config.pin_enabled) === Boolean(state.currentPinEnabled);
    ui.pinBusyHint.hidden = !(busy && state.online);
    if (state.pinPending === null) {
      ui.pinConfirm.hidden = true;
      ui.pinConfirmText.textContent = '';
      ui.pinConfirmYes.textContent = '';
    } else {
      const enabling = Boolean(state.pinPending);
      ui.pinConfirm.hidden = false;
      ui.pinConfirmText.textContent = t(enabling ? 'ui.settings.pin_enable_warn' : 'ui.settings.pin_disable_warn');
      ui.pinConfirmYes.textContent = t(enabling ? 'ui.settings.pin_enable_confirm' : 'ui.settings.pin_disable_confirm');
      ui.pinConfirmYes.disabled = state.pinSaving;
      ui.pinConfirmNo.disabled = state.pinSaving;
    }
    renderDesc(ui.pinStatus, state.pinStatus);

    ui.serverPort.textContent = state.port === null || state.port === undefined ? '—' : String(state.port);
    ui.serverVersion.textContent = state.version
      ? t('ui.settings.version', { version: state.version })
      : '';
    const refreshDisabled = state.refreshing || busy || !state.online || state.loggingOut;
    ui.refreshList.disabled = refreshDisabled;
    ui.refreshList.textContent = state.refreshing ? t('ui.settings.refreshing') : t('ui.settings.refresh');
    ui.refreshBusyHint.hidden = !(busy && state.online);
    renderDesc(ui.refreshStatus, state.refreshStatus);

    const sessionVisible = Boolean(state.currentPinEnabled && state.loggedIn);
    ui.settingsSession.hidden = !sessionVisible;
    const logoutDisabled = state.loggingOut || busy || !state.online;
    ui.logout.disabled = logoutDisabled;
    ui.logoutBusyHint.hidden = !(busy && state.online);
    renderDesc(ui.logoutStatus, state.logoutStatus);

    renderDesc(ui.settingsStatus, state.settingsStatus);
    renderDesc(ui.settingsError, state.settingsError);
    renderDesc(ui.themeStatus, state.themeDialogStatus);
    ui.themeDialogDone.disabled = false;
    ui.settingsDone.disabled = false;
  }

  function themeDialogOpen() {
    return Boolean(state.modal && state.modal.dialog === ui.themeDialog);
  }

  function openThemeDialog() {
    state.themeDialogStatus = null;
    renderSettingsDynamic();
    updateThemeCards();
    openModal(ui.themeDialog, ui.offlineTheme, {
      onClose: () => {
        state.themeDialogStatus = null;
        renderDesc(ui.themeStatus, null);
      },
    });
    try {
      ui.themeDialogClose.focus({ preventScroll: true });
    } catch (error) {
      ui.themeDialogClose.focus();
    }
  }

  function onPinToggleChange() {
    if (ui.pinToggle.disabled) {
      ui.pinToggle.checked = Boolean(state.config.pin_enabled);
      return;
    }
    const desired = ui.pinToggle.checked;
    if (desired === Boolean(state.config.pin_enabled)) {
      state.pinPending = null;
      renderSettingsDynamic();
      return;
    }
    state.pinPending = desired;
    state.pinStatus = null;
    state.settingsError = null;
    renderSettingsDynamic();
    try {
      ui.pinConfirmYes.focus({ preventScroll: true });
    } catch (error) {
      /* ignore */
    }
  }

  function cancelPinChange() {
    if (state.pinSaving) return;
    state.pinPending = null;
    ui.pinToggle.checked = Boolean(state.config.pin_enabled);
    renderSettingsDynamic();
  }

  async function confirmPinChange() {
    if (state.pinPending === null || state.pinSaving) return;
    if (anyBusy() || !state.online || state.loggingOut) return;
    const desired = Boolean(state.pinPending);
    state.pinSaving = true;
    state.pinStatus = null;
    state.settingsError = null;
    renderSettingsDynamic();
    try {
      const data = await apiFetch('/api/config', {
        method: 'POST',
        jsonBody: { pin_enabled: desired },
      });
      if (data && data.config) mergeConfig(data.config);
      state.pinSaving = false;
      state.pinPending = null;
      state.config.pin_enabled = data && data.config
        ? Boolean(data.config.pin_enabled)
        : desired;
      state.pinStatus = {
        key: state.config.pin_enabled ? 'ui.settings.pin_enabled' : 'ui.settings.pin_disabled',
      };
      ui.pinToggle.checked = state.config.pin_enabled;
      announce(t(state.pinStatus.key));
      renderSettingsDynamic();
      refreshChrome();
    } catch (error) {
      state.pinSaving = false;
      state.pinPending = null;
      ui.pinToggle.checked = Boolean(state.config.pin_enabled);
      state.settingsError = errorDescriptor(error, 'ui.settings.save_error');
      renderSettingsDynamic();
    }
  }

  async function refreshList() {
    if (state.refreshing || anyBusy() || !state.online || state.loggingOut) return;
    state.refreshing = true;
    state.refreshStatus = null;
    renderSettingsDynamic();
    try {
      await apiFetch('/api/refresh', {
        method: 'POST',
        jsonBody: {},
      });
      state.refreshStatus = { key: 'ui.settings.refresh_done' };
      state.refreshing = false;
      renderSettingsDynamic();
      announce(t('ui.settings.refresh_done'));
    } catch (error) {
      state.refreshing = false;
      state.refreshStatus = errorDescriptor(error, 'ui.settings.refresh_busy');
      renderSettingsDynamic();
      refreshChrome();
    }
  }

  /* ---------- Rendering orchestration ---------- */

  function renderOfflineDynamic() {
    ui.offlineRetry.disabled = state.offlineRetrying;
    ui.offlineRetry.textContent = state.offlineRetrying ? t('ui.offline.retrying') : t('ui.offline.retry');
    ui.offlineWifi.hidden = navigator.onLine !== false;
    renderDesc(ui.offlineStatus, state.offlineStatus);
    updateThemeButton();
  }

  function renderPickerLocale() {
    if (!state.picker) return;
    ui.pickerContext.textContent = t('ui.picker.context', { file: state.picker.row.name });
    if (state.picker.linkedNames.length) {
      ui.pickerLinkedNote.textContent = t('ui.picker.linked_note', {
        files: listFormat(state.picker.linkedNames),
      });
    }
    renderPickerOptions(state.picker.query);
  }

  function renderAllDynamic() {
    updateThemeCards();
    updateThemeButton();
    updateLangButtons();
    renderHeader();
    renderNotice();
    renderTray();
    renderRows();
    renderDock();
    renderSettingsDynamic();
    renderOfflineDynamic();
    renderLoginError();
    updatePinSubmitState();
    if (state.picker) renderPickerLocale();
  }

  function renderAll() {
    applyStaticI18n();
    updateThemeCards();
    updateBayTitle();
    renderAllDynamic();
  }

  /* ---------- Event wiring ---------- */

  function filesFromDrop(transfer) {
    if (!transfer) return [];
    if (!transfer.items) return Array.from(transfer.files || []);
    const files = [];
    for (const item of transfer.items) {
      if (item.kind !== 'file') continue;
      const entry = item.webkitGetAsEntry ? item.webkitGetAsEntry() : null;
      if (entry && entry.isDirectory) continue;
      const file = item.getAsFile();
      if (file) files.push(file);
    }
    return files;
  }

  function wireEvents() {
    wireDialog(ui.systemPicker);
    wireDialog(ui.settingsDialog);
    wireDialog(ui.themeDialog);

    ui.login.addEventListener('submit', submitLoginEvent);
    ui.pin.addEventListener('input', handlePinInput);
    ui.pin.addEventListener('compositionstart', () => {
      state.loginComposing = true;
    });
    ui.pin.addEventListener('compositionend', () => {
      state.loginComposing = false;
      handlePinInput();
    });

    ui.chooseFiles.addEventListener('click', (event) => {
      event.stopPropagation();
      if (!canAddFiles()) return;
      ui.fileInput.click();
    });
    ui.bay.addEventListener('click', (event) => {
      if (event.target && event.target.closest && event.target.closest('#choose-files')) return;
      if (event.target === ui.fileInput) return;
      if (!canAddFiles()) return;
      ui.fileInput.click();
    });
    ui.fileInput.addEventListener('change', () => {
      if (canAddFiles()) addFiles(Array.from(ui.fileInput.files || []));
      ui.fileInput.value = '';
    });

    let dragDepth = 0;
    const isFileDrag = (event) => Boolean(
      event.dataTransfer && Array.from(event.dataTransfer.types || []).includes('Files')
    );
    ui.bay.addEventListener('dragenter', (event) => {
      if (!isFileDrag(event)) return;
      if (!canAddFiles()) return;
      event.preventDefault();
      dragDepth += 1;
      ui.bay.classList.add('is-dragging');
      updateBayTitle();
    });
    ui.bay.addEventListener('dragover', (event) => {
      if (!isFileDrag(event)) return;
      if (!canAddFiles()) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
    });
    ui.bay.addEventListener('dragleave', (event) => {
      if (!isFileDrag(event)) return;
      event.preventDefault();
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) {
        ui.bay.classList.remove('is-dragging');
        updateBayTitle();
      }
    });
    ui.bay.addEventListener('drop', (event) => {
      event.preventDefault();
      dragDepth = 0;
      ui.bay.classList.remove('is-dragging');
      updateBayTitle();
      if (!canAddFiles()) return;
      addFiles(filesFromDrop(event.dataTransfer));
    });
    window.addEventListener('dragover', (event) => {
      if (isFileDrag(event)) event.preventDefault();
    });
    window.addEventListener('drop', (event) => {
      event.preventDefault();
    });

    ui.clearTray.addEventListener('click', clearTray);
    ui.upload.addEventListener('click', runUpload);
    ui.openSettings.addEventListener('click', openSettings);
    ui.connectionBanner.querySelector('#banner-retry').addEventListener('click', retryConnection);
    ui.offlineRetry.addEventListener('click', retryBoot);
    ui.offlineTheme.addEventListener('click', openThemeDialog);

    ui.pickerClose.addEventListener('click', () => closeModal());
    ui.systemSearch.addEventListener('input', () => {
      if (state.pickerComposing || !state.picker) return;
      renderPickerOptions(ui.systemSearch.value, false);
    });
    ui.systemSearch.addEventListener('compositionstart', () => {
      state.pickerComposing = true;
    });
    ui.systemSearch.addEventListener('compositionend', () => {
      state.pickerComposing = false;
      if (state.picker) renderPickerOptions(ui.systemSearch.value, false);
    });
    ui.systemSearch.addEventListener('keydown', pickerKeydown);
    ui.searchClear.addEventListener('click', resetPickerSearch);
    ui.searchReset.addEventListener('click', resetPickerSearch);
    ui.showAll.addEventListener('click', resetPickerSearch);
    ui.systemListbox.addEventListener('click', (event) => {
      let target = event.target;
      while (target && target !== ui.systemListbox && target.getAttribute && target.getAttribute('role') !== 'option') {
        target = target.parentElement;
      }
      if (target && target !== ui.systemListbox && target.getAttribute('role') === 'option') {
        const value = target.dataset.value;
        if (value !== undefined) selectPickerValue(value);
      }
    });

    ui.settingsClose.addEventListener('click', () => closeModal());
    ui.settingsDone.addEventListener('click', () => closeModal());
    ui.themeDialogClose.addEventListener('click', () => closeModal());
    ui.themeDialogDone.addEventListener('click', () => closeModal());
    ui.pinToggle.addEventListener('change', onPinToggleChange);
    ui.pinConfirmYes.addEventListener('click', confirmPinChange);
    ui.pinConfirmNo.addEventListener('click', cancelPinChange);
    ui.refreshList.addEventListener('click', refreshList);
    ui.logout.addEventListener('click', logout);

    for (const button of document.querySelectorAll('[data-lang-choice]')) {
      button.addEventListener('click', () => {
        setLocale(button.getAttribute('data-lang-choice'), { persist: true, announceIt: true });
      });
    }
    for (const input of document.querySelectorAll('input[name="browser-lang"]')) {
      input.addEventListener('change', () => {
        if (input.checked) setLocale(input.value, { persist: true, announceIt: true });
      });
    }
    for (const input of document.querySelectorAll('input[name="console-lang"]')) {
      input.addEventListener('change', () => {
        if (input.checked) setConsoleLanguage(input.value);
      });
    }
    for (const input of document.querySelectorAll('input[name="settings-theme"]')) {
      input.addEventListener('change', () => {
        if (input.checked) setTheme(input.value, { source: 'settings' });
      });
    }
    for (const input of document.querySelectorAll('input[name="theme-choice"]')) {
      input.addEventListener('change', () => {
        if (input.checked) setTheme(input.value, { source: 'theme-dialog' });
      });
    }
  }

  function init() {
    wireEvents();
    try {
      if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
    } catch (error) {
      /* ignore */
    }
    state.finePointer = !window.matchMedia || window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    try {
      if (window.matchMedia) {
        const query = window.matchMedia('(hover: hover) and (pointer: fine)');
        const onChange = () => {
          state.finePointer = query.matches;
          updateBayTitle();
        };
        if (typeof query.addEventListener === 'function') query.addEventListener('change', onChange);
        else if (typeof query.addListener === 'function') query.addListener(onChange);
      }
    } catch (error) {
      /* capability detection is best-effort */
    }
    purgeLegacyChoiceKeys();
    state.config.language = normalizeLocale(state.config.language) || 'es';
    renderAll();
    boot();
  }

  init();
})();
