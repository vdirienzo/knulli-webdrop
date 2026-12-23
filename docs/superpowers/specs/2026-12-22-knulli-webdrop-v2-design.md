# KNULLI WebDrop v2 — diseño

Fecha: 2026-12-22. Estado: borrador para aprobación. Reemplaza el comportamiento de runtime, auth,
interfaz, i18n y ciclo de vida de
`docs/superpowers/specs/2026-12-22-knulli-webdrop-design.md` (v1 + añadido QR); la clasificación de
archivos, almacenamiento, API de EmulationStation y el codificador QR de `qr.py` se mantienen salvo
los cambios explícitos de este documento.

## Intención

KNULLI WebDrop deja de ser un servicio permanente en segundo plano y pasa a ser una **app de Tools
bajo demanda**: al abrirla arranca en el mismo proceso el servidor HTTP y la pantalla QR; mientras
la pantalla está abierta el móvil puede escanear el QR (y, si se activa el PIN, emparejarse) y subir
ROMs; al cerrarla se apaga el servidor, se liberan los recursos y no queda ningún proceso de la app.
La interfaz web se rediseña mobile-first para iPhone y Android, con estética cyberpunk neón y temas
de color tomados de `roms-dashboard`, selector de sistemas buscable (sin `<select>` gigante),
clasificación de ZIP con preview orientativo, i18n castellano/inglés/francés/italiano/alemán/portugués de Brasil en web y pantalla QR, y PIN
opcional (apagado por defecto).

## Decisiones del usuario que fijan el alcance

1. **PIN opcional, apagado por defecto.** Sin PIN: el QR es la URL pelada
   `http://<ip>:8080/` y la web no pide token/PIN. En configuración se puede activar un PIN de 6
   dígitos **rotativo en cada activación** de la app.
2. **Cerrar la app desde la consola apaga el servidor y todo lo relacionado.** La entrada de Tools
   es la app; abrirla garantiza servidor + pantalla QR; cerrarla detiene el servidor, drena/aborta
   subidas y libera memoria. No queda servicio de arranque ni proceso huérfano.
3. **Puerto fijo 8080** (sin control en la UI); el valor queda editable a mano en el archivo de
   configuración para quien sepa lo que hace.
4. **ZIP: preview orientativo en el navegador y reclasificación autoritativa en el servidor**, sin
   staging en dos fases; `.7z` se inspecciona en el servidor al subir; nunca se recuerda sistema
   para `.zip`/`.7z`.
5. **i18n solo en las interfaces que ve el usuario**: pantalla QR y web del móvil (incluidos los
   mensajes del servidor que se muestran en la web). CLI, instalador, service/Tools `<desc>` y
   README quedan fuera del i18n (README sigue en inglés).
6. **UI atractiva, cyberpunk neón, temas de colores como `roms-dashboard`**, compatible con iPhone
   (Safari) y Android (Chrome), con QR escaneable por ambas cámaras.
7. Decisiones de implementación tomadas con criterio de estado del arte y trabajo en subagentes en
   paralelo.

## Objetivos

- Un único proceso mientras la app está abierta: hilo HTTP + pantalla SDL; el bind ocurre antes de
  mostrar el QR; si el servidor muere, la pantalla se cierra; al cerrar la pantalla se apaga el
  servidor y se libera toda la memoria.
- Configuración persistente en `<state_dir>/config.json` (`port`, `pin_enabled`, `language`,
  `theme`) con escritura atómica y validación; sin UI de puerto.
- PIN opcional rotativo por activación con sesiones revocables y rate limiting; por defecto sin
  autenticación (LAN privada), sin archivo `token` ni cookies de auth.
- Preview de ZIP local (solo directorio central, sin descomprimir) que muestra el sistema probable
  antes de subir; el servidor vuelve a clasificar el archivo real al subir.
- Web mobile-first "La bahía neón" con 6 temas, picker de sistemas accesible, estados de fila
  explícitos, ajustes de idioma/tema/PIN, estado offline claro.
- Pantalla QR 640×480 con temas, idioma configurable, PIN grande cuando corresponde, tarjeta QR
  siempre negra sobre blanca, glifos acentuados y layout probado en ES/EN/FR/IT/DE/PT-BR con/sin PIN.
- i18n ES/EN/FR/IT/DE/PT-BR en QR + web + mensajes del servidor mostrados en web, con catálogo único, negociación
  de idioma y cambio en vivo sin perder filas.
- Suite de tests en dev (Python 3.14 + Node + Chrome, 0 skips) y consola (Python 3.12.8, skips
  documentados) + verificación física en consola y teléfonos.

## No objetivos / anti-objetivos

- No hay modo `always_on` ni servicio al boot; el servidor solo existe mientras la app de Tools está
  abierta. No se agrega TTL al PIN dentro de una activación.
- No hay staging en dos fases ni endpoints `stage/place/discard`; 422/409 siguen re-subiendo.
- No hay HTTPS; el modelo de seguridad es LAN privada de confianza. Con PIN apagado no hay control
  de acceso (solo protecciones CSRF/Origin del navegador).
- No se localizan CLI/argparse, instalador, logs de desarrollador, `README.md` ni `<desc>` de Tools.
- No se extraen ZIP/7z, no se soportan carpetas, no se reinicia EmulationStation, no se consultan
  bases online, no se usan librerías externas, fuentes externas ni build step.
- No se cambia el puerto desde la web; no hay botón web para apagar el servidor.

## Restricciones

- Python 3.12+ stdlib only; HTML/CSS/JS vanilla; CSP
  `default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'` sin scripts ni
  estilos inline; archivos estáticos nuevos solo same-origin y dados de alta en
  `STATIC_FILES`/`STATIC_ROUTES`/`_is_public`.
- Consola: Anbernic RG40XX-H, KNULLI Scarab (Batocera 42), Python 3.12.8, exFAT `/userdata` vía
  FUSE (sin symlinks, case-insensitive, sin permisos POSIX reales), 640×480, libSDL2 `mali` only,
  `7zr`, 973 MiB RAM; EmulationStation con `--gamelist-only` y API local `127.0.0.1:1234`.
- Tests: `python3 -m unittest discover -s tests`; dev Python 3.14 + Chrome/Node; consola Python
  3.12.8 (se skipean tests de Node/Chrome). La app no modifica `gamelist.xml` salvo el
  comportamiento existente de `esapi.py`/`storage.py`.
- `/userdata` es compartido por SMB; no guardar secretos en disco (PIN/sesiones solo en memoria).

## Enfoques considerados

1. **Ciclo de vida:** (a) proceso único con hilo HTTP + pantalla SDL (elegido); (b) lanzador que
   supervisa un servidor hijo; (c) servicio al boot + cliente QR (v1). (a) hace estructural el
   invariante "app corriendo ⇒ servidor corriendo", elimina huérfanos y es el único que garantiza
   liberar todo al cerrar. (b) duplica procesos/estado y puede desincronizarse; (c) contradice la
   decisión 2.
2. **PIN:** (a) sin PIN por defecto + PIN rotativo opcional por activación con sesión y rate limit
   (elegido); (b) PIN fijo de 6 dígitos (descartado: fuerza bruta en LAN sin rate limit/rotación);
   (c) token largo siempre (descartado por el usuario). (a) respeta el uso privado por defecto y da
   protección real cuando se activa.
3. **ZIP:** (a) preview de nombres en navegador + servidor autoritativo al subir (elegido);
   (b) staging en dos fases (descartado ahora: más estado/limpieza y cambia el flujo de subida);
   (c) solo nombre (actual, no cumple auto-selección de ZIP). (a) resuelve el caso `.nes`/`.sms` sin
   duplicar la transferencia.
4. **Visual:** (a) "La bahía neón" + 6 temas derivados de `roms-dashboard` con tokens semánticos
   compartidos web/SDL (elegido); (b) estilo actual mínimo (descartado por el usuario); (c) tema
   único cyberpunk (descartado: el usuario pidió varios temas).
5. **i18n:** (a) catálogos dict Python/JS + mensajes estructurados `code`+params + `/i18n.js`
   (elegido, sin build step); (b) gettext `.mo` (requiere build/msgfmt); (c) strings duplicados por
   idioma (no escala). (a) permite cambio de idioma en vivo y paridad testeable.

## 1. Arquitectura de ejecución y ciclo de vida

### 1.1 Un solo proceso: app = servidor + pantalla

- `tools/KNULLI WebDrop.sh` deja de iniciar un servicio; ejecuta
  `exec /usr/bin/python3 /userdata/system/tools/knulli-webdrop/tools/show_url.py`.
- `tools/show_url.py` es un lanzador fino que inserta la raíz de la app en `sys.path` y llama
  `knulli_webdrop.__main__.main(["--screen"])`.
- `python3 -m knulli_webdrop --screen` (modo Tools): un único proceso con hilo principal dueño de
  SDL y un hilo daemon `serve_forever()` del `WebDropServer` (handlers en threads daemon como hoy).
- `python3 -m knulli_webdrop` sin flag = servidor headless de desarrollo/SSH (foreground hasta
  SIGINT/SIGTERM; imprime URL y, si PIN está activo, PIN en stdout). No lo usa Tools.
- `python3 -m knulli_webdrop --check` = valida config/tabla/estáticos y prueba bind del puerto
  configurado, cierra y sale 0/1 con error de una línea; lo usa el instalador y tests. No limpia
  staging ni muestra QR.
