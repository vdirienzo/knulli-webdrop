/* Bounded browser ZIP central-directory parser (no DOM, network, timers or code generation). */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module !== null && module.exports) {
    module.exports = api;
  } else {
    root.KWZip = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var ERROR_CODES = Object.freeze({
    CORRUPT: "corrupt",
    ENCRYPTED: "encrypted",
    EMPTY: "empty",
    TOO_MANY: "too_many",
    TOO_LARGE: "too_large",
    UNSUPPORTED: "unsupported",
  });

  var DEFAULTS = Object.freeze({
    maxEntries: 5000,
    maxNameBytes: 4096,
    maxTotalNameBytes: 2 * 1024 * 1024,
    maxDirectoryBytes: 8 * 1024 * 1024,
    chunkSize: 64 * 1024,
  });

  var MAX_CHUNK_SIZE = 64 * 1024;
  var MAX_EXTRACT_VERSION = 63;
  var ENCRYPTED_FLAGS = 0x1 | 0x40 | 0x2000;
  var EOCD_SIG = 0x06054b50;
  var ZIP64_LOCATOR_SIG = 0x07064b50;
  var ZIP64_EOCD_SIG = 0x06064b50;
  var CENTRAL_SIG = 0x02014b50;
  var END_RECORD_SIZE = 22;
  var ZIP64_LOCATOR_SIZE = 20;
  var ZIP64_EOCD_SIZE = 56;
  var MAX_COMMENT_SEARCH = 65557;
  var TAIL_SIZE = MAX_COMMENT_SEARCH + 76; // 65633

  var METADATA_NAMES = new Set([".ds_store", "thumbs.db", "desktop.ini"]);

  // CP437 mapping for bytes 0x80..0xFF (generated from Python's cp437 codec).
  var CP437_HIGH =
    "\u00c7\u00fc\u00e9\u00e2\u00e4\u00e0\u00e5\u00e7\u00ea\u00eb\u00e8\u00ef\u00ee\u00ec\u00c4\u00c5\u00c9\u00e6\u00c6\u00f4\u00f6\u00f2\u00fb\u00f9\u00ff\u00d6\u00dc\u00a2\u00a3\u00a5\u20a7\u0192\u00e1\u00ed\u00f3\u00fa\u00f1\u00d1\u00aa\u00ba\u00bf\u2310\u00ac\u00bd\u00bc\u00a1\u00ab\u00bb\u2591\u2592\u2593\u2502\u2524\u2561\u2562\u2556\u2555\u2563\u2551\u2557\u255d\u255c\u255b\u2510\u2514\u2534\u252c\u251c\u2500\u253c\u255e\u255f\u255a\u2554\u2569\u2566\u2560\u2550\u256c\u2567\u2568\u2564\u2565\u2559\u2558\u2552\u2553\u256b\u256a\u2518\u250c\u2588\u2584\u258c\u2590\u2580\u03b1\u00df\u0393\u03c0\u03a3\u03c3\u00b5\u03c4\u03a6\u0398\u03a9\u03b4\u221e\u03c6\u03b5\u2229\u2261\u00b1\u2265\u2264\u2320\u2321\u00f7\u2248\u00b0\u2219\u00b7\u221a\u207f\u00b2\u25a0\u00a0";

  var utf8Decoder = null;
  var crcTable = null;

  function zipError(code, detail) {
    var error = new Error(detail || code);
    error.__kwzipCode = code;
    return error;
  }

  function fail(code, detail) {
    throw zipError(code, detail);
  }

  function u16(bytes, offset) {
    return bytes[offset] | (bytes[offset + 1] << 8);
  }

  function u32(bytes, offset) {
    return (
      (bytes[offset] |
        (bytes[offset + 1] << 8) |
        (bytes[offset + 2] << 16) |
        (bytes[offset + 3] << 24)) >>>
      0
    );
  }

  function readSafeU64(bytes, offset) {
    var lo = u32(bytes, offset);
    var hi = u32(bytes, offset + 4);
    var value = hi * 4294967296 + lo;
    if (!Number.isSafeInteger(value)) {
      fail(ERROR_CODES.UNSUPPORTED, "ZIP64 value exceeds safe integer range");
    }
    return value;
  }

  function sanitizeNul(text) {
    var nul = text.indexOf("\0");
    return nul >= 0 ? text.slice(0, nul) : text;
  }

  function filteredBase(entry) {
    var normalized = entry.split("\\").join("/");
    if (
      normalized.length > 0 &&
      normalized.charAt(normalized.length - 1) === "/"
    ) {
      return null;
    }
    if (normalized.indexOf("__MACOSX/") !== -1) {
      return null;
    }
    var slash = normalized.lastIndexOf("/");
    var base = slash >= 0 ? normalized.slice(slash + 1) : normalized;
    if (base.slice(0, 2) === "._") {
      return null;
    }
    if (METADATA_NAMES.has(base.toLowerCase())) {
      return null;
    }
    return base;
  }

  function baseNames(rawNames) {
    if (!rawNames || typeof rawNames.length !== "number") {
      return [];
    }
    var names = [];
    var seen = new Set();
    for (var i = 0; i < rawNames.length; i += 1) {
      var raw = rawNames[i];
      if (typeof raw !== "string") {
        continue;
      }
      var base = filteredBase(sanitizeNul(raw));
      if (base !== null && !seen.has(base)) {
        seen.add(base);
        names.push(base);
      }
    }
    return names;
  }

  function getCrcTable() {
    if (crcTable !== null) {
      return crcTable;
    }
    var table = new Array(256);
    for (var n = 0; n < 256; n += 1) {
      var c = n;
      for (var k = 0; k < 8; k += 1) {
        c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      }
      table[n] = c >>> 0;
    }
    crcTable = table;
    return table;
  }

  function crcInputToBytes(input) {
    if (input instanceof Uint8Array) {
      return input;
    }
    if (typeof ArrayBuffer !== "undefined") {
      if (input instanceof ArrayBuffer) {
        return new Uint8Array(input);
      }
      if (ArrayBuffer.isView(input)) {
        return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
      }
    }
    if (typeof input === "string") {
      if (typeof TextEncoder !== "undefined") {
        return new TextEncoder().encode(input);
      }
      var encoded = [];
      for (var i = 0; i < input.length; i += 1) {
        var code = input.charCodeAt(i);
        if (code < 0x80) {
          encoded.push(code);
        } else if (code < 0x800) {
          encoded.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
        } else if (code >= 0xd800 && code <= 0xdbff && i + 1 < input.length) {
          var next = input.charCodeAt(i + 1);
          if (next >= 0xdc00 && next <= 0xdfff) {
            var cp = 0x10000 + ((code - 0xd800) << 10) + (next - 0xdc00);
            encoded.push(
              0xf0 | (cp >> 18),
              0x80 | ((cp >> 12) & 0x3f),
              0x80 | ((cp >> 6) & 0x3f),
              0x80 | (cp & 0x3f)
            );
            i += 1;
            continue;
          }
          encoded.push(
            0xe0 | (code >> 12),
            0x80 | ((code >> 6) & 0x3f),
            0x80 | (code & 0x3f)
          );
        } else {
          encoded.push(
            0xe0 | (code >> 12),
            0x80 | ((code >> 6) & 0x3f),
            0x80 | (code & 0x3f)
          );
        }
      }
      return Uint8Array.from(encoded);
    }
    if (input && typeof input.length === "number") {
      return Uint8Array.from(input);
    }
    throw new TypeError("crc32 expects bytes");
  }

  function crc32(input) {
    var data = crcInputToBytes(input);
    var table = getCrcTable();
    var crc = 0xffffffff;
    for (var i = 0; i < data.length; i += 1) {
      crc = (table[(crc ^ data[i]) & 0xff] ^ (crc >>> 8)) >>> 0;
    }
    return (crc ^ 0xffffffff) >>> 0;
  }

  function utf8ByteLength(text) {
    var bytes = 0;
    for (var i = 0; i < text.length; i += 1) {
      var code = text.charCodeAt(i);
      if (code < 0x80) {
        bytes += 1;
      } else if (code < 0x800) {
        bytes += 2;
      } else if (code >= 0xd800 && code <= 0xdbff) {
        if (i + 1 < text.length) {
          var next = text.charCodeAt(i + 1);
          if (next >= 0xdc00 && next <= 0xdfff) {
            bytes += 4;
            i += 1;
            continue;
          }
        }
        bytes += 3;
      } else {
        bytes += 3;
      }
    }
    return bytes;
  }

  function decodeUtf8Strict(bytes) {
    if (utf8Decoder === null) {
      utf8Decoder = new TextDecoder("utf-8", {
        fatal: true,
        ignoreBOM: true,
      });
    }
    try {
      return utf8Decoder.decode(bytes);
    } catch (error) {
      fail(ERROR_CODES.CORRUPT, "invalid UTF-8 name");
    }
  }

  function decodeCp437(bytes) {
    var length = bytes.length;
    var ascii = true;
    for (var i = 0; i < length; i += 1) {
      if (bytes[i] >= 0x80) {
        ascii = false;
        break;
      }
    }
    if (ascii) {
      var asciiOut = "";
      var block = 0x8000;
      for (var start = 0; start < length; start += block) {
        var end = Math.min(length, start + block);
        asciiOut += String.fromCharCode.apply(null, bytes.subarray(start, end));
      }
      return asciiOut;
    }
    var chars = new Array(length);
    for (var j = 0; j < length; j += 1) {
      var byte = bytes[j];
      chars[j] =
        byte < 0x80 ? String.fromCharCode(byte) : CP437_HIGH.charAt(byte - 0x80);
    }
    return chars.join("");
  }

  function parseExtraFields(extra, rawNameCrc, state) {
    var pos = 0;
    var length = extra.length;
    while (length - pos >= 4) {
      var fieldId = u16(extra, pos);
      var fieldLen = u16(extra, pos + 2);
      pos += 4;
      if (fieldLen > length - pos) {
        fail(ERROR_CODES.CORRUPT, "truncated extra field");
      }
      if (fieldId === 0x0001) {
        var dataPos = pos;
        var dataEnd = pos + fieldLen;
        if (state.uncompSize === 0xffffffff) {
          if (dataEnd - dataPos < 8) {
            fail(ERROR_CODES.CORRUPT, "truncated ZIP64 extra field");
          }
          state.uncompSize = 0;
          dataPos += 8;
        }
        if (state.compSize === 0xffffffff) {
          if (dataEnd - dataPos < 8) {
            fail(ERROR_CODES.CORRUPT, "truncated ZIP64 extra field");
          }
          state.compSize = 0;
          dataPos += 8;
        }
        if (state.localOffset === 0xffffffff) {
          if (dataEnd - dataPos < 8) {
            fail(ERROR_CODES.CORRUPT, "truncated ZIP64 extra field");
          }
          state.localOffset = 0;
          dataPos += 8;
        }
      } else if (fieldId === 0x7075) {
        if (fieldLen < 5) {
          fail(ERROR_CODES.CORRUPT, "malformed 0x7075 extra field");
        }
        var version = extra[pos];
        var fieldCrc = u32(extra, pos + 1);
        if (version === 1 && fieldCrc === rawNameCrc) {
          var unicodeName = decodeUtf8Strict(
            extra.subarray(pos + 5, pos + fieldLen)
          );
          if (unicodeName.length > 0) {
            state.name = unicodeName;
          }
        }
      }
      pos += fieldLen;
    }
  }

  function optionNumber(value, fallback, minimum) {
    if (
      typeof value === "number" &&
      Number.isFinite(value) &&
      value >= minimum
    ) {
      return Math.floor(value);
    }
    return fallback;
  }

  function normalizeOptions(options) {
    var source = options && typeof options === "object" ? options : {};
    var chunkSize = optionNumber(source.chunkSize, DEFAULTS.chunkSize, 1);
    if (chunkSize > MAX_CHUNK_SIZE) {
      chunkSize = MAX_CHUNK_SIZE;
    }
    return {
      maxEntries: optionNumber(source.maxEntries, DEFAULTS.maxEntries, 0),
      maxNameBytes: optionNumber(source.maxNameBytes, DEFAULTS.maxNameBytes, 0),
      maxTotalNameBytes: optionNumber(
        source.maxTotalNameBytes,
        DEFAULTS.maxTotalNameBytes,
        0
      ),
      maxDirectoryBytes: optionNumber(
        source.maxDirectoryBytes,
        DEFAULTS.maxDirectoryBytes,
        0
      ),
      chunkSize: chunkSize,
    };
  }

  async function sliceBytes(file, start, end) {
    var sliced = file.slice(start, end);
    if (sliced && typeof sliced.arrayBuffer === "function") {
      var buffer = await sliced.arrayBuffer();
      return new Uint8Array(buffer);
    }
    if (typeof ArrayBuffer !== "undefined") {
      if (sliced instanceof ArrayBuffer) {
        return new Uint8Array(sliced);
      }
      if (ArrayBuffer.isView(sliced)) {
        return new Uint8Array(
          sliced.buffer,
          sliced.byteOffset,
          sliced.byteLength
        );
      }
    }
    throw new TypeError("slice() did not return binary data");
  }

  async function readRange(file, size, start, length, tail, tailStart) {
    if (start < 0 || length < 0 || start + length > size) {
      fail(ERROR_CODES.CORRUPT, "range outside file");
    }
    if (
      tail &&
      start >= tailStart &&
      start + length <= tailStart + tail.length
    ) {
      return tail.subarray(start - tailStart, start - tailStart + length);
    }
    var bytes = await sliceBytes(file, start, start + length);
    if (bytes.length < length) {
      fail(ERROR_CODES.CORRUPT, "short read");
    }
    if (bytes.length > length) {
      return bytes.subarray(0, length);
    }
    return bytes;
  }

  function createCursor(file, startDir, cdSize, chunkSize) {
    var end = startDir + cdSize;
    var pos = startDir;
    var buffer = new Uint8Array(0);

    async function ensure(count) {
      if (count < 0 || end - pos < count) {
        fail(ERROR_CODES.CORRUPT, "truncated central directory");
      }
      while (buffer.length < count) {
        var chunkStart = pos + buffer.length;
        var remaining = end - chunkStart;
        if (remaining <= 0) {
          fail(ERROR_CODES.CORRUPT, "truncated central directory");
        }
        var toRead = Math.min(chunkSize, remaining);
        var fetched = await sliceBytes(file, chunkStart, chunkStart + toRead);
        if (!fetched || fetched.length === 0) {
          fail(ERROR_CODES.CORRUPT, "empty read from central directory");
        }
        var take = fetched;
        if (fetched.length > toRead) {
          take = fetched.subarray(0, toRead);
        }
        if (buffer.length === 0) {
          buffer = take;
        } else {
          var merged = new Uint8Array(buffer.length + take.length);
          merged.set(buffer, 0);
          merged.set(take, buffer.length);
          buffer = merged;
        }
      }
    }

    return {
      get pos() {
        return pos;
      },
      async read(count) {
        await ensure(count);
        var out = buffer.subarray(0, count);
        buffer = buffer.subarray(count);
        pos += count;
        return out;
      },
      skip(count) {
        if (count < 0 || end - pos < count) {
          fail(ERROR_CODES.CORRUPT, "truncated central directory");
        }
        if (count <= buffer.length) {
          buffer = buffer.subarray(count);
        } else {
          buffer = new Uint8Array(0);
        }
        pos += count;
      },
    };
  }

  async function parseCentralDirectory(file, options, startDir, cdSize) {
    var cdEnd = startDir + cdSize;
    var cursor = createCursor(file, startDir, cdSize, options.chunkSize);
    var rawCount = 0;
    var tooMany = false;
    var encrypted = false;
    var tooLarge = false;
    var totalNameBytes = 0;
    var names = [];
    var seen = new Set();

    while (cursor.pos < cdEnd) {
      var fixed = await cursor.read(46);
      if (u32(fixed, 0) !== CENTRAL_SIG) {
        fail(ERROR_CODES.CORRUPT, "bad central directory signature");
      }
      var extractVersion = u16(fixed, 6);
      var flags = u16(fixed, 8);
      var compSize = u32(fixed, 20);
      var uncompSize = u32(fixed, 24);
      var nameLen = u16(fixed, 28);
      var extraLen = u16(fixed, 30);
      var commentLen = u16(fixed, 32);
      var localOffset = u32(fixed, 42);
      var afterHeader = cursor.pos - startDir;
      if (nameLen + extraLen + commentLen > cdSize - afterHeader) {
        fail(ERROR_CODES.CORRUPT, "central record exceeds directory");
      }
      if (extractVersion > MAX_EXTRACT_VERSION) {
        fail(ERROR_CODES.CORRUPT, "unsupported extract version");
      }
      var rawName = await cursor.read(nameLen);
      var extra = await cursor.read(extraLen);
      cursor.skip(commentLen);
      rawCount += 1;
      var beyondLimit = rawCount > options.maxEntries;
      if (beyondLimit) {
        tooMany = true;
      }

      var name;
      if (flags & 0x0800) {
        name = decodeUtf8Strict(rawName);
      } else {
        name = decodeCp437(rawName);
      }
      var state = {
        name: name,
        uncompSize: uncompSize,
        compSize: compSize,
        localOffset: localOffset,
      };
      parseExtraFields(extra, crc32(rawName), state);
      name = sanitizeNul(state.name);

      if (beyondLimit) {
        continue;
      }

      var nameBytes = utf8ByteLength(name);
      if (nameBytes > options.maxNameBytes) {
        tooLarge = true;
      }
      totalNameBytes += nameBytes;
      if (totalNameBytes > options.maxTotalNameBytes) {
        tooLarge = true;
      }
      if ((flags & ENCRYPTED_FLAGS) !== 0) {
        encrypted = true;
      }

      if (!tooLarge) {
        var base = filteredBase(name);
        if (base !== null && !seen.has(base)) {
          seen.add(base);
          names.push(base);
        }
      }
    }

    return {
      tooMany: tooMany,
      rawCount: rawCount,
      encrypted: encrypted,
      tooLarge: tooLarge,
      names: names,
    };
  }

  async function inspectImpl(file, options) {
    if (
      !file ||
      typeof file.size !== "number" ||
      typeof file.slice !== "function"
    ) {
      throw new TypeError("expected a Blob-like file");
    }
    var size = file.size;
    if (!Number.isFinite(size) || size < 0 || !Number.isSafeInteger(size)) {
      throw new TypeError("invalid file size");
    }
    if (size < END_RECORD_SIZE) {
      fail(ERROR_CODES.CORRUPT, "file too small");
    }

    var tailStart = Math.max(0, size - TAIL_SIZE);
    var tailRequested = size - tailStart;
    var tail = await sliceBytes(file, tailStart, size);
    if (tail.length < tailRequested) {
      fail(ERROR_CODES.CORRUPT, "short tail read");
    }
    if (tail.length > tailRequested) {
      tail = tail.subarray(0, tailRequested);
    }

    var eocdPos = -1;
    var location = -1;
    var last = tail.length - END_RECORD_SIZE;
    if (
      last >= 0 &&
      u32(tail, last) === EOCD_SIG &&
      u16(tail, last + 20) === 0
    ) {
      eocdPos = last;
      location = size - END_RECORD_SIZE;
    } else {
      var maxCommentStart = Math.max(0, size - MAX_COMMENT_SEARCH);
      var searchStart = maxCommentStart - tailStart;
      for (var i = tail.length - 4; i >= searchStart; i -= 1) {
        if (u32(tail, i) === EOCD_SIG) {
          eocdPos = i;
          break;
        }
      }
      if (eocdPos < 0) {
        fail(ERROR_CODES.CORRUPT, "end of central directory not found");
      }
      if (tail.length - eocdPos < END_RECORD_SIZE) {
        fail(ERROR_CODES.CORRUPT, "truncated end of central directory");
      }
      location = tailStart + eocdPos;
    }

    var diskNumber = u16(tail, eocdPos + 4);
    var cdStartDisk = u16(tail, eocdPos + 6);
    var cdSize = u32(tail, eocdPos + 12);
    var cdOffset = u32(tail, eocdPos + 16);
    var fromZip64 = false;

    var locatorStart = location - ZIP64_LOCATOR_SIZE;
    if (locatorStart >= 0) {
      var locator = await readRange(
        file,
        size,
        locatorStart,
        ZIP64_LOCATOR_SIZE,
        tail,
        tailStart
      );
      if (u32(locator, 0) === ZIP64_LOCATOR_SIG) {
        var diskWithZip64 = u32(locator, 4);
        var reloff = readSafeU64(locator, 8);
        var totalDisks = u32(locator, 16);
        if (diskWithZip64 !== 0 || totalDisks > 1) {
          fail(ERROR_CODES.CORRUPT, "multi-disk ZIP64 archive");
        }
        var zip64Offset = location - ZIP64_LOCATOR_SIZE - ZIP64_EOCD_SIZE;
        if (zip64Offset < 0 || reloff > zip64Offset) {
          fail(ERROR_CODES.CORRUPT, "bad ZIP64 locator offset");
        }
        var extrasz = zip64Offset - reloff;
        var zrecord = await readRange(
          file,
          size,
          reloff,
          ZIP64_EOCD_SIZE,
          tail,
          tailStart
        );
        if (u32(zrecord, 0) !== ZIP64_EOCD_SIG) {
          if (reloff === zip64Offset) {
            fail(ERROR_CODES.CORRUPT, "ZIP64 EOCD not found");
          }
          extrasz = 0;
          zrecord = await readRange(
            file,
            size,
            zip64Offset,
            ZIP64_EOCD_SIZE,
            tail,
            tailStart
          );
          if (u32(zrecord, 0) !== ZIP64_EOCD_SIG) {
            fail(ERROR_CODES.CORRUPT, "ZIP64 EOCD not found");
          }
        }
        var zSize = readSafeU64(zrecord, 4);
        var zDiskNumber = u32(zrecord, 16);
        var zDiskDir = u32(zrecord, 20);
        readSafeU64(zrecord, 24); // dircount
        readSafeU64(zrecord, 32); // dircount2
        var dirSize = readSafeU64(zrecord, 40);
        var dirOffset = readSafeU64(zrecord, 48);
        if (zDiskNumber !== 0 || zDiskDir !== 0) {
          fail(ERROR_CODES.CORRUPT, "multi-disk ZIP64 archive");
        }
        if (
          !Number.isSafeInteger(dirOffset + dirSize) ||
          !Number.isSafeInteger(zSize + 12)
        ) {
          fail(ERROR_CODES.UNSUPPORTED, "ZIP64 value exceeds safe integer range");
        }
        if (
          dirOffset + dirSize !== reloff ||
          zSize + 12 !== ZIP64_EOCD_SIZE + extrasz
        ) {
          fail(ERROR_CODES.CORRUPT, "corrupt ZIP64 EOCD record");
        }
        cdSize = dirSize;
        cdOffset = dirOffset;
        location = zip64Offset - extrasz;
        fromZip64 = true;
      }
    }

    if (!fromZip64 && (diskNumber !== 0 || cdStartDisk !== 0)) {
      return { ok: false, code: ERROR_CODES.UNSUPPORTED };
    }
    if (cdSize > options.maxDirectoryBytes) {
      return { ok: false, code: ERROR_CODES.UNSUPPORTED };
    }
    var startDir = location - cdSize;
    if (
      !Number.isSafeInteger(startDir) ||
      startDir < 0 ||
      startDir + cdSize > size
    ) {
      fail(ERROR_CODES.CORRUPT, "bad central directory bounds");
    }

    var parsed = await parseCentralDirectory(file, options, startDir, cdSize);
    if (parsed.tooMany) {
      return { ok: false, code: ERROR_CODES.TOO_MANY };
    }
    if (parsed.encrypted) {
      return { ok: false, code: ERROR_CODES.ENCRYPTED };
    }
    if (parsed.tooLarge) {
      return { ok: false, code: ERROR_CODES.TOO_LARGE };
    }
    if (parsed.names.length === 0) {
      return { ok: false, code: ERROR_CODES.EMPTY };
    }
    return {
      ok: true,
      entries: parsed.names,
      totalEntries: parsed.rawCount,
    };
  }

  async function inspect(file, options) {
    try {
      var normalized = normalizeOptions(options);
      return await inspectImpl(file, normalized);
    } catch (error) {
      if (
        error &&
        typeof error === "object" &&
        typeof error.__kwzipCode === "string"
      ) {
        return { ok: false, code: error.__kwzipCode };
      }
      var detail;
      try {
        detail = String((error && error.message) || error);
      } catch (ignored) {
        detail = "unexpected error";
      }
      return { ok: false, code: ERROR_CODES.UNSUPPORTED, detail: detail };
    }
  }

  return {
    inspect: inspect,
    baseNames: baseNames,
    crc32: crc32,
    ERROR_CODES: ERROR_CODES,
  };
});
