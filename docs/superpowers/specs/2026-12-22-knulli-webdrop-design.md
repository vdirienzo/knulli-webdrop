# knulli-webdrop — diseño

Fecha: 2026-12-22. Estado: aprobado en conversación ("conectate y hace todo el trabajo").

## Intención

Subir ROMs desde el móvil o el PC a una consola KNULLI por Wi-Fi, sin cables ni SMB, y que cada
archivo caiga solo en la carpeta del sistema que le corresponde. El usuario arrastra archivos a una
página web y la consola los coloca en `/userdata/roms/<sistema>/`.

## Objetivos

- Arrastrar archivos a una página servida por la propia consola y verlos aparecer en
  EmulationStation sin reiniciar nada.
- Clasificación automática: la tabla extensión → sistemas sale del `es_systems.cfg` de la consola
  (nunca una lista fija); los `.zip` y `.7z` se miran por dentro; un puñado de cabeceras y una
  tabla de valores por defecto resuelven las extensiones compartidas.
- Siempre se puede elegir el sistema a mano: un desplegable por archivo, antes y después de subir.
- Instalación en un paso desde el PC por SSH, arranque automático con la consola y una entrada en
  Tools que muestra la URL y el token en pantalla.
- Sin dependencias: solo Python 3.12 de la consola y su librería estándar.

## No objetivos (v1)

- No extrae archivos comprimidos: si el sistema destino no acepta `.zip` (por ejemplo `psx`), avisa.
- No borra ROMs ni edita `gamelist.xml` a mano (salvo el respaldo al mover, ver más abajo).
- No reinicia EmulationStation.
- No hace scraping de imágenes ni descripciones.
- No soporta carpetas, solo archivos sueltos.
- No indexa por CRC ni consulta bases de datos en línea.

## Restricciones (medidas en la consola)

- Anbernic RG40XX-H (H700, aarch64, 973 MiB de RAM), KNULLI Scarab (Batocera 42), Python 3.12.8.
  Sin `sqlite3`; sí `zlib`, `zipfile`, `xml.etree.ElementTree`, `lzma`.
- `/userdata` es exFAT por FUSE: sin enlaces simbólicos, no distingue mayúsculas, no normaliza
  Unicode, rechaza `: ? \` y otros, clústeres de 128 KiB, 4,3 GB libres de 112 GB, escritura real
  de unos 10 MB/s.
- EmulationStation corre con `--gamelist-only`: un archivo nuevo no aparece hasta que está en
  `gamelist.xml`. Su API HTTP escucha solo en `127.0.0.1:1234` y tiene
  `POST /addgames/{sistema}` y `POST /removegames/{sistema}` (probados en la consola).
- Los puertos 80 y 8080 están libres; no hay cortafuegos.
- La raíz es de solo lectura con overlay en RAM: todo vive bajo `/userdata`.

## Enfoques considerados

1. **Servidor Python de librería estándar en la consola (elegido).** Se instala copiando una
   carpeta a `/userdata/system/tools/` y se registra como servicio de usuario de KNULLI.
2. **Binario estático (Go o Rust).** Necesita toolchain y compilación cruzada; el cuello de botella
   es el Wi-Fi y la tarjeta, no la CPU, así que no aporta nada.
3. **Aplicación en el PC que escribe por SSH o SMB.** El SMB de esta consola no escribe y obliga a
   tener el PC encendido.
4. **Lógica dentro de EmulationStation (C++).** Obliga a compilar ES.

## Decisiones

- **Runtime y arranque.** Python 3.12, un solo proceso. Servicio de usuario
  `/userdata/system/services/knulliwebdrop` habilitado con `system.services` (mecanismo oficial;
  `custom.sh` está marcado como obsoleto). Puerto 8080 por defecto.
- **Seguridad.** Token aleatorio en `<estado>/token`, cookie `HttpOnly; SameSite=Strict`, comparación
  en tiempo constante. La página no tiene scripts ni estilos en línea y se sirve con una CSP
  `default-src 'self'`. Es un servicio para una red de confianza: no está pensado para Internet.
- **Clasificación.** `SystemTable` desde `es_systems.cfg` y los `es_systems_*.cfg` del usuario.
  Después, en orden: extensión con un solo dueño (seguro) → cabecera del archivo (seguro o probable)
  → valor por defecto de la extensión (probable) → ambiguo con la lista de candidatos. Los
  valores por defecto y las cabeceras se validan contra la tabla al arrancar: si el sistema
  indicado no acepta la extensión, la regla se descarta.
- **Archivos comprimidos.** Se listan los nombres interiores sin extraer (`.zip` con `zipfile`,
  `.7z` con el `7zr` de la consola) y se clasifica por la extensión interior; si hay `.cue`, se
  mira también la cabecera del `.bin`. Si el sistema detectado no acepta el contenedor, se avisa.
- **Flujo de subida.** El archivo se recibe en una carpeta temporal, se clasifica con su
  contenido, se mueve al sistema detectado y se avisa a EmulationStation. Si el sistema elegido es
  "automático" y no se reconoce, se responde 422 y el usuario elige uno y vuelve a subirlo.
- **Cambiar de sistema.** Un desplegable por archivo; al cambiarlo, el servidor mueve el archivo y
  avisa a EmulationStation (`removegames` del sistema viejo y `addgames` del nuevo).
- **EmulationStation.** `addgames` para altas; `removegames` para bajas tras un movimiento (el
  archivo ya no está en la ruta vieja, así que la API no borra nada). Si la API no responde, la
  subida se considera correcta y la página lo dice: el juego aparecerá tras un rescaneo.
- **Interfaz.** Una página: zona de arrastre, tabla con archivo, tamaño, sistema (desplegable),
  estado y barra de progreso. Los archivos con el mismo nombre base y extensión compañera
  (`.cue`/`.bin`/`.img`/`.m3u`…) se enlazan. La página recuerda la última elección por extensión.
- **Pruebas.** `unittest` de librería estándar, con un `es_systems.cfg` de recorte; la misma suite
  corre en el PC y en la consola.

## Queda para quien implemente

Los nombres de funciones, las rutas de la API, las tablas de cabeceras y valores por defecto, los
casos de prueba y el orden de las tareas están en el plan de implementación.

## Añadido (2026-12-22): pantalla con código QR en la consola

El enlace largo (`http://<ip>:8080/?token=...`) no se escribe en pantalla: la entrada de Tools
abre una pantalla completa con un código QR que el móvil escanea con la cámara y abre la página
directamente. Se cierra con cualquier botón o tecla.

- El código QR se genera en Python puro (sin `qrencode` ni librerías): `knulli_webdrop/qr.py`,
  modo byte, nivel de corrección M (L si no cabe), versiones 1–10.
- La pantalla se dibuja con la libSDL2 que ya trae KNULLI (`ctypes`), igual que `roms-dashboard`:
  lienzo 640x480 con tarjeta blanca, QR en negro y un pie en español.
- Si SDL no está disponible, se vuelve al comportamiento anterior: imprime la dirección y la envía
  al cuadro de mensaje de EmulationStation.
- `tools/show_url.py` pasa a ser un lanzador fino que importa el paquete desde la carpeta de la app.