- `--print-only` y `--png` quedan como herramientas de dev/test sin servidor; no son fallback de
  Tools. `--seconds N` cierra automáticamente (tests/timeout). CLI conserva `--host`, `--port`,
  `--roms`, `--es-systems`, `--user-es-dir`, `--state-dir`, `--es-api`, `--no-es`; agrega
  `--runtime-dir` (default `/var/run`, override `KNULLI_WEBDROP_RUNTIME_DIR`) y `--log-file`.
- `qrscreen.py` se refactoriza de `show(matrix, seconds)` bloqueante a un objeto `Screen` con
  `open()`, `render(...)`, `run_until(stop_event, tick)` y `close()`; el bucle de la app consulta
  señales, botón/tecla/click/quit/timeout y liveness del hilo HTTP.

### 1.2 Arranque (modo pantalla)

1. Parsear args, resolver `state_dir` y cargar/validar `config.json`; si es inválido: pantalla de
   error (o messagebox ES si SDL no abre), log y salida 1 sin sobrescribir el archivo.
2. Tomar lock de instancia única (`flock LOCK_EX|LOCK_NB`) en `runtime_dir/knulliwebdrop.lock`;
   si está tomado: pantalla/log "ya está abierto", salida 1 sin tocar staging. Escribir pidfile
   `knulliwebdrop.pid` tras el lock.
3. Limpiar staging (solo ahora, bajo lock); cargar tabla de sistemas; crear `AuthManager` con PIN
   nuevo de 6 dígitos si `pin_enabled` (solo en memoria).
4. Crear `WebDropServer` (bind+listen). Si falla (`EADDRINUSE`, `EACCES`, etc.): pantalla de error
   localizada con puerto/errno, log, cleanup de lock/pid, salida 1; **nunca se muestra QR**.
5. Arrancar hilo HTTP (`poll_interval=0.1`). El socket ya escucha antes de dibujar el QR.
6. Abrir SDL, renderizar tema/idioma/URL/PIN/QR y entrar al bucle. Si SDL no abre en modo Tools:
   cerrar el servidor, log, publicar error localizado en `/messagebox` de ES y salir 1; **no dejar
   servidor colgado sin forma de cerrarlo**.
7. En cada tick comprobar liveness del hilo HTTP; si murió inesperadamente, cerrar pantalla, log y
   salida 1 (nunca QR visible sobre servidor muerto).
8. **Dirección LAN:** el servidor permanece bindeado a `0.0.0.0:8080` aunque no haya red; en cada
   tick (cada ~2 s) la pantalla recalcula la IP LAN. Si no hay dirección utilizable (solo
   loopback o enlace caído), muestra una pantalla de estado localizada "Sin conexión Wi-Fi" en
   lugar de un QR inútil; cuando aparece o cambia la IP (DHCP), repinta el QR con la URL nueva sin
   cambiar de sesión/PIN. `--print-only`/headless conservan el fallback `127.0.0.1` solo para
   dev/test.

### 1.3 Apagado (todos los caminos, `finally` idempotente)

1. Marcar `server.closing`/`stop_event` (no aceptar nuevas subidas).
2. Cerrar SDL (ventana/superficies/devices/`SDL_Quit`) para devolver la pantalla a ES.
3. `server.shutdown()` desde el hilo principal y `server.server_close()`; handlers daemon,
   `block_on_close=False`.
4. Drenar hasta `SHUTDOWN_GRACE_SECONDS = 2.0` esperando requests/subidas activas con
   `Condition`; el streaming de subida chequea `closing` por chunk y aborta; `place()` es atómico
   (`os.replace`), así que una subida completa queda y una abortada nunca aparece; su `.part` se
   borra en `finally`. Pasada la gracia, salir del proceso termina los threads daemon.
5. `Storage.cleanup_staging()` final; borrar pidfile si el PID coincide; cerrar/liberar lock y log;
   registrar motivo de cierre sin PIN/cookies/URLs con `pin`/`token`.
6. Si hay un `7zr` corriendo, opcionalmente registrarlo y terminarlo al apagar; nunca matar el
   grupo de procesos de ES.

### 1.4 Teléfono y subidas al cerrar la app

- La pantalla QR debe quedar abierta mientras se suben ROMs; pulsar un botón para volver a ES
  apaga el servidor. Al cerrar durante una subida se aborta seguro y no queda ROM parcial.
