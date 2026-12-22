/* KNULLI WebDrop front end: one table of files, one select per row.
   No frameworks, no inline code: everything is built with DOM nodes and textContent. */
(() => {
  'use strict';

  const LINKED_EXTENSIONS = new Set(['cue', 'bin', 'img', 'ccd', 'sub', 'gdi', 'raw', 'm3u', 'iso']);
  const ES_DOWN = 'EmulationStation no respondió: el juego aparecerá tras un rescaneo.';
  const NETWORK_ERROR = 'No se pudo conectar con la consola.';
  // The server caps /api/classify at 500 names and 64 KiB of JSON; stay well inside both.
  const CLASSIFY_MAX_NAMES = 100;
  const CLASSIFY_MAX_BYTES = 48 * 1024;
  const encoder = new TextEncoder();
  const EMPTY_CLASSIFY_BYTES = encoder.encode(JSON.stringify({ names: [] })).length;
  const UNITS = ['B', 'KB', 'MB', 'GB', 'TB'];
  const STATE_TEXT = {
    clasificando: 'Clasificando…',
    listo: 'Listo para subir',
    'elige-sistema': 'Elige un sistema',
    subiendo: 'Subiendo',
    guardado: 'Guardado',
    revisar: 'Guardado; revisa el sistema',
    conflicto: 'Conflicto',
    error: 'Error',
    omitido: 'Omitido',
  };

  const ui = {
    app: document.getElementById('app'),
    login: document.getElementById('login'),
    loginStatus: document.getElementById('loginStatus'),
    token: document.getElementById('token'),
    free: document.getElementById('free'),
    refresh: document.getElementById('refresh'),
    logout: document.getElementById('logout'),
    drop: document.getElementById('drop'),
    picker: document.getElementById('picker'),
    upload: document.getElementById('upload'),
    clear: document.getElementById('clear'),
    rows: document.getElementById('rows'),
    notice: null,
  };

  const state = {
    systems: [],
    rows: [],
    loggedIn: false,
    uploading: false,
    activeUploads: 0,
    esEnabled: true,
  };

  // Hidden <select> that holds every system; each row clones its "Todos" group.
  let catalog = null;

  /* ---------- small helpers ---------- */

  class ApiError extends Error {
    constructor(status, message) {
      super(message);
      this.status = status;
    }
  }

  function parseJson(text) {
    try {
      return JSON.parse(text);
    } catch {
      return null;
    }
  }

  function jsonPost(payload) {
    return {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    };
  }

  function formatBytes(bytes) {
    let value = Number(bytes) || 0;
    let unit = 0;
    while (value >= 1024 && unit < UNITS.length - 1) {
      value /= 1024;
      unit += 1;
    }
    const text = unit === 0 ? String(Math.round(value)) : value.toFixed(1).replace('.', ',');
    return `${text} ${UNITS[unit]}`;
  }

  function extension(name) {
    const dot = name.lastIndexOf('.');
    return dot > 0 && dot < name.length - 1 ? name.slice(dot + 1).toLowerCase() : '';
  }

  function baseName(name) {
    const dot = name.lastIndexOf('.');
    return (dot > 0 ? name.slice(0, dot) : name).toLowerCase();
  }

  function displayName(id) {
    const system = state.systems.find((item) => item.id === id);
    return system ? system.name : id;
  }

  function makeCell(label, text) {
    const cell = document.createElement('td');
    cell.dataset.label = label;
    if (text !== undefined) cell.textContent = text;
    return cell;
  }

  function makeLine(text, className) {
    const line = document.createElement('div');
    line.className = className;
    line.textContent = text;
    return line;
  }

  function makeOption(value, text) {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = text;
    return option;
  }

  function makeGroup(label, ids) {
    const group = document.createElement('optgroup');
    group.label = label;
    for (const id of ids) group.appendChild(makeOption(id, displayName(id)));
    return group;
  }

  function makeButton(label, onClick) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', onClick);
    return button;
  }

  /* ---------- server calls ---------- */

  async function api(path, options) {
    let response;
    try {
      response = await fetch(path, options);
    } catch {
      // fetch itself rejected: the console is unreachable, not an HTTP error.
      throw new ApiError(0, NETWORK_ERROR);
    }
    const data = parseJson(await response.text());
    if (response.status === 401) {
      showLogin();
      throw new ApiError(401, 'No autorizado.');
    }
    if (!response.ok) {
      throw new ApiError(response.status, (data && data.error) || `Error ${response.status}.`);
    }
    return data;
  }

  async function start() {
    try {
      const status = await api('/api/status');
      const data = await api('/api/systems');
      state.systems = data.systems || [];
      state.esEnabled = status.es_enabled !== false;
      catalog.replaceChildren(makeGroup('Todos', state.systems.map((system) => system.id)));
      ui.free.textContent = `${formatBytes(status.free_bytes)} libres`;
      showApp();
    } catch (error) {
      if (error.status !== 401) setNotice(error.message, 'bad');
    }
  }

  async function submitLogin(event) {
    event.preventDefault();
    ui.loginStatus.textContent = '';
    const body = new URLSearchParams({ token: ui.token.value }).toString();
    try {
      await api('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body,
      });
      ui.token.value = '';
      await start();
    } catch (error) {
      if (error.status !== 401) ui.loginStatus.textContent = error.message;
    }
  }

  async function logout() {
    try {
      await api('/api/logout', { method: 'POST' });
    } catch {
      // The local session ends anyway: show the login form.
    }
    showLogin();
  }

  async function refreshList() {
    setNotice('');
    try {
      await api('/api/refresh', { method: 'POST' });
      setNotice('Lista actualizada', 'ok');
    } catch (error) {
      if (error.status !== 401) setNotice(error.message, 'bad');
    }
  }

  // Splits rows into /api/classify chunks: at most 100 names and 48 KiB of JSON body each.
  function classifyChunks(rows) {
    const chunks = [];
    let current = [];
    let bytes = EMPTY_CLASSIFY_BYTES;
    for (const row of rows) {
      const item = encoder.encode(JSON.stringify(row.name)).length;
      const tooMany = current.length >= CLASSIFY_MAX_NAMES;
      const tooBig = bytes + 1 + item > CLASSIFY_MAX_BYTES;
      if (current.length > 0 && (tooMany || tooBig)) {
        chunks.push(current);
        current = [];
        bytes = EMPTY_CLASSIFY_BYTES;
      }
      bytes += item + (current.length > 0 ? 1 : 0);
      current.push(row);
    }
    if (current.length > 0) chunks.push(current);
    return chunks;
  }

  async function classify(rows) {
    for (const row of rows) {
      row.state = 'clasificando';
      renderRow(row);
    }
    updateUploadButton();
    try {
      let failed = null;
      for (const chunk of classifyChunks(rows)) {
        if (failed) {
          // A 401 ended the session: the remaining chunks cannot be sent.
          for (const row of chunk) fail(row, failed.message, () => classify([row]));
        } else {
          try {
            const data = await api('/api/classify', jsonPost({ names: chunk.map((row) => row.name) }));
            const results = (data && data.results) || [];
            chunk.forEach((row, index) => applyResult(row, results[index]));
          } catch (error) {
            for (const row of chunk) fail(row, error.message, () => classify([row]));
            if (error.status === 401) failed = error;
          }
        }
        chunk.forEach(renderRow);
      }
    } finally {
      rows.forEach(renderRow);
      updateUploadButton();
    }
  }

  async function moveRow(row, system) {
    row.moving = true;
    row.movingTo = system;
    renderRow(row);
    let moved = false;
    try {
      const data = await api('/api/move', jsonPost({ name: row.name, from: row.system, to: system }));
      row.system = data.system || system;
      row.confidence = 'certain';
      row.candidates = [row.system];
      row.reason = `Movido a ${displayName(row.system)}.`;
      row.warnings = data.es === false && state.esEnabled ? [ES_DOWN] : [];
      row.note = '';
      if (row.state === 'revisar') row.state = 'guardado';
      moved = true;
    } catch (error) {
      // row.system still holds the old system, so the select goes back to it.
      if (error.status !== 401) row.reason = error.message;
    } finally {
      row.moving = false;
      row.movingTo = '';
    }
    renderRow(row);
    if (moved) afterPlacement(row);
    updateUploadButton();
  }

  function uploadRow(row, overwrite) {
    state.activeUploads += 1;
    return new Promise((resolve) => {
      let settled = false;
      const finish = () => {
        if (settled) return;
        settled = true;
        state.activeUploads -= 1;
        updateUploadButton();
        resolve();
      };
      const retry = () => uploadRow(row, overwrite);
      const target = row.auto ? 'auto' : (row.system || 'auto');
      const url = `/api/upload?name=${encodeURIComponent(row.name)}`
        + `&system=${encodeURIComponent(target)}`
        + `&overwrite=${overwrite ? 1 : 0}`;
      const xhr = new XMLHttpRequest();
      row.state = 'subiendo';
      row.progress = 0;
      renderRow(row);
      updateUploadButton();
      xhr.open('PUT', url);
      xhr.upload.onprogress = (event) => {
        if (event.total > 0) {
          row.progress = event.loaded / event.total;
          showProgress(row);
        }
      };
      xhr.onload = () => finishUpload(row, xhr.status, parseJson(xhr.responseText), retry);
      // A request that fails or is aborted never reaches onload: no row may stay stuck in "subiendo".
      xhr.onloadend = () => {
        if (row.state === 'subiendo') {
          fail(row, NETWORK_ERROR, retry);
          renderRow(row);
          updateUploadButton();
        }
        finish();
      };
      try {
        xhr.send(row.file);
      } catch {
        if (row.state === 'subiendo') {
          fail(row, NETWORK_ERROR, retry);
          renderRow(row);
          updateUploadButton();
        }
        finish();
      }
    });
  }

  function finishUpload(row, status, data, retry) {
    const body = data || {};
    if (status === 401) {
      showLogin();
      fail(row, 'No autorizado.', retry);
    } else if (status === 201) {
      applyUpload(row, body);
    } else if (status === 422) {
      row.state = 'elige-sistema';
      row.system = '';
      row.auto = false;
      row.candidates = body.candidates || row.candidates;
      row.reason = body.error || '';
    } else if (status === 409) {
      row.state = 'conflicto';
      row.reason = body.error || '';
    } else {
      fail(row, body.error || `Error ${status}.`, retry);
    }
    renderRow(row);
    updateUploadButton();
  }

  async function runQueue() {
    if (state.uploading || state.activeUploads > 0) return;
    state.uploading = true;
    updateUploadButton();
    try {
      // Every upload ends in a state other than "listo", so the queue always drains.
      while (state.loggedIn) {
        const row = state.rows.find((item) => item.state === 'listo');
        if (!row) break;
        await uploadRow(row, false);
      }
    } finally {
      state.uploading = false;
      updateUploadButton();
    }
  }

  /* ---------- rows ---------- */

  function addFiles(fileList) {
    const files = Array.from(fileList || []);
    if (files.length === 0) return;
    const newRows = files.map(createRow);
    state.rows.push(...newRows);
    for (const row of newRows) ui.rows.appendChild(row.tr);
    updateUploadButton();
    classify(newRows);
  }

  function createRow(file) {
    const row = {
      file,
      name: file.name,
      ext: extension(file.name),
      system: '',
      auto: false,
      candidates: [],
      reason: '',
      warnings: [],
      confidence: '',
      note: '',
      state: 'clasificando',
      progress: 0,
      placed: false,
      userChosen: false,
      moving: false,
      movingTo: '',
      tr: document.createElement('tr'),
      select: document.createElement('select'),
      statusCell: makeCell('Estado'),
      stateLine: null,
      bar: null,
      retry: null,
    };
    const systemCell = makeCell('Sistema');
    systemCell.appendChild(row.select);
    row.select.addEventListener('change', () => onSystemPicked(row));
    row.tr.appendChild(makeCell('Archivo', row.name));
    row.tr.appendChild(makeCell('Tamaño', formatBytes(file.size)));
    row.tr.appendChild(systemCell);
    row.tr.appendChild(row.statusCell);
    renderRow(row);
    return row;
  }

  function applyResult(row, result) {
    if (!result) {
      fail(row, 'El servidor no devolvió un resultado.', () => classify([row]));
      return;
    }
    row.candidates = result.candidates || [];
    row.reason = result.reason || '';
    row.warnings = result.warnings || [];
    row.confidence = result.confidence || '';
    if (row.userChosen) {
      // The user picked a system while the classification was in flight: keep it.
      row.auto = false;
      row.state = row.system ? 'listo' : 'elige-sistema';
      if (row.system) rememberChoice(row, row.system);
      return;
    }
    row.system = result.system || '';
    row.auto = Boolean(result.inspect);
    const remembered = rememberedChoice(row.ext);
    if (remembered && (!row.system || row.confidence === 'ambiguous')) {
      row.system = remembered;
      row.auto = false;
      row.note = 'Tu elección anterior';
    }
    row.state = row.system || row.auto ? 'listo' : 'elige-sistema';
  }

  function applyUpload(row, data) {
    row.placed = true;
    row.system = data.system || row.system;
    row.auto = false;
    row.confidence = data.confidence || '';
    row.reason = data.reason || '';
    row.candidates = data.candidates || [];
    row.warnings = (data.warnings || []).slice();
    if (data.es === false && state.esEnabled) row.warnings.push(ES_DOWN);
    row.note = '';
    row.state = row.confidence === 'ambiguous' ? 'revisar' : 'guardado';
    afterPlacement(row);
  }

  function fail(row, message, retry) {
    row.state = 'error';
    row.reason = message;
    row.retry = retry;
  }

  function linkedRows(row) {
    if (!LINKED_EXTENSIONS.has(row.ext)) return [];
    const base = baseName(row.name);
    return state.rows.filter((other) => other !== row
      && LINKED_EXTENSIONS.has(other.ext)
      && baseName(other.name) === base);
  }

  function isBusy(row) {
    return row.state === 'subiendo' || row.state === 'clasificando' || row.moving;
  }

  function isWaiting(row) {
    return row.state === 'elige-sistema' || (row.state === 'listo' && row.auto);
  }

  function followsChange(row) {
    if (isBusy(row)) return false;
    return row.state !== 'conflicto' && row.state !== 'error' && row.state !== 'omitido';
  }

  function afterPlacement(row) {
    for (const other of linkedRows(row)) {
      if (isBusy(other)) continue;
      if (other.placed) {
        other.note = other.system === row.system ? '' : `Su compañero está en ${displayName(row.system)}.`;
      } else if (isWaiting(other) && !other.system) {
        other.system = row.system;
        other.auto = false;
        other.state = 'listo';
      }
      renderRow(other);
    }
    updateUploadButton();
  }

  function onSystemPicked(row) {
    if (isBusy(row)) {
      // The select is disabled while busy; ignore a stray change and show the real value.
      row.select.value = row.auto ? 'auto' : row.system;
      return;
    }
    const chosen = row.select.value;
    if (!chosen) {
      renderSelect(row);
      return;
    }
    changeSystem(row, chosen, true);
    for (const other of linkedRows(row)) {
      if (!other.userChosen && followsChange(other)) changeSystem(other, chosen, false);
    }
  }

  function changeSystem(row, system, pickedByUser) {
    row.note = '';
    if (pickedByUser) {
      row.userChosen = true;
      rememberChoice(row, system);
    }
    if (row.placed) {
      moveRow(row, system);
      return;
    }
    row.system = system;
    row.auto = false;
    row.state = 'listo';
    renderRow(row);
    updateUploadButton();
  }

  function clearRows() {
    state.rows = state.rows.filter((row) => {
      if (row.state === 'subiendo') return true;
      row.tr.remove();
      return false;
    });
    updateUploadButton();
  }

  /* ---------- remembered choices ---------- */

  function rememberChoice(row, system) {
    if (row.confidence !== 'ambiguous' && row.confidence !== 'unknown') return;
    try {
      localStorage.setItem(`kw_choice_${row.ext}`, system);
    } catch {
      // No local storage: the choice is simply not remembered.
    }
  }

  function rememberedChoice(ext) {
    if (!ext) return '';
    let stored = '';
    try {
      stored = localStorage.getItem(`kw_choice_${ext}`) || '';
    } catch {
      stored = '';
    }
    return state.systems.some((system) => system.id === stored) ? stored : '';
  }

  /* ---------- rendering ---------- */

  function renderRow(row) {
    row.tr.dataset.state = row.state;
    renderSelect(row);
    renderStatus(row);
  }

  function renderSelect(row) {
    row.select.replaceChildren(makeOption('', 'Elige un sistema…'));
    if (row.auto) row.select.appendChild(makeOption('auto', 'Se decide al subir'));
    if (row.candidates.length > 0) row.select.appendChild(makeGroup('Sugeridos', row.candidates));
    row.select.appendChild(catalog.firstChild.cloneNode(true));
    row.select.value = row.moving ? row.movingTo : (row.auto ? 'auto' : row.system);
    row.select.disabled = isBusy(row);
  }

  function renderStatus(row) {
    const cell = row.statusCell;
    cell.replaceChildren();
    row.stateLine = makeLine(stateText(row), 'state');
    row.bar = null;
    cell.appendChild(row.stateLine);
    if (row.state === 'subiendo') {
      row.bar = document.createElement('progress');
      row.bar.max = 100;
      row.bar.value = Math.round(row.progress * 100);
      row.bar.setAttribute('aria-label', 'Progreso de la subida');
      cell.appendChild(row.bar);
    }
    if (row.reason) cell.appendChild(makeLine(row.reason, 'reason'));
    for (const warning of row.warnings) cell.appendChild(makeLine(warning, 'warning'));
    if (row.note) cell.appendChild(makeLine(row.note, 'note'));
    for (const button of actionButtons(row)) cell.appendChild(button);
  }

  // Upload progress only touches the two nodes that change, so the bar never flickers.
  function showProgress(row) {
    if (!row.bar || !row.stateLine) return;
    const percent = Math.round(row.progress * 100);
    row.bar.value = percent;
    row.stateLine.textContent = `${STATE_TEXT.subiendo}… ${percent} %`;
  }

  function stateText(row) {
    if (row.state === 'subiendo') return `${STATE_TEXT.subiendo}… ${Math.round(row.progress * 100)} %`;
    return STATE_TEXT[row.state] || row.state;
  }

  function actionButtons(row) {
    if (row.state === 'conflicto') {
      return [
        makeButton('Reemplazar', () => uploadRow(row, true)),
        makeButton('Omitir', () => {
          row.state = 'omitido';
          renderRow(row);
        }),
      ];
    }
    if (row.state === 'error') return [makeButton('Reintentar', row.retry)];
    return [];
  }

  function updateUploadButton() {
    ui.upload.disabled = state.uploading
      || state.activeUploads > 0
      || !state.rows.some((row) => row.state === 'listo');
  }

  /* ---------- session and page state ---------- */

  function setNotice(message, kind) {
    ui.notice.textContent = message;
    ui.notice.dataset.kind = kind || '';
  }

  function showApp() {
    state.loggedIn = true;
    ui.login.hidden = true;
    ui.app.hidden = false;
    ui.logout.hidden = false;
    setNotice('');
  }

  function showLogin() {
    state.loggedIn = false;
    ui.app.hidden = true;
    ui.logout.hidden = true;
    ui.login.hidden = false;
    ui.loginStatus.textContent = '';
    setNotice('');
    ui.token.focus();
  }

  function filesFromDrop(transfer) {
    if (!transfer) return [];
    if (!transfer.items) return Array.from(transfer.files);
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

  function wire() {
    ui.login.addEventListener('submit', submitLogin);
    ui.refresh.addEventListener('click', refreshList);
    ui.logout.addEventListener('click', logout);
    ui.upload.addEventListener('click', runQueue);
    ui.clear.addEventListener('click', clearRows);
    // The picker lives inside the drop zone, so its own click must not reopen it.
    ui.drop.addEventListener('click', (event) => {
      if (event.target !== ui.picker) ui.picker.click();
    });
    ui.drop.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        ui.picker.click();
      }
    });
    ui.picker.addEventListener('change', () => {
      addFiles(ui.picker.files);
      ui.picker.value = '';
    });
    for (const type of ['dragenter', 'dragover']) {
      ui.drop.addEventListener(type, (event) => {
        event.preventDefault();
        ui.drop.classList.add('dragging');
      });
    }
    ui.drop.addEventListener('dragleave', () => ui.drop.classList.remove('dragging'));
    ui.drop.addEventListener('drop', (event) => {
      event.preventDefault();
      ui.drop.classList.remove('dragging');
      addFiles(filesFromDrop(event.dataTransfer));
    });
    // A file dropped outside the zone must not navigate away from the page.
    window.addEventListener('dragover', (event) => event.preventDefault());
    window.addEventListener('drop', (event) => event.preventDefault());
  }

  function init() {
    ui.notice = document.createElement('span');
    ui.notice.id = 'notice';
    ui.notice.setAttribute('role', 'status');
    document.querySelector('header').after(ui.notice);

    catalog = document.createElement('select');
    catalog.id = 'catalogo';
    catalog.hidden = true;
    catalog.setAttribute('aria-hidden', 'true');
    catalog.appendChild(makeGroup('Todos', []));
    ui.app.appendChild(catalog);

    wire();
    start();
  }

  init();
})();