- La página del móvil detecta fallo de red y muestra estado offline con instrucciones ("Abrí Tools
  → KNULLI WebDrop en la consola y reintentá") y botón Reintentar; sin reintentos automáticos en
  bucle. Deshabilita acciones de subida/edición mientras está offline; conserva filas.
- Al reabrir con PIN activo, el PIN y todas las sesiones son nuevos; la página recibe 401 y pide el
  PIN nuevo.

### 1.5 Runtime, logs e instalador

- Runtime en `/var/run` (tmpfs): `knulliwebdrop.lock`, `knulliwebdrop.pid`; override
  `--runtime-dir` para dev/tests. Lock/pid nunca en exFAT.
- Log de la app en modo pantalla: `/userdata/system/logs/knulli-webdrop.log` (append; truncar a
  256 KiB al inicio); líneas de eventos con timestamp; nunca PIN, sesiones, cookies ni URL con
  `?pin=`. En headless dev: stderr salvo `--log-file`.
- **Se elimina el servicio de arranque** `service/knulliwebdrop` del repo y del install (no se
  copia, no se registra en `system.services`, no se habilita). `install.sh` migra instalaciones
  viejas:
  1. Detener servicio viejo si existe (`sh .../services/knulliwebdrop stop`) y, si queda pidfile,
     verificar cmdline (`knulli_webdrop`/`show_url.py`) y SIGTERM + espera (SIGKILL tras timeout).
  2. Capturar `PORT=` del script viejo solo si no existe `config.json`.
  3. Quitar `knulliwebdrop` de `system.services` preservando el resto de entradas y verificando.
  4. Borrar `service/knulliwebdrop` viejo y `state_dir/token`.
  5. rsync excluyendo `service/`, `config.json`, `token`, `staging`, `__pycache__`, `*.pyc`.
  6. Config: si `--port` se pasó, actualizar/crear `config.json` con `python3 -m
     knulli_webdrop.config set-port N`; si existe config, preservarla; si no, crear defaults
     migrando `PORT` viejo válido o 8080.
  7. Verificar con `python3 -m knulli_webdrop --check --state-dir "$APP_DIR"` (sin polling a `/`
     ni lectura de token).
  8. Instalar Tools/icono y gamelist como hoy (descripción en inglés actualizada: muestra QR y PIN
     si está activado; sin "token").
  9. Imprimir URL base `http://<host>:<port>/` e instrucciones: el servidor no está corriendo
     ahora; abrir Tools → KNULLI WebDrop en la consola para arrancarlo/ver QR/PIN; cerrar esa
     pantalla lo apaga. No imprimir PIN ni `?token=`/`?pin=`.
- Desinstalar: detener app viva verificando pidfile/cmdline, limpiar servicio legado y
  `system.services`, borrar app dir (config/staging/token), launcher/icono/gamelist.
- Memoria: al cerrar el proceso desaparece (dev ~29 MB RSS idle + SDL); medir en consola con
  `VmRSS`/`ps`/threads/fds mientras está abierta y verificar `pgrep` vacío, sin listener `:8080`,
  pid/lock ausentes y staging vacío tras cerrar. En boot sin app abierta no debe haber ningún
  proceso `knulli_webdrop`.

## 2. Configuración y puerto

### 2.1 `config.json`

`<state_dir>/config.json` (default `/userdata/system/tools/knulli-webdrop/config.json`) es la
fuente única; escritura atómica (temp en el mismo directorio + fsync + `os.replace`, chmod 0600
best-effort), excluido de rsync y preservado en reinstalación.

```json
{"schema": 1, "port": 8080, "pin_enabled": false, "language": "es", "theme": "cyberpunk"}
```

- `schema` int default 1; versión no soportada ⇒ `ConfigError`.
- `port` int estricto (no bool/str) default 8080; rango 1024–65535; prohibido 1234 (API ES); no
  editable por API/UI. `--port 0` solo por CLI para tests; nunca se guarda.
- `pin_enabled` bool estricto default false.
- `language` `"es"|"en"|"fr"|"it"|"de"|"pt-BR"` default `"es"` (se normalizan alias como `pt`/`pt-PT` a `pt-BR`); valor desconocido ⇒ default + warning de log (no romper
  consola).
- `theme` id del registro de temas (default `"cyberpunk"`); desconocido ⇒ default + warning.
- Claves desconocidas se ignoran al leer y se preservan al escribir. Sin secretos.
- Archivo ausente ⇒ defaults (no se crea al leer). JSON corrupto/no-objeto/campo crítico inválido ⇒
  `ConfigError` visible (pantalla de error/log/exit 1; no sobrescribir). `config.py` expone
  `Config`, `DEFAULT_CONFIG`, `ConfigError`, `load_config`, `save_config`, `update_config`,
  `validate_config` y CLI `python3 -m knulli_webdrop.config show|set-port N`.
- Precedencia: CLI explícito > `config.json` > defaults; `--state-dir` se resuelve antes de leer
  config. Env solo para runtime/log (`KNULLI_WEBDROP_RUNTIME_DIR`, `KNULLI_WEBDROP_LOG`).
- Cambios hechos por archivo mientras la app corre aplican en la próxima activación. La UI web no
  edita el puerto; puede mostrar `8080` como lectura y una nota de que se cambia en el archivo de
  configuración de la consola.

### 2.2 API de configuración y ajustes web

- `GET /api/config` → `{schema, port, pin_enabled, language, theme}` (público si PIN apagado;
  requiere sesión si PIN encendido). La pantalla de login no necesita leer ni escribir config:
  el servidor renderiza el HTML con `config.theme` y el idioma resuelto por `kw_lang`/
  `Accept-Language`; el selector de idioma pre-login solo escribe la cookie `kw_lang` (pública,
  no requiere `/api/config`). No hay selector de tema antes del login.
- `POST /api/config` JSON con subconjunto de `{pin_enabled, language, theme}`; rechaza `port`,
  claves desconocidas y tipos/valores inválidos con `400` y `code`/`params` localizados
  (`invalid_config`, `port_read_only`). Devuelve `{ok:true, config:{...}, restart_required:bool}`.
  `pin_enabled` aplica en la próxima activación (`restart_required:true`); `theme` se aplica ya a
  la web y a la próxima activación de la QR; `language` cambia el idioma de consola/QR (próxima
  activación) y el fallback de la web para clientes sin cookie/`Accept-Language`, pero **no**
  cambia `kw_lang` ni repinta el navegador actual. El selector de idioma web (Ajustes o login)
  solo escribe `kw_lang` y no toca `config.json`; otro navegador sigue su propio
  cookie/`Accept-Language` y cae a `config.language` si no tiene señal. Error de escritura ⇒ 500
  `config_write_failed` sin cambiar estado en memoria.
- Protección CSRF/Origin en mutaciones (`POST/PUT/PATCH/DELETE`): sin headers CORS; si hay `Origin`
  debe coincidir con `http://<Host>` (IPv6 entre corchetes); si hay `Sec-Fetch-Site` debe ser
  `same-origin`/`none`; si ambos faltan (curl/tests) se permite; endpoints JSON exigen
  `Content-Type: application/json` (`415` si no). `POST /api/login` sigue form-urlencoded. CSP y
  `SameSite` se mantienen.
- Con PIN apagado los ajustes son accesibles desde la LAN (decisión del usuario), con aviso visible
  en la UI y en README: cualquiera en la red puede subir/mover archivos y cambiar idioma/tema/PIN
  mientras la app esté abierta; activar PIN protege a partir de la próxima activación. No hay
  controles destructivos de puerto/servicio en la web.

## 3. PIN opcional rotativo y sesiones

### 3.1 Modos

- **PIN apagado (default, `pin_enabled=false`):** sin login, sin cookie de auth, sin archivo de
  token; `/`, estáticos, `/healthz`, `/api/auth`, `/api/*` públicos. `POST /api/login` devuelve
  `400 code=auth_disabled`; `POST /api/logout` es no-op idempotente que limpia cookies viejas.
  `GET /?pin=`/`?token=` se ignoran; el QR es `http://<lan-ip>:8080/`.
- **PIN encendido (`pin_enabled=true`):** cada activación (cada arranque del proceso, o sea cada
  apertura de Tools o headless) genera
  `pin = f"{secrets.randbelow(1_000_000):06d}"` (CSPRNG, ceros a la izquierda) **solo en memoria**;
  nunca se escribe en disco/config/log ni se devuelve por API. El PIN vive lo que vive el proceso;
  cerrar la app lo invalida. No hay TTL dentro de la activación.
- QR con PIN: `http://<lan-ip>:8080/?pin=NNNNNN` (escaneo auto-empareja) y la pantalla muestra
  `PIN 482 913` grande para entrada manual. `GET /?pin=` válido ⇒ `302 /` +
  `Set-Cookie: kw_session=...`; inválido/limitado ⇒ `302 /?auth=invalid|rate|locked` (la página
  muestra el error localizado y limpia el query con `history.replaceState`).
- Archivo `state_dir/token` viejo: nunca se lee como credencial; se borra best-effort al arrancar
  (o se ignora si falla); `?token=` y cookie `kw_token` nunca autentican. No se crea ningún archivo
  de PIN/sesión/token.

### 3.2 Sesión, login y rate limiting

- PIN válido ⇒ token de sesión aleatorio de 256 bits (`secrets.token_urlsafe(32)`); se guarda solo
  `sha256(token)` en un dict en memoria con lock (máx. 32 sesiones, expiración por inactividad
  12 h, reloj inyectable). Cookie `kw_session=<token>; Path=/; HttpOnly; SameSite=Strict` (sin
  `Max-Age`, sin `Secure` porque es HTTP; documentado). Logout revoca la sesión en servidor y borra
  cookie (`Max-Age=0`); cerrar la app invalida todas. Multi-dispositivo permitido.
- `POST /api/login`: form-urlencoded `pin=NNNNNN` (máx. 256 bytes); acepta exactamente 6 dígitos
  ASCII; comparación `hmac.compare_digest`; PIN inválido/malformado ⇒ mismo `403 code=invalid_pin`.
  `GET /api/auth` público: `{pin_required, authenticated, session_expired}`. Rutas protegidas con
  PIN encendido: sin sesión ⇒ `401 code=unauthorized`; cookie inválida/expirada ⇒ `401
  code=session_expired`; `handle_expect_100` usa la misma decisión antes de leer body.
- Rate limiter thread-safe, en memoria, por activación, reloj monotónico inyectable, compartido por
  `POST /api/login` y `GET /?pin=` (y PIN malformado): clave `client_address[0]` (nunca
  `X-Forwarded-For`), IPv4 normal, IPv4-mapped IPv6→IPv4, IPv6 agrupado por `/64`; 5 fallos por IP
  cada 5 min ⇒ `429 code=rate_limited` + header `Retry-After` + `retry_after` en JSON; tope global
  de 10 fallos por activación ⇒ `429 code=pin_locked` (reabrir Tools para PIN nuevo); dict acotado
  (~256 IPs), poda por expiración, lock; éxito limpia la ventana de esa IP. Bucket separado para
  cookies de sesión inválidas (20/5 min) sin contar para el tope global. Sin sleeps bloqueantes.
- Login web: input único `type="text" inputmode="numeric" pattern="[0-9]*"
  autocomplete="one-time-code" autocapitalize="off" spellcheck="false"` (sin `type=number`, sin
  `maxlength=6` para no truncar pegados con espacios); sanitizar espacios/guiones/NFKC a 6 dígitos
  conservando ceros iniciales; auto-submit a los 6 con guarda de reentrancia/último valor fallido y
  `AbortController`/secuencia; errores localizados 403/429 (con cooldown)/red/sesión expirada;
  `role=alert`/`aria-invalid`; selector de idioma/tema disponible antes del login; sin jerga
  "token".
- `GET /healthz` público siempre: `200 {"ok": true, "app": "knulli-webdrop", "version":
  __version__}` (sin config/PIN/sesiones; `no-store`). `/api/status` incluye `version`,
  `free_bytes`, `es_enabled`, `pin_enabled`, `port` (requiere sesión si PIN encendido).
- Seguridad documentada: LAN privada, sin TLS; con PIN apagado no hay auth (solo CSRF/Origin);
  PIN de 6 dígitos es código de emparejamiento efímero con rate limit, no contraseña; `/userdata`
  por SMB no contiene secretos; nunca exponer 8080 a Internet.

## 4. Clasificación ZIP, API y estado de filas

### 4.1 Invariantes

- El preview del navegador es **orientativo**; la subida con `system=auto` siempre reclasifica el
  archivo real en el servidor (`classify_file` con `zipfile`/cabeceras/`7zr`). Las filas de archivo
  mantienen `choice.mode="auto"` salvo elección explícita del usuario; `decision.system` nunca se
  convierte automáticamente en target de subida.
- Sin staging en dos fases; 422/409 siguen re-subiendo el archivo completo. `POST /api/classify`
  sigue stateless.
- `.zip`/`.7z` no leen ni escriben elecciones recordadas; se purgan claves legacy
  `kw_choice_zip`/`kw_choice_7z` (cualquier variante de mayúsculas) al iniciar y se ignoran aunque
  sobrevivan.
- `web/zip.js` solo lee ventanas acotadas con `Blob.slice` (nunca `File.arrayBuffer()` completo),
  no descomprime y no decide sistemas; replica la extracción/filtrado de nombres de
  `archives.base_names` y el manejo de errores de `zipfile`.

### 4.2 Servidor: robustez y preview

- `archives.py`: constantes públicas `MAX_ARCHIVE_ENTRIES=5000`, `MAX_ENTRY_NAME_BYTES=4096`,
  `MAX_TOTAL_NAME_BYTES=2 MiB`, `ZIP_ENCRYPTED_FLAGS=0x1|0x40|0x2000`; `ArchiveError` con `code`
  estable manteniendo `str(exc)` en español; tabla de códigos `archive.zip.corrupt/encrypted/
  empty/too_many/too_large`, `archive.7z.*`, `archive.not_archive`; `base_names()` público con
  truncado en NUL antes de normalizar (paridad CPython), filtros de metadata/dirs/duplicados.
- `_zip_names`: capturar `BadZipFile`, `LargeZipFile`, `OSError`, `UnicodeDecodeError`,
  `NotImplementedError`, `EOFError`, `ValueError`, `struct.error` ⇒ `archive.zip.corrupt` (nunca
  500); precedencia `corrupt > too_many > encrypted > too_large > empty`; aplicar flags de cifrado
  ampliados y topes de bytes de nombres (incluyendo entradas filtradas). Preflight opcional del
  directorio central > 8 MiB para evitar alocar CD declarado enorme.
- `_seven_zip_names`: topes de entradas/bytes, detectar `Encrypted = +`, salida de `7zr` acotada
  (4 MiB / 30 s) con `Popen` + kill/reap; `archive.7z.unavailable` si falta binario.
- `Classifier`:
  - `Decision` gana `error_code` kw-only (no rompe `to_json()` legacy por sí solo); helper
    `_with_container_warning` compartido; `_from_inner` recorta la lista de extensiones del
    `reason` a 8 + "…".
  - `classify_file`: en `ArchiveError` devuelve `system=None, confidence="unknown",
    candidates=(), error_code=exc.code`; captura amplia de errores ZIP; warnings de contenedor
    consistentes; `.7z` sigue con `_no_header`.
  - Nuevo `classify_inner_names(name, entries)`: solo para `.zip`; normaliza con
    `archives.base_names`; `_from_inner` con `_no_header` (sin cabeceras); aplica warning de
    contenedor; devuelve decisión con `error_code` si corresponde. Para `.7z`/no-zip devuelve
    `classify_name`.
  - Subida explícita de archivo comprimido: coloca en el sistema elegido sin bloquear, pero lista
    el archivo para verificación y agrega warning si está corrupto/cifrado/vacío/etc.; mantiene
    warning de "no acepta .zip: puede que no aparezca".
- Mensajes estructurados: `ArchiveError`/`StorageError`/`Decision`/`_ApiError` llevan `code` +
  `params`; el borde HTTP los renderiza al locale del request y agrega campos aditivos (ver §5).

### 4.3 API `POST /api/classify`

- Body JSON con **exactamente uno** de `names` (legado) o `files` (nuevo); ambos/ninguno ⇒ 400.
  Límites: 500 ítems, `MAX_CLASSIFY_BYTES=1 MiB` (el `MAX_JSON_BYTES=64 KiB` queda para
  `/api/move`), 5000 entradas por archivo, 4096 bytes por nombre, 2 MiB de nombres por archivo,
  20 000 entradas totales por request. `names` legado sigue aceptado.
- `files` item:
  `{name}` (todos), o para `.zip`: `{name, entries?, total_entries?}` o
  `{name, error: "corrupt"|"encrypted"|"empty"|"too_many"|"too_large", total_entries?}`.
  `entries`/`error` en no-`.zip` ⇒ 400. `total_entries` entero no-bool 0..1e9; si `entries` y
  `total_entries>5000` ⇒ `too_many`; si `entries` vacío ⇒ `empty`. Campos desconocidos se ignoran;
  nunca se confía en `system/confidence/reason/...` del cliente. Errores de validación ⇒ 400
  cerrando conexión; resultados de clasificación siempre 200 por ítem.
- Respuesta `{results:[...]}` alineada por índice. Campos base actuales (`name`, `system`,
  `confidence`, `reason`, `candidates`, `warnings`, `inspect`) + aditivos estructurados
  `reason_code`, `reason_params`, `warnings_meta`; en `files` además `previewed` (bool), `needs_upload`
  (bool, true para zip/7z), `source` (`name|entries|archive-error`), `error_code` (código completo o
  null). Legacy `names` también recibe los aditivos estructurados (compatibilidad aditiva; actualizar
  tests/README). `.7z` devuelve `system=null` ambiguo con owners, `source="name"`, `previewed=false`,
  `needs_upload=true`.
- Frontend chunking: 100 ítems, 256 KiB UTF-8, 10 000 entradas por request; mide el ítem
  serializado completo; si un solo archivo excede presupuesto, cae a `{name}` (name-only fallback)
  y marca `previewFallback`; nunca parte las entradas de un archivo entre requests.

### 4.4 `web/zip.js`

- Archivo puro UMD (`window.KWZip` / `module.exports`), sin DOM/fetch/timers; servido en
  `/zip.js` (alta en `STATIC_FILES`/`STATIC_ROUTES`/`_is_public`), cargado antes de `/app.js`;
  CSP sin cambios.
- `KWZip.inspect(file, options?) -> Promise<Result>`; nunca rechaza:
  `{ok:true, entries:string[], totalEntries:number}` o
  `{ok:false, code:"corrupt"|"encrypted"|"empty"|"too_many"|"too_large"|"unsupported", detail?}`.
  Exporta helpers puros `baseNames`, `crc32`, `ERROR_CODES`.
- Lectura: ventana tail 65 633 B con `Blob.slice`; EOCD con misma regla `rfind` que CPython;
  soporte ZIP64 (locator/EOCD/extra), SFX (`startDir = location - cdSize`), comentarios/tráiler;
  directorio central en chunks de 64 KiB con tope 8 MiB; sin leer local headers ni datos
  comprimidos. Paridad de nombres: flag UTF-8 estricto vs CP437 (tabla 128), extra 0x7075 con CRC,
  truncado en NUL, validación TLV/ZIP64, `extract_version>63` ⇒ corrupt, flags de cifrado
  `0x1|0x40|0x2000`, filtros/dedupe/orden de `base_names`. Precedencia de salida: parse/decode ⇒
  corrupt; `rawCount>5000` ⇒ too_many; cifrado ⇒ encrypted; nombres largos ⇒ too_large; vacío ⇒
  empty; `unsupported` para multi-disco no-ZIP64, CD>8 MiB, ZIP64 fuera de safe integer o
  excepciones internas (fallback a name-only).
- `app.js`: cola de preview con concurrencia 2; si `KWZip` falta/falla o el ítem no entra en
  presupuesto ⇒ fallback name-only (`previewFallback`). `.7z` no se parsea.

### 4.5 Modelo de fila

```js
row.decision = {system, confidence, reason, reasonCode, reasonParams, warnings,
                warningCodes, candidates, previewed, source, needsUpload, errorCode,
                provisional}
row.choice = {mode: "auto"|"explicit", system: string|null,
              origin: "none"|"user"|"remembered"|"linked"|"server"}
```

- `choice` es el único target de subida:
  `target = choice.mode === "explicit" && choice.system ? choice.system : "auto"`. `decision.system`
  nunca sube solo.
- Estados: `clasificando`, `listo`, `elige-sistema`, `subiendo`, `guardado`, `revisar`, `conflicto`,
  `error`, `omitido`, `moviendo`, `error-mover`.
- `clasificando`: picker habilitado (corrige la rama `userChosen` inalcanzable); elegir fija
  `choice` explícito y `listo`; el resultado tardío solo actualiza `decision`.
- `applyResult`:
  - No-archivo con sistema ⇒ `choice` explícito `origin:"server"`, `listo` (comportamiento actual).
  - No-archivo sin sistema + elección recordada válida (solo `ambiguous`/`unknown`) ⇒ `choice`
    explícito `origin:"remembered"`, nota "Tu elección anterior", `listo`.
  - No-archivo sin sistema/sin recordada ⇒ `elige-sistema`.
  - Archivo con `source="archive-error"` ⇒ `elige-sistema`, `allowAuto=false`, candidatos `[]`;
    se permite elegir sistema manual para subirlo igual.
  - Archivo con `source="entries"` y `system` ⇒ `decision` provisional + warning de contenedor,
    `choice={mode:"auto"}`, `listo`; placa muestra sistema + "Se confirmará al subir".
  - Archivo con `source="entries"`, `ambiguous` con candidatos (p. ej. cabecera) ⇒ `choice=auto`,
    `listo`, "Se decidirá al subir (según la cabecera)"; sugeridos = candidatos.
  - Archivo con `source="entries"`, `unknown` sin candidatos (mixto/`.txt`) ⇒ `elige-sistema`,
    `allowAuto=false`.
  - Archivo `source="name"` (`.7z`/fallback) ⇒ `choice=auto` si hay sistema/ambiguo con candidatos
    o `elige-sistema` si unknown; ocultar owners genéricos de `.zip/.7z`; "Se decidirá al subir".
- `rememberChoice`: guardar solo si no es `.zip/.7z` y confidence `ambiguous`/`unknown`; nunca
  recordar por linked/auto; `rememberedChoice` devuelve `""` para archivos; purga legacy al init.
- `linkedRows` (`.cue/.bin/.img/.m3u` etc.): solo no-archivo; propagar a filas no busy/no
  `userChosen`/no omitidas/error/conflicto según `choice.origin` (no según `!other.system`), sin
  recordar; movimientos de enlazadas secuenciales.
- `201`: reemplaza `decision` por resultado final (`source:"server"`, `provisional:false`), libera
  `previewCache`, nota si el sistema final difiere del preview, `guardado`/`revisar` según
  confidence. `422`: `elige-sistema` con candidatos/error, sin auto; usuario elige y re-sube.
  `409`: `conflicto`, Reemplazar (re-subida `overwrite=1`) u Omitir. `moviendo`/`error-mover` para
  cambios post-colocación, preservando sistema viejo y target para reintento. Si `/api/move`
  devuelve `409` (el nombre ya existe en el sistema destino), la fila pasa a `error-mover` con
  motivo de conflicto y conserva el sistema viejo; **no se sobrescribe ni se reintenta el mismo
  destino**: la UI ofrece solo "Elegir otro sistema" (picker disponible) y no muestra
  "Reintentar movimiento" para ese conflicto. `move` no gana parámetro `overwrite`.
- `clearRows` preserva filas `subiendo`/`moviendo` y cancela/ignora resultados de `clasificando`
  por token de fila; logout/clear bloqueados o con guarda durante operaciones busy.

## 5. i18n (solo QR + web + mensajes del servidor mostrados en web)

### 5.1 Catálogo y negociación

- `knulli_webdrop/i18n.py`: `SUPPORTED=("es","en","fr","it","de","pt-BR")`, `DEFAULT_LOCALE="es"`, catálogos dict
  inmutables con claves semánticas (`ui.*`, `state.*`, `qr.*`, `classify.*`, `archive.*`,
  `storage.*`, `server.*`), placeholders nombrados `{...}`, plurales `{"one","other"}`, listas
  formateadas por locale; sin gettext `.mo` ni build step. `normalize_locale`,
  `parse_accept_language` (q-values RFC 9110, `es-AR`/`es-419`→`es`, `en-GB`→`en`, `q=0` excluye,
  wildcard), `resolve_locale`, `translate`, `format_list`, `catalog_for_js`, `render_index`.
- Negociación web: query `lang` > cookie `kw_lang` (validada, `Max-Age=31536000; SameSite=Lax`,
  no HttpOnly) > `Accept-Language` > config `language` > `es`. Si `lang` válido en HTML, setear
  cookie. Negociación QR: solo config `language` (default `es`; `--lang` interno para tests), sin
  `LANG`/`LC_*`.
- `web/index.html` pasa a plantilla server-rendered por locale (escape HTML en texto/atributos,
  cacheada por locale), `<html lang="{{locale}}">` desde el primer byte, `Content-Language`,
  `Vary: Accept-Language, Cookie`; nodos estáticos con `data-i18n`/`data-i18n-attr`; catálogo JS
  servido como `/i18n.js` público generado desde Python (`window.KW_I18N`), cargado antes de
  `/app.js`; CSP sin cambios. JS actualiza `document.documentElement.lang` al cambiar en vivo.
- Español neutro (`tú`: "Escribe", "Abre", "Elige", "Pulsa", "Espera"), sin voseo ni `es-AR` en
  v2; "teléfono" en lugar de "móvil"; nombres propios/marcas/sistemas de `es_systems.cfg` sin
  traducir. Inglés neutro, sentence case. Francés, italiano, alemán y portugués de Brasil
  (`pt-BR`; alias `pt`/`pt-*` normalizan a `pt-BR`) tienen catálogos completos y glifos propios
  en la pantalla QR. Formateo con `Intl.NumberFormat`/`PluralRules`/`ListFormat`
  (bytes, porcentajes, conteos, listas); sin coma decimal fija.

### 5.2 Mensajes estructurados y cambio en vivo

- Internamente `ArchiveError`, `StorageError`, `Decision`, `_ApiError` llevan `code` + `params`;
  el borde HTTP localiza `error`/`reason`/`warnings` al locale del request y agrega campos aditivos:
  - errores: `{"error", "code", "params"}` (+ `retry_after` y header `Retry-After` en 429);
  - classify/upload: `reason_code`, `reason_params`, `warnings_meta: [{code, params}, ...]`;
  - otros extras actuales (`unknown`, `candidates`, `exists`, `free_bytes`) se conservan.
- `_answer_overloaded` (socket crudo) no puede parsear headers: usa texto español por defecto +
  `"code":"server.overloaded"` y `Content-Language: es`; documentado.
- La web guarda descriptores `{code, params}` (o `{key, params}` para mensajes solo cliente) en
  filas/avisos/errores y renderiza con `t()`; al cambiar idioma actualiza cookie, `html.lang`,
  nodos `[data-i18n]`, aria-labels, labels móviles y re-renderiza filas/avisos desde estado sin
  recargar ni reclasificar; conserva archivos, progreso y estados. Mensajes legacy sin código se
  muestran tal cual.

### 5.3 Pantalla QR, fuente bitmap y fallback

- Idioma = config `language`; marca `KNULLI // WEBDROP` fija; chips de idioma (`ES`/`EN`/`FR`/`IT`/`DE`/`PT`) y tema
  (etiqueta uppercase) arriba a la derecha; footer dos líneas (pitch 22 px a escala 2):
  - Línea 1: la **URL exacta** que codifica el QR (con `?pin=NNNNNN` si el PIN está activo), en
    mayúsculas por la fuente bitmap, centrada y con escala 2→1 para entrar en el ancho; sirve
    para tipearla a mano en una PC sin cámara. Si no se pasa URL (tests/fallback), se conserva la
    pista localizada `qr.footer.scan` / `qr.footer.scan_or_pin`.
  - Línea 2: `Pulsa un botón para volver` / `Press any button to go back`; placa `PIN 482 913`
    cuando el PIN está activo. El servidor acepta claves de query sin distinguir mayúsculas
    (`?PIN=`) para que la URL tipeada desde la pantalla funcione.
- **Fuente:** extender la 5×7 con glifos compuestos de 10 filas = 3 filas de cabeza (acento A,
  acento B, fila en blanco) + 7 filas base para `Á É Í Ó Ú Ü Ñ À È Ì Ò Ù Â Ê Î Ô Û Ä Ë Ï Ö Ã Õ` y `Ç` con cola bajo la línea base; `¿`/`¡` como glifos 7 filas
  espejados de `?`/`!`. `_draw_text` alinea las 7 filas base en `y` (las compuestas se dibujan
  desde `y - 3*scale`) y usa pitch de línea de 11 filas (22 px a escala 2); `missing_glyphs()` y
  tests fallan si falta un glifo en lugar de reemplazar por espacio. `>` no está en la fuente: no
  usarlo en copy QR (decir "abre Tools y entra en KNULLI WebDrop") o agregarlo si hace falta.
  Esta decisión (10 filas, pitch 11) reemplaza el boceto previo de 8 filas.
- Layout 640×480 (coordenadas finales): margen 10; header: marca `///` x=16..41, wordmark
  `KNULLI // WEBDROP` escala 3 desde x=44 y=8, chips y=8..27 (tema a la derecha x_right=624,
  idioma a su izquierda), regla y=36 con segmentos acento; banda QR: PIN off y∈[46,416], PIN on
  y∈[46,372]; regla footer y=424 con segmento; footer líneas base-top y=434 y y=456 escala 2;
  placa PIN y=380 h=36 centrada (borde chamfer 6 px, fill `SD_DEEP`, stripe `SD_ACCENT`, label
  `PIN` escala 2, dígitos agrupados `482 913` escala 4, ancho total ~244 px). QR: `total=N+8`,
  `module = band // total` entero (≥5 px a 640×480 para v1–v10 en ambos modos; tabla completa en
  el informe de diseño), tarjeta `(N+8)*module` centrada, fondo blanco puro, módulos negros puros,
  quiet zone 4 módulos intacta, sin grid/scanline/glow/texto sobre la tarjeta; ECC M (L si no
  cabe), nunca invertido, sin antialiasing. Layout escalable para buffers de test 320×240.
- Pantalla de estado/error (arranque, puerto ocupado, error de servidor/config): header + panel
  chamfer 544×H x=48 y=56..408 con rail/stripe `SD_WARN`/`SD_DANGER`, título escala 2, cuerpo
  envuelto a 496 px `SD_MUTED`, footer "Pulsa un botón para volver"; sin tarjeta QR; misma paleta
  del tema activo.
- Fallback de dev/test (`--print-only`, `--png`, errores de runtime): texto localizado con
  `qr.fallback.open` + `PIN NNN NNN` si aplica + URL; se imprime y se postea igual a ES messagebox
  (verificar acentos en ES; si su fuente no los muestra, variante ASCII solo para messagebox).
  En modo Tools sin SDL no hay fallback con servidor vivo: se cierra servidor, se loguea y se
  publica error localizado en ES, salida 1.

## 6. Temas, visual y pantalla QR

### 6.1 Registro de temas

`knulli_webdrop/themes.py` define `THEMES`, `THEME_NAMES`, `THEME_LABELS`, `DEFAULT_THEME =
"cyberpunk"`; `web/themes.css` debe coincidir token a token (test de paridad). Seis temas, todos
oscuros (`color-scheme: dark`), cambio instantáneo sin animación de colores:

| Slug | Etiqueta web | QR chip | Carácter |
|---|---|---|---|
| `cyberpunk` (default) | Cyberpunk | `CYBERPUNK` | navy/cyan/magenta/violeta/lima |
| `matrix` | Matrix | `MATRIX` | verde terminal sobre negro |
| `amber_crt` | Amber CRT | `AMBER CRT` | ámbar monocromo |
| `synthwave` | Synthwave | `SYNTHWAVE` | púrpura/cyan/rosa/oro |
| `game_boy` | Game Boy | `GAME BOY` | DMG oliva/verde |
| `knulli` | Knulli | `KNULLI` | charcoal, azul, amarillo y verde (paleta de `roms-dashboard`) |

Tokens web exactos (cada tema define los 28; las reglas de componentes usan solo variables, sin
hex crudo fuera de los bloques de tema):

| Token | cyberpunk | matrix | amber_crt | synthwave | game_boy | knulli |
|---|---|---|---|---|---|---|
| `--bg` | `#05060F` | `#000804` | `#0C0700` | `#100620` | `#0F1C0F` | `#121212` |
| `--bg-grid` | `#0C142A` | `#03160B` | `#241502` | `#281048` | `#1B301B` | `#162224` |
| `--bg-scan` | `#03040A` | `#000503` | `#080400` | `#0A0316` | `#0A140A` | `#0C1214` |
| `--surface` | `#0A1024` | `#031209` | `#1A0F02` | `#1E0C3A` | `#182C18` | `#162224` |
| `--surface-raised` | `#121C3A` | `#072010` | `#2E1B04` | `#301458` | `#244024` | `#36441C` |
| `--surface-deep` | `#060A18` | `#010B05` | `#100901` | `#140828` | `#122212` | `#0E1618` |
| `--backdrop` | `rgba(5, 6, 15, 0.82)` | `rgba(0, 8, 4, 0.82)` | `rgba(12, 7, 0, 0.82)` | `rgba(16, 6, 32, 0.82)` | `rgba(15, 28, 15, 0.82)` | `rgba(18, 18, 18, 0.82)` |
| `--line` | `#20335E` | `#104824` | `#643C08` | `#6028A0` | `#3A623A` | `#28383C` |
| `--line-strong` | `#506DA4` | `#2B7B46` | `#9C600E` | `#9646DC` | `#699469` | `#4E97D1` |
| `--text` | `#E8F8FF` | `#C8FFD6` | `#FFD68C` | `#FAECFF` | `#E0F0B0` | `#F4F7F7` |
| `--text-muted` | `#849EC8` | `#68BE80` | `#D6963C` | `#BE96E6` | `#9CB46E` | `#9EB0B4` |
| `--text-faint` | `#5C7099` | `#387C4A` | `#926429` | `#8360B2` | `#7A9062` | `#829195` |
| `--on-accent` | `#05060F` | `#00140A` | `#1A0E00` | `#120622` | `#0C160C` | `#0A131C` |
| `--accent` | `#00F5FF` | `#00FF66` | `#FFB020` | `#00F0FF` | `#B8D078` | `#4E97D1` |
| `--accent-2` | `#FF2BD6` | `#78FFA0` | `#FF8C14` | `#FF3CAC` | `#8CA858` | `#CACA6E` |
| `--accent-3` | `#966EFF` | `#3CDC78` | `#E6780A` | `#AA6EFF` | `#708C46` | `#7EAAD2` |
| `--accent-4` | `#C6FF3D` | `#BEFF5A` | `#FFD25A` | `#FFBE3C` | `#E0F0B0` | `#AAB856` |
| `--accent-strong` | `#2EF7FF` | `#2EFF82` | `#FFBE48` | `#2EF3FF` | `#C5D890` | `#6EAAD9` |
| `--focus-ring` | `#FFFFFF` | `#F2FFF5` | `#FFF6E0` | `#FFFFFF` | `#F4FFCC` | `#FFFFFF` |
| `--selection` | `#083547` | `#033C1A` | `#3F2A03` | `#19305A` | `#314527` | `#1C2731` |
| `--ok` | `#39FF88` | `#00E650` | `#FFE082` | `#50FFC8` | `#A8C468` | `#8CCB7A` |
| `--warn` | `#FFB020` | `#DCFF78` | `#FFC440` | `#FF8C3C` | `#C8DC8C` | `#D6B45A` |
| `--danger` | `#FF3B6B` | `#FF6060` | `#FF6040` | `#FF5078` | `#D37B6B` | `#E06C75` |
| `--info` | `#00F5FF` | `#00FF66` | `#FFB020` | `#00F0FF` | `#B8D078` | `#4E97D1` |
| `--ok-surface` | `#0D2E22` | `#002C10` | `#332A15` | `#1A2E3B` | `#27371D` | `#263023` |
| `--warn-surface` | `#2D2112` | `#233017` | `#33250A` | `#361B24` | `#2D3B23` | `#312C1E` |
| `--danger-surface` | `#2D0E1E` | `#291613` | `#33150A` | `#36122E` | `#2E2B1E` | `#332022` |
| `--info-surface` | `#042C35` | `#003014` | `#332205` | `#0D2B44` | `#2A3920` | `#1C2731` |

No-color tokens (`:root`): `--font-display: "Arial Black", "Avenir Next", "Segoe UI", Roboto,
system-ui, sans-serif`; `--font-body: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans",
"Helvetica Neue", Arial, sans-serif`; `--font-data: ui-monospace, "SF Mono", "SFMono-Regular",
Menlo, Consolas, "Roboto Mono", "DejaVu Sans Mono", monospace`; espaciado `--s-1..8` 4..32 px;
métricas `--radius-row:0`, `--cut-row:12px`, `--radius-plate:3px`, `--radius-sheet:4px`,
`--cut-bay:16px`, `--cut-btn:12px`, `--rail-width:4px`, `--dock-space:128px`,
`--glow: 0 0 14px -4px var(--accent)`, `--tap:44px`, `--tap-primary:48px`, `--page-max:1160px`,
`--bay-w:360px`, `--dialog-w:560px`, `--theme-dialog-w:400px`, `--dur-fast:140ms`,
`--dur-sheet:200ms`, `--ease-out:cubic-bezier(.2,.7,.2,1)`.
Contraste ya verificado (AA): texto 10.0–15.4:1, muted 5.7–8.1:1, `--line-strong` 3.02–3.69:1,
`--on-accent` sobre acentos/estados 5.86–16.2:1, texto de estado sobre su superficie ≥4.71:1.

Paleta SDL por tema (`themes.py`; `QR_LIGHT=#FFFFFF` y `QR_DARK=#000000` fijos, nunca del tema):
constantes `SD_BG, SD_GRID, SD_SCAN, SD_PANEL, SD_DEEP, SD_LINE, SD_LINE_HI, SD_TEXT, SD_MUTED,
SD_ACCENT, SD_ACCENT2, SD_PIN, SD_OK, SD_WARN, SD_DANGER` derivadas de las mismas paletas de
`roms-dashboard` (`bg, bg_grid, bg_scan, panel, panel_deep, border, border_hi, text, muted, cyan,
magenta, lime, green, amber, red`), con `SD_ACCENT2 = magenta`, `SD_PIN = lime` y los tokens
compartidos iguales a los web (`--bg`, `--bg-grid`, `--bg-scan`, `--surface`, `--line`,
`--line-strong`, `--text`, `--text-muted`, `--accent`, `--ok`, `--danger`).

### 6.2 Aplicación de tema/idioma

- `config.theme` es la fuente única; el servidor renderiza `<html data-theme="...">` y
  `meta[name=theme-color]` desde config (sin flash); el selector de Ajustes aplica al instante en
  la web vía `POST /api/config {theme}` (revierte si falla) y la QR lo toma en la próxima
  activación. `localStorage.kw_theme` solo fallback si no hay config. El cambio de tema en la web
  no repinta una pantalla QR ya abierta (la UI lo aclara).
- Idioma QR = `config.language`; idioma web = negociación por request/cookie (ver §5); Ajustes
  permite cambiar idioma de este navegador y el idioma de consola/QR (`config.language`).

## 7. Interfaz web: "La bahía neón"

### 7.1 Concepto y layout

- **Concepto:** una sola escena fuerte — la zona de agregar archivos es una **bahía/ranura de
  cartucho** con textura sutil de grilla/scanlines, silueta de cartucho pixel derivada del icono y
  labio de ranura que se ilumina al arrastrar; en táctil es una invitación compacta a elegir
  archivos. Con archivos, la bahía se colapsa a tira compacta. Las filas son **etiquetas de
  cartucho** (riel de estado 4 px, nombre + tamaño/extensión, **placa de sistema** ancha como
  control principal, estado con icono + texto, razones/warnings/acciones), sin colores por sistema
  ni tarjetas SaaS idénticas. El picker es una biblioteca de sistemas única; el dock inferior fija
  subida/progreso; ajustes/refresh/logout viven en un diálogo.
- **Móvil (<840px):** una columna, padding 16px + safe-area lateral, header (marca, espacio libre,
  botón ajustes), bahía compacta/hero si bandeja vacía, cabecera de bandeja + limpiar, tarjetas,
  dock inferior fijo con `env(safe-area-inset-bottom)` y resumen + "Subir N archivos".
- **Desktop (≥840px):** max-width 1120px, grid `minmax(280px,340px) minmax(0,1fr)` gap 24–32px,
  columna bahía sticky `top:24px`, bandeja a la derecha, mismo dock alineado al contenedor.
- **Diálogos:** un único primitivo `<dialog>`; móvil <720px bottom sheet (`max-height:
  min(86dvh,720px)` + fallback visualViewport `--vvh`), desktop ≥720px modal centrado
  (`width:min(560px,calc(100vw-32px))`, `max-height:min(80dvh,680px)`); backdrop sólido
  `--backdrop` sin blur; un solo modal a la vez. Picker máx 560px, ajustes 560px, temas 400px.
- **Tipografía:** display Arial Black stack 900 solo marca/títulos grandes/botones primarios;
  body system-ui; data monoespaciada solo PIN/tamaños/extensiones/IDs; base 16px (inputs ≥16px
  para evitar zoom iOS), supporting ≥13px; escala `--text-xs .8125rem` … `--text-display
  clamp(1.75rem,6vw,2.5rem)`, PIN `clamp(2rem,12vw,2.75rem)` letter-spacing `.22em–.26em`.
  Sin eyebrows ALL-CAPS con tracking, sin micro-labels mono, sin flechas "→" en CTAs, sin texto
  con gradiente; nombres de archivo `overflow-wrap:anywhere`; nombres de sistema wrap a 2 líneas.
- **Componentes:** header con marca `///`, espacio libre, botón ajustes (icono+label accesible);
  drop bay clickable/teclado con `<input type=file multiple>` real (no drag-only; texto táctil
  "Toca para elegir archivos o suelta acá", `accept` no restrictivo, botón "Elegir archivos");
  tarjetas con placa de sistema (botón grande con `aria-haspopup="dialog"`, nombre + id/extensión),
  estado con icono+texto+riel+superficie tintada (nunca solo color), `<progress>` nativo y
  porcentaje, warnings/razones como oraciones bajo el control, acciones Reemplazar/Omitir/
  Reintentar/Reintentar movimiento; dock con resumen de listos/atención/progreso total y botón
  primario "Subir N archivos" (deshabilitado sin listos/offline/busy), `aria-busy` y texto de
  motivo; estado vacío con invitación; banner offline y página offline (ver §7.4).

### 7.2 Selector de sistemas compartido

- Un solo `<dialog id="system-picker">` (bottom sheet móvil / modal desktop), sin `<select>` por
  fila ni catálogo oculto. Se abre desde la placa de sistema (o cambio post-subida); título "Elegir
  sistema" + contexto "Para {archivo}".
- Datos: `/api/systems` (`id/name/extensions`) + candidatos de la fila + recientes
  (`localStorage.kw_recent_systems`, máx 5, validados). Alias estáticos validados contra IDs
  instalados: `snes/super nintendo/super nes/sfc`, `nes/famicom/fc`, `ps1/psx/playstation`,
  `megadrive/genesis/mega drive/md`, `pce/tg16/turbografx/pc engine`,
  `gb/gameboy/dmg`, `gbc`, `gba`, `n64`, `dreamcast/dc`, `saturn`, `neogeo/neo geo`, `fds`,
  `pokemon` (vía name con folding), extensiones (`.zip`, `.sfc`, etc.).
- Búsqueda: NFKD sin diacríticos, `toLocaleLowerCase(locale)`, separadores `_ - / + . &`→espacio,
  forma compacta sin espacios, tokens AND sobre name/id/alias/extensiones; ranking exacto >
  prefijo > inicio de palabra > subcadena > solo extensión; desempate sugeridos, recientes,
  `Intl.Collator` por nombre. Sin query: secciones `Automático` (solo donde aplica: filas archivo
  auto), `Sugeridos` (máx 5 + línea "N sistemas aceptan este archivo; muestra 5"), `Recientes`
  (máx 5, dedupe), `Todos los sistemas` A-Z; con query lista plana rankeada con chip "Sugerido";
  cada sistema aparece una sola vez. Sin resultados: mensaje + "Limpiar búsqueda"/"Ver todos".
- ARIA: input `role="combobox"` `aria-expanded="true"` `aria-controls="system-listbox"`
  `aria-autocomplete="list"` `aria-activedescendant`; listbox `role="listbox"` con opciones
  `role="option"` IDs estables; `aria-selected="true"` solo en el actual; hover/activo por
  `aria-activedescendant` + clase `.is-active`; grupos con `role="group"`/labels; contador en
  `role="status" aria-live="polite"`; foco al input al abrir; teclas ↑↓/Home/End/PageUp/PageDown/
  Enter/Escape, IME (`isComposing`, keyCode 229) ignorado; Tab atrapado dentro del diálogo; click
  en opción selecciona; backdrop/Escape/back cierran sin cambio; foco restaurado a la placa.
- Historial/scroll: `history.pushState` al abrir, `popstate` cierra sin seleccionar, `history.back`
  guardado al cerrar; `html.modal-open` con `overflow:hidden` y body fijo preservando `--scroll-y`
  (CSSOM `style.setProperty`, nunca `setAttribute('style')`); `overscroll-behavior:contain`;
  `visualViewport` → `--vvh` en iOS; `viewport-fit=cover, interactive-widget=resizes-content`;
  targets 44–56px; sin animación con `prefers-reduced-motion`.
- Opción `Automático` solo en filas de archivo no deterministas; `allowAuto=false` en error de
  archivo/unknown determinista; al elegir sistema concreto en fila no colocada: `choice` explícito
  `origin:"user"`, `listo`, recents, propagación a compañeros enlazados; en fila colocada:
  `moviendo`; en conflicto: cambia target y vuelve a `listo`; en `error-mover`: reintenta mover.

### 7.3 Login PIN, ajustes y estados offline

- **Login solo si PIN activo:** `/api/auth` decide; con PIN off no hay flash de login ni logout.
  Pantalla de emparejamiento centrada (máx 420px) con marca, selector de idioma (cookie `kw_lang`,
  sin `/api/config`), título "Conecta con tu consola", input PIN grande único (`type=text
  inputmode=numeric pattern="[0-9]{6}" autocomplete=one-time-code enterkeyhint=go`, sin
  `maxlength`), botón "Entrar", hint y error `role=alert`/`aria-invalid`, instrucción "En la
  consola, abre Tools → KNULLI WebDrop: el PIN de 6 cifras aparece debajo del código QR. También
  puedes escanear el QR." Sin mencionar token. El tema de la pantalla de login es el de
  `config.theme` renderizado por el servidor (no hay selector de tema pre-login). Estados: 403 PIN
  incorrecto (focus/select), 429 con cooldown `Retry-After`, 400 inválido, red caída (mensaje
  offline con instrucciones), sesión expirada (aviso persistente + filas conservadas, cola
  detenida, filas en vuelo a error con reintento), logout solo con PIN on y no busy. Auto-submit a
  los 6 con guarda/AbortController; no loop.
- **Ajustes (diálogo):** secciones en orden Idioma, Tema, Seguridad, Servidor, Sesión.
  - Idioma: radio `Español`/`English` (nombres nativos, `lang`) para **este navegador**: escribe
    `kw_lang`, aplica en vivo a la web (`html.lang`, re-render de filas/avisos desde descriptores)
    y no toca `config.json`. Además selector "Idioma de consola y QR" que escribe
    `config.language` (aplica a la QR en la próxima activación; no cambia `kw_lang` ni repinta
    este navegador).
  - Tema: grilla de 6 tarjetas con swatch + nombre + check; aplica al instante vía `POST
    /api/config {theme}`; `data-theme` en `<html>`, `meta theme-color`; fallback `cyberpunk`.
  - Seguridad: switch "Pedir PIN al conectar" con confirmación inline (texto de advertencia al
    activar/desactivar), guarda `POST /api/config {pin_enabled}`, aplica en la próxima activación
    (nota visible); deshabilitado mientras hay subidas/movimientos; cuando PIN off muestra aviso
    permanente de LAN abierta. Con PIN on, requiere sesión.
  - Servidor (solo lectura): estado "Activo mientras KNULLI WebDrop esté abierto en la consola",
    puerto numérico de `/api/status`, nota "El puerto se configura en el archivo de configuración
    de la consola; reinicia la app para aplicarlo", botón "Recargar lista de juegos" con estado
    (deshabilitado busy). Sin editor de puerto, sin detener servidor, sin switch always-on.
  - Sesión: "Cerrar sesión en este dispositivo" solo si PIN on + sesión; deshabilitado busy.
  - Footer "Listo" cierra sin guardar; cambios ya aplicados; foco restaurado a Ajustes.
- **Offline:** en boot, si `/api/auth`/`/api/status` falla: vista offline con marca,
  idioma/tema, mensaje "Sin conexión con la consola. Comprueba que esté encendida y en la misma
  red Wi-Fi. Para activar WebDrop, abre Tools → KNULLI WebDrop en la consola. El servidor se apaga
  cuando cierras esa pantalla." + Reintentar (sin loop; opcional re-chequear al volver visible).
  En sesión: banner persistente arriba de la bahía, deshabilita dock/placas/limpiar/ajustes/
  logout, convierte en vuelo a error/error-mover, conserva filas; Reintentar refresca
  status/systems/free; no reanuda subidas automáticamente. La página no hace polling de
  keepalive.

### 7.4 Accesibilidad, iPhone/Android, CSP y estáticos

- WCAG 2.2 AA: contraste por tema (ya calculado), foco visible 3px nunca recortado (clip-path en
  pseudo-elementos), `prefers-reduced-motion`, regiones vivas centrales/por fila, landmarks,
  diálogos etiquetados, targets 44–56px, reflow sin scroll horizontal a 320px/200%, estado no solo
  por color (icono+texto+riel), `aria-busy` en dock/queue, nombres accesibles en placas/botones,
  `lang` en opciones de idioma.
- iOS Safari/Android Chrome: `viewport-fit=cover`, `interactive-widget=resizes-content`, `100dvh`
  con fallback `vh`, safe areas, `<dialog>` nativo + fallback overlay `role=dialog aria-modal`
  con trap manual para navegadores viejos (base iOS ≥15.4), back gesture/Android hardware back vía
  history, scroll lock iOS, 16px inputs, teclado virtual (visualViewport), sin hover-only, sin
  drag-only, `Blob.slice` async para ZIP, `Intl` disponible.
- CSP estricto: sin scripts/estilos inline ni `style=`/`on*`; `data:` y recursos externos
  prohibidos; gradientes CSS y SVG inline en HTML permitidos si no violan CSP (sin `style`
  inline); `<progress>` nativo; DOM con `createElement`/`textContent`; CSSOM `setProperty` solo
  para `--vvh`/`--scroll-y`; fuentes solo del sistema.
- Estáticos nuevos: `/zip.js`, `/i18n.js`, `/themes.css`, `/favicon.ico` (si se agrega icono);
  alta en `STATIC_FILES`/`STATIC_ROUTES`/`_is_public`/`_serve_static` y en `_PageHandler` de
  `tests/test_web.py`. `web/index.html` plantilla renderizada por locale; `themes.css` separado o
  tokens en `app.css` (decisión de implementador, con test de paridad contra `themes.py`).
- `core.js` opcional recomendado para lógica pura testeable (alias/ranking, sanitizador PIN,
  i18n/format) si el equipo quiere tests Node; no obligatorio.

## 8. Pruebas, aceptación y verificación

### 8.1 Estrategia

- TDD: escribir tests rojos antes de cada cambio. Suite `unittest` stdlib; Node/Chrome solo dev.
- Tests nuevos/actualizados:
  - `tests/test_config.py`: defaults, validación estricta (bool no es int, puerto 0/1023/65536/
    1234, schema, tipos), JSON corrupto/no-objeto, claves desconocidas preservadas, fallback
    language/theme con warning, escritura atómica, `config show`/`set-port`, precedencia.
  - `tests/test_lifecycle.py`: subproceso real con state/roms/runtime/log temporales: bind antes
    de QR (fake screen), cierre por botón/timeout/SIGINT/SIGTERM apaga servidor, libera puerto,
    borra pid/lock, limpia staging, sin hijos huérfanos; bind ocupado ⇒ pantalla error/sin QR/exit
    1; config inválida; muerte del hilo HTTP cierra pantalla; lock de segunda instancia; `--check`;
    aborto de subida activa sin `.part`/ROM parcial; fallo SDL publica error y no deja servidor;
    migración instalador detiene servicio viejo.
  - `tests/test_main.py`: generación PIN 6 dígitos con ceros iniciales (RNG inyectado), sin
    archivos PIN/sesión/token, borrado/ignorado token legacy, `display_host`, señales.
  - `tests/test_server.py`: PIN off público (sin cookie/token; `/api/login` 400 auth_disabled;
    `?token=`/`kw_token` ignorados); PIN on login `pin=`, cookie `kw_session` opaca ≥128 bits
    HttpOnly/SameSite sin Max-Age/Secure, 403 invalid_pin, 429 rate_limited + Retry-After, global
    pin_locked, IPv6 /64, éxito limpia ventana IP, sesión expirada/revocada/logout, `GET /?pin=`
    302/cookie/markers, `/api/auth`, `/healthz`; rate limiter con reloj inyectable y concurrencia;
    `/api/config` GET/POST, whitelist, rechazo port/claves/tipos, restart_required, CSRF
    Origin/Sec-Fetch-Site/Content-Type, errores i18n ES/EN; estáticos nuevos/CSP.
  - `tests/test_classify.py`, `test_classify_file.py`, `test_archives.py`: códigos de error,
    candidatos vacíos en ArchiveError, robustez Unicode/NotImplemented/flags cifrado/topes 7z,
    `classify_inner_names` vs `classify_file`, advertencias de contenedor, `to_json` aditivo.
  - `tests/test_server.py` classify: `names` legado + `files` entries/error/total_entries,
    validación 400, límites 1 MiB/500/5000/4096/2 MiB/20k, chunking cliente, fallback name-only.
  - `tests/test_zipjs.py`: Node `require` de `web/zip.js` contra oráculo Python `inner_names`:
    fixtures planos, dirs/metadata, duplicados, ZIP64, data descriptor, cifrado, CP437, UTF-8
    inválido, 0x7075, comentarios/tráiler, SFX, corrupto, vacío, >5000, nombres largos, offsets
    malos, fake file con slices acotados; fuzz/seeded corpus; fallback `unsupported`.
  - `tests/test_web.py`: no-inline/CSP ampliado, paridad catálogos ES/EN, `<html lang>`, negociación
    q-values, cambio en vivo sin perder filas, login PIN on/off, picker (búsqueda, alias, ranking,
    teclado, ARIA, foco, back, scroll lock, sin `<option>` gigante), estados de fila, guardas
    busy, offline, temas (data-theme, contraste, 6 temas), viewport móvil/iPhone UA, 0 errores
    CSP/consola, rendimiento 185 sistemas, screenshots dev.
  - `tests/test_qrscreen.py`: layout 640×480 y 320×240 × 6 temas × 2 idiomas × PIN on/off × v1–v10
    (módulo ≥5 px a 640, tarjeta `(N+8)*module`, centrado, sin solapamientos, tarjeta solo blanco
    puro/negro puro, quiet zone intacta, colores de tema solo fuera de tarjeta, placa PIN, glifos
    completos, strings entran); fake SDL `Screen` open/run/close; build_url plano vs pin; fallback.
  - `tests/test_ops.py`: launcher sin servicio, sin `service/knulliwebdrop` instalado/habilitado,
    migración (stop viejo, quitar `system.services`, borrar service/token, preservar/migrar
    `PORT`), rsync excluye config/token/staging, `--port` escribe config vía helper, reinstall
    preserva config, `--check`, salida URL/instrucciones sin token/PIN, uninstall detiene app viva
    verificada, README actualizado.
  - Tests viejos a actualizar/eliminar: `<option value="snes">`, login form hidden, labels
    españolas exactas, salida QR de dos líneas, geometría 360×360, tokens `FAKE-TOKEN`/
    `OLD-TOKEN`/`test-token-123`, URLs `?token=`, puerto 8080 fijo en service/launcher, polling
    `/`, asserts de strings españoles exactos (pasar a códigos/params + ES/EN).
- Gates:
  - Dev: suite completa con Node/Chrome/7zr, **0 skips**, 0 fallos/errores; `node --check` de
    todos los JS; ZIP oracle/fuzz; Chrome real con servidor real; screenshots revisadas; git
    limpio.
  - Consola Python 3.12.8: suite completa 0 fallos/errores, solo skips documentados de Node/Chrome
    (nunca usarlos como prueba de UI/JS); integración 7zr debe correr.
  - Consola real + teléfonos: checklist firmado con versiones de dispositivo/navegador; escaneo QR
    con cámara iPhone y Android (6 temas, con/sin PIN, 15–40 cm), PIN login, subida, ES, exFAT;
    medición RSS/hilos/fds mientras app abierta y verificación de proceso/puerto/pid/lock/staging
    al cerrar; migración desde v1; limpieza antes/después de `/userdata/roms` y `gamelist.xml`.
- Evidencia: cada comportamiento nuevo con test rojo→verde (y mutación/reversión dirigida cuando
  aplique); reporte final con conteos/comandos exactos y lista explícita de lo no verificado.

## 9. Decisiones tomadas por el orquestador (para revisar)

- Servicio de arranque eliminado del repo/instalación; headless `-m knulli_webdrop` solo dev/SSH.
- `config.json` default: `port=8080`, `pin_enabled=false`, `language="es"`, `theme="cyberpunk"`;
  `theme` es global (web y QR siguiente activación), idioma web por dispositivo, idioma QR por
  config.
- Endpoint de ajustes: `GET/POST /api/config` (reemplaza el borrador `/api/settings`); `GET
  /api/auth` público; `/api/status` protegido cuando PIN on.
- Campos estructurados aditivos (`code/params`, `reason_code/reason_params`, `warnings_meta`) en
  classify/upload/errores, incluido `names` legado; se actualizan tests exactos y README.
- En modo Tools sin SDL: error localizado en ES messagebox + cierre de servidor + exit 1 (sin
  fallback headless); `--print-only`/`--png` solo dev/test.
- Español neutro (`tú`), sin voseo; default `es`; web detecta `Accept-Language` antes que config.
- Fuente QR compuesta de 10 filas (3 de cabeza + 7 base) con pitch 11 (reemplaza boceto de 8).
- Sin TTL de PIN dentro de la activación; rate limit 5 fallos/IP/5min y 10 globales por activación.
- `clearRows` preserva filas `subiendo`/`moviendo`; logout/limpiar con guarda busy.
- Pre-login: idioma por cookie `kw_lang` (público), tema de login renderizado desde
  `config.theme` (sin selector de tema pre-login ni acceso a `/api/config`).
- `POST /api/config {language}` cambia consola/QR (próxima activación) y fallback web, sin tocar
  `kw_lang`; el idioma de este navegador es solo cookie `kw_lang`.
- Dirección LAN recalculada cada ~2 s en la pantalla; sin red ⇒ pantalla "Sin conexión Wi-Fi";
  cambio de IP ⇒ repintar QR con la URL nueva; el servidor sigue bindeado.
- Conflicto en `/api/move` (409): `error-mover` con motivo y solo "Elegir otro sistema"; sin
  overwrite ni retry al mismo destino.

## 10. Queda para quien implemente

- Nombres exactos de funciones/archivos, orden de tareas y desglose de commits están en el plan de
  implementación (`docs/superpowers/plans/...`).
- Catálogo completo de claves ES/EN y copy final (los informes de diseño en
  `/tmp/opencode/kw/design-inputs/` tienen inventarios y ejemplos; el plan debe fijar la lista
  definitiva y el test de paridad).
- Fixtures binarios ZIP/ZIP64/CP437/cifrado y corpus fuzz.
- Verificación física en consola/teléfonos y medición real de memoria.
