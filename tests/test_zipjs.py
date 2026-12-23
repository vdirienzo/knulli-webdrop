"""Node-backed tests for the browser ZIP directory parser (web/zip.js)."""

import base64
import io
import json
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from knulli_webdrop import archives

NODE = shutil.which("node")
ZIP_JS = ROOT / "knulli_webdrop" / "web" / "zip.js"

DRIVER = r"""
const fs = require("fs");
const KWZip = require(process.argv[2]);
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const b64 = (s) => new Uint8Array(Buffer.from(s, "base64"));

(async () => {
  const out = {};
  for (const c of input.cases) {
    try {
      if (c.kind === "baseNames") {
        out[c.id] = { value: KWZip.baseNames(c.names) };
        continue;
      }
      if (c.kind === "crc32") {
        out[c.id] = { value: KWZip.crc32(b64(c.data_b64)) };
        continue;
      }
      if (c.kind === "errors") {
        out[c.id] = { value: KWZip.ERROR_CODES };
        continue;
      }
      if (c.kind === "umd") {
        const vm = require("vm");
        const src = fs.readFileSync(process.argv[2], "utf8");
        const sandbox = {};
        vm.createContext(sandbox);
        vm.runInContext(src, sandbox);
        out[c.id] = {
          inspectType: typeof (sandbox.KWZip && sandbox.KWZip.inspect),
          base: sandbox.KWZip ? sandbox.KWZip.baseNames(["dir/Game.nes"]) : null,
        };
        continue;
      }
      if (c.kind === "fake") {
        const suffix = Buffer.from(c.suffix_b64, "base64");
        const size = c.size;
        const suffixStart = size - suffix.length;
        const calls = [];
        const file = {
          size,
          slice(start, end) {
            calls.push([start, end]);
            const outBytes = new Uint8Array(end - start);
            const from = Math.max(start, suffixStart);
            const to = Math.min(end, size);
            if (to > from) {
              const srcStart = from - suffixStart;
              outBytes.set(suffix.subarray(srcStart, srcStart + (to - from)), from - start);
            }
            return new Blob([outBytes]);
          },
        };
        const result = await KWZip.inspect(file, c.options);
        out[c.id] = { result, calls };
        continue;
      }
      if (c.kind === "rejecting") {
        let rejected = false;
        let result;
        const file = {
          size: c.size,
          slice() {
            return { arrayBuffer() { return Promise.reject(new Error("io")); } };
          },
        };
        try {
          result = await KWZip.inspect(file, c.options);
        } catch (e) {
          rejected = true;
          result = { error: String(e) };
        }
        out[c.id] = { result, rejected };
        continue;
      }
      if (c.kind === "missing_slice") {
        let rejected = false;
        let result;
        try {
          result = await KWZip.inspect({ size: 100 }, c.options);
        } catch (e) {
          rejected = true;
          result = { error: String(e) };
        }
        out[c.id] = { result, rejected };
        continue;
      }
      if (c.kind === "null_input") {
        let rejected = false;
        let result;
        try {
          result = await KWZip.inspect(null, c.options);
        } catch (e) {
          rejected = true;
          result = { error: String(e) };
        }
        out[c.id] = { result, rejected };
        continue;
      }
      if (c.kind === "concurrent") {
        const blobs = c.paths.map((p) => new Blob([fs.readFileSync(p)]));
        const settled = await Promise.allSettled(
          blobs.map((b) => KWZip.inspect(b, c.options))
        );
        out[c.id] = {
          results: settled.map((s) =>
            s.status === "fulfilled" ? s.value : { rejected: String(s.reason) }
          ),
        };
        continue;
      }
      if (c.kind === "instrumented_file") {
        const blob = new Blob([fs.readFileSync(c.path)]);
        const calls = [];
        const file = {
          size: blob.size,
          slice(start, end) {
            calls.push([start, end]);
            return blob.slice(start, end);
          },
        };
        const result = await KWZip.inspect(file, c.options);
        out[c.id] = { result, calls };
        continue;
      }
      if (c.kind === "timed_file") {
        const blob = new Blob([fs.readFileSync(c.path)]);
        const started = Date.now();
        const result = await KWZip.inspect(blob, c.options);
        out[c.id] = { result, ms: Date.now() - started };
        continue;
      }
      let blob;
      if (c.kind === "file") {
        blob = new Blob([fs.readFileSync(c.path)]);
      } else if (c.kind === "base64") {
        blob = new Blob([Buffer.from(c.data_b64, "base64")]);
      } else {
        throw new Error("unknown kind: " + c.kind);
      }
      out[c.id] = await KWZip.inspect(blob, c.options);
    } catch (e) {
      out[c.id] = { driver_error: String((e && e.stack) || e) };
    }
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => {
  process.stderr.write(String((e && e.stack) || e));
  process.exit(1);
});
"""


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def tlv(field_id: int, data: bytes) -> bytes:
    return struct.pack("<HH", field_id, len(data)) + data


def build_zip(
    entries,
    *,
    comment: bytes = b"",
    eocd: dict | None = None,
    zip64: bool = False,
    zip64_eocd: dict | None = None,
    locator: dict | None = None,
    extensible: bytes = b"",
    prefix: bytes = b"",
    suffix: bytes = b"",
) -> bytes:
    """Build a small central-directory-only ZIP with controllable fields.

    Local headers are deliberately omitted: the browser parser must never read
    them, and CPython's ZipFile only reads the central directory for namelist().
    """
    cd = bytearray()
    for entry in entries:
        if isinstance(entry, str):
            entry = {"name": entry}
        flags = entry.get("flags", 0)
        raw = entry.get("raw_name")
        if raw is None:
            raw = entry["name"].encode("utf-8" if flags & 0x800 else "cp437")
        extra = entry.get("extra", b"")
        entry_comment = entry.get("comment", b"")
        cd += struct.pack(
            "<IHHHHHHIIIHHHHHII",
            0x02014B50,
            entry.get("version_made", 20),
            entry.get("extract_version", 20),
            flags,
            0,
            0,
            0x21,
            entry.get("crc", 0),
            entry.get("comp_size", 0),
            entry.get("uncomp_size", 0),
            len(raw),
            len(extra),
            len(entry_comment),
            entry.get("disk_start", 0),
            0,
            0,
            entry.get("local_offset", 0),
        )
        cd += raw + extra + entry_comment
    out = bytearray()
    count = len(entries)
    if zip64:
        z = {
            "create": 45,
            "read": 45,
            "disk": 0,
            "disk_dir": 0,
            "dircount": count,
            "dircount2": count,
            "dirsize": len(cd),
            "diroffset": 0,
        }
        z.update(zip64_eocd or {})
        zsize = 44 + len(extensible)
        out += cd
        out += struct.pack(
            "<IQHHIIQQQQ",
            0x06064B50,
            zsize,
            z["create"],
            z["read"],
            z["disk"],
            z["disk_dir"],
            z["dircount"],
            z["dircount2"],
            z["dirsize"],
            z["diroffset"],
        )
        out += extensible
        loc = {"disk": 0, "reloff": len(cd), "disks": 1}
        loc.update(locator or {})
        out += struct.pack("<IIQI", 0x07064B50, loc["disk"], loc["reloff"], loc["disks"])
        eo = {
            "disk": 0,
            "cd_disk": 0,
            "entries_disk": 0xFFFF,
            "entries_total": 0xFFFF,
            "cd_size": 0xFFFFFFFF,
            "cd_offset": 0xFFFFFFFF,
        }
    else:
        out += cd
        eo = {
            "disk": 0,
            "cd_disk": 0,
            "entries_disk": count,
            "entries_total": count,
            "cd_size": len(cd),
            "cd_offset": 0,
        }
    eo.update(eocd or {})
    out += struct.pack(
        "<IHHHHIIH",
        0x06054B50,
        eo["disk"],
        eo["cd_disk"],
        eo["entries_disk"],
        eo["entries_total"],
        eo["cd_size"],
        eo["cd_offset"],
        len(comment),
    )
    out += comment
    return prefix + bytes(out) + suffix


def zipfile_bytes(entries, comment: bytes = b"") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in entries:
            archive.writestr(name, b"")
        if comment:
            archive.comment = comment
    return buf.getvalue()


@unittest.skipUnless(NODE, "Node.js is not installed")
class ZipJsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        cls.driver = cls.dir / "driver.js"
        cls.driver.write_text(DRIVER, encoding="utf-8")
        cls._counter = 0

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def run_cases(self, cases, timeout=30):
        payload = json.dumps({"cases": cases})
        proc = subprocess.run(
            [NODE, str(self.driver), str(ZIP_JS)],
            input=payload,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=ROOT,
        )
        if proc.returncode != 0:
            self.fail(f"Node driver failed ({proc.returncode}):\n{proc.stderr}\n{proc.stdout}")
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError:
            self.fail(f"Invalid driver output:\n{proc.stdout}\n{proc.stderr}")

    def write_fixture(self, name, data: bytes) -> Path:
        path = self.dir / name
        path.write_bytes(data)
        return path

    def inspect_file(self, path: Path, options=None):
        case = {"id": "x", "kind": "file", "path": str(path)}
        if options is not None:
            case["options"] = options
        out = self.run_cases([case])["x"]
        self.assertNotIn("driver_error", out, out.get("driver_error"))
        return out

    def test_node_check_surface_helpers_and_source_constraints(self):
        proc = subprocess.run(
            [NODE, "--check", str(ZIP_JS)],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

        source = ZIP_JS.read_text(encoding="utf-8")
        for forbidden in (
            r"\bdocument\b",
            r"\bfetch\s*\(",
            r"\bsetTimeout\b",
            r"\bsetInterval\b",
            r"\beval\s*\(",
            r"\bnew\s+Function\b",
            r"\bXMLHttpRequest\b",
            r"\bFileReader\b",
            r"\blocalStorage\b",
            r"\bfile\.arrayBuffer\s*\(",
            r"\bwindow\b",
        ):
            self.assertIsNone(re.search(forbidden, source), f"forbidden {forbidden} in zip.js")
        self.assertIn("module.exports", source)
        self.assertIn("globalThis", source)

        raw_names = [
            "Game.nes",
            "dir/Other.sfc",
            "dir\\Third.gb",
            "dir/",
            "sub/._Game.nes",
            "._hidden",
            ".DS_Store",
            "Thumbs.db",
            "THUMBS.DB",
            "desktop.ini",
            "__MACOSX/._x.nes",
            "foo__MACOSX/bar.nes",
            "x/Game.nes",
            "Game.nes",
            "b.nes",
            "a.nes",
            "x/b.nes",
            "game.NES",
            "Game.nes\0.txt",
            ".hidden",
        ]
        expected_names = [
            "Game.nes",
            "Other.sfc",
            "Third.gb",
            "b.nes",
            "a.nes",
            "game.NES",
            ".hidden",
        ]
        crc_bytes = b"123456789"
        random_bytes = bytes(range(256)) * 3 + b"knulli"
        cases = [
            {"id": "base", "kind": "baseNames", "names": raw_names},
            {"id": "base_empty", "kind": "baseNames", "names": []},
            {"id": "errors", "kind": "errors"},
            {"id": "crc_vec", "kind": "crc32", "data_b64": base64.b64encode(crc_bytes).decode()},
            {"id": "crc_empty", "kind": "crc32", "data_b64": ""},
            {"id": "crc_rand", "kind": "crc32", "data_b64": base64.b64encode(random_bytes).decode()},
            {"id": "umd", "kind": "umd"},
        ]
        out = self.run_cases(cases)
        for key, value in out.items():
            self.assertNotIn("driver_error", value, f"{key}: {value.get('driver_error')}")
        self.assertEqual(out["base"]["value"], expected_names)
        self.assertEqual(out["base_empty"]["value"], [])
        self.assertEqual(out["crc_vec"]["value"], 0xCBF43926)
        self.assertEqual(out["crc_empty"]["value"], 0)
        self.assertEqual(out["crc_rand"]["value"], crc32(random_bytes))
        self.assertEqual(
            out["errors"]["value"],
            {
                "CORRUPT": "corrupt",
                "ENCRYPTED": "encrypted",
                "EMPTY": "empty",
                "TOO_MANY": "too_many",
                "TOO_LARGE": "too_large",
                "UNSUPPORTED": "unsupported",
            },
        )
        self.assertEqual(out["umd"]["inspectType"], "function")
        self.assertEqual(out["umd"]["base"], ["Game.nes"])

    def test_plain_and_special_valid_corpus_parity(self):
        fixtures = {}

        fixtures["plain"] = (
            zipfile_bytes(["Game.nes", "dir/Other.sfc", "dir\\Third.gb", "dir/"]),
            ["Game.nes", "Other.sfc", "Third.gb"],
            4,
        )
        fixtures["metadata"] = (
            build_zip(
                [
                    ".DS_Store",
                    "Thumbs.db",
                    "THUMBS.DB",
                    "desktop.ini",
                    "__MACOSX/._x.nes",
                    "sub/._Game.nes",
                    "foo__MACOSX/bar.nes",
                    "dir/",
                    "Game.nes",
                ]
            ),
            ["Game.nes"],
            9,
        )
        fixtures["dupes"] = (
            build_zip(["b.nes", "a.nes", "x/b.nes", "game.NES", "Game.nes"]),
            ["b.nes", "a.nes", "game.NES", "Game.nes"],
            5,
        )
        fixtures["data_descriptor"] = (
            build_zip([{"name": "Game.nes", "flags": 0x8}]),
            ["Game.nes"],
            1,
        )
        cp437_name = "café.nes".encode("cp437")
        fixtures["cp437"] = (
            build_zip([{"raw_name": cp437_name, "flags": 0}]),
            ["café.nes"],
            1,
        )
        fixtures["utf8_valid"] = (
            build_zip([{"name": "Juego ñ.nes", "flags": 0x800}]),
            ["Juego ñ.nes"],
            1,
        )
        raw_7075 = b"Game.txt"
        fixtures["unicode_path_7075"] = (
            build_zip(
                [
                    {
                        "raw_name": raw_7075,
                        "flags": 0,
                        "extra": tlv(
                            0x7075,
                            bytes([1]) + struct.pack("<I", crc32(raw_7075)) + "Game.nes".encode(),
                        ),
                    }
                ]
            ),
            ["Game.nes"],
            1,
        )
        fixtures["unicode_path_7075_bad_crc"] = (
            build_zip(
                [
                    {
                        "raw_name": raw_7075,
                        "flags": 0,
                        "extra": tlv(
                            0x7075,
                            bytes([1])
                            + struct.pack("<I", crc32(raw_7075) ^ 1)
                            + "Game.nes".encode(),
                        ),
                    }
                ]
            ),
            ["Game.txt"],
            1,
        )
        fixtures["nul_name"] = (
            build_zip([{"raw_name": b"Game.nes\0.txt", "flags": 0}]),
            ["Game.nes"],
            1,
        )
        fixtures["leading_dot"] = (
            build_zip([".hidden"]),
            [".hidden"],
            1,
        )
        fixtures["version63"] = (
            build_zip([{"name": "Game.nes", "extract_version": 63}]),
            ["Game.nes"],
            1,
        )
        fixtures["comment"] = (
            build_zip(["Game.nes"], comment=b"archive note with PK text"),
            ["Game.nes"],
            1,
        )
        fixtures["trailing_junk"] = (
            build_zip(["Game.nes"], suffix=b"junk after eocd"),
            ["Game.nes"],
            1,
        )
        fixtures["sfx"] = (
            build_zip(["Game.nes"], prefix=b"MZ" + b"stub-prefix-" * 20),
            ["Game.nes"],
            1,
        )
        fixtures["zip64_forced_small"] = (
            self._forced_zip64_bytes("Game.nes"),
            ["Game.nes"],
            1,
        )
        fixtures["zip64_eocd"] = (
            build_zip(["Game.nes", "Other.sfc"], zip64=True),
            ["Game.nes", "Other.sfc"],
            2,
        )
        fixtures["zip64_extensible"] = (
            build_zip(["Game.nes"], zip64=True, extensible=b"extensible-data"),
            ["Game.nes"],
            1,
        )
        fixtures["zip64_prepended"] = (
            build_zip(
                ["Game.nes"],
                zip64=True,
                prefix=b"SFX" + b"\0" * 100,
                # Keep the 32-bit fallback size small so a preflight that does
                # not retry prepended ZIP64 records still leaves this valid.
                eocd={"entries_disk": 1, "entries_total": 1, "cd_size": 54, "cd_offset": 0},
            ),
            ["Game.nes"],
            1,
        )
        fixtures["zip64_entry_extra"] = (
            build_zip(
                [
                    {
                        "name": "Game.nes",
                        "uncomp_size": 0xFFFFFFFF,
                        "comp_size": 0xFFFFFFFF,
                        "local_offset": 0xFFFFFFFF,
                        "extra": tlv(0x0001, struct.pack("<QQQ", 0, 0, 0)),
                    }
                ]
            ),
            ["Game.nes"],
            1,
        )

        paths = {}
        cases = []
        for name, (data, expected, total) in fixtures.items():
            path = self.write_fixture(f"{name}.zip", data)
            paths[name] = path
            cases.append({"id": name, "kind": "file", "path": str(path)})
        out = self.run_cases(cases)
        for name, (data, expected, total) in fixtures.items():
            with self.subTest(fixture=name):
                result = out[name]
                self.assertNotIn("driver_error", result, result.get("driver_error"))
                py_names = archives.inner_names(paths[name])
                self.assertEqual(py_names, expected, "Python oracle mismatch on fixture")
                self.assertEqual(result, {"ok": True, "entries": expected, "totalEntries": total})

    def _forced_zip64_bytes(self, name: str) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", allowZip64=True) as archive:
            with archive.open(name, "w", force_zip64=True) as handle:
                handle.write(b"")
        return buf.getvalue()

    def test_error_corpus_parity_and_precedence(self):
        raw_7075 = b"Game.txt"
        bad_tlv = struct.pack("<HH", 0x9999, 10) + b"yy"
        fixtures = {
            "utf8_invalid": (
                build_zip([{"raw_name": b"bad\xff.nes", "flags": 0x800}]),
                "corrupt",
            ),
            "extra_tlv_short": (
                build_zip([{"name": "Game.nes", "extra": bad_tlv}]),
                "corrupt",
            ),
            "unicode_path_short": (
                build_zip([{"name": "Game.nes", "extra": tlv(0x7075, b"\x01\x00")}]),
                "corrupt",
            ),
            "unicode_path_bad_utf8": (
                build_zip(
                    [
                        {
                            "raw_name": raw_7075,
                            "extra": tlv(
                                0x7075,
                                bytes([1])
                                + struct.pack("<I", crc32(raw_7075))
                                + b"\xff\xfe",
                            ),
                        }
                    ]
                ),
                "corrupt",
            ),
            "zip64_extra_short": (
                build_zip(
                    [
                        {
                            "name": "Game.nes",
                            "uncomp_size": 0xFFFFFFFF,
                            "extra": tlv(0x0001, b"\0" * 4),
                        }
                    ]
                ),
                "corrupt",
            ),
            "extract_version_64": (
                build_zip([{"name": "Game.nes", "extract_version": 64}]),
                "corrupt",
            ),
            "encrypted_traditional": (
                build_zip([{"name": "Game.nes", "flags": 0x1}]),
                "encrypted",
            ),
            "encrypted_strong": (
                build_zip([{"name": "Game.nes", "flags": 0x40}]),
                "encrypted",
            ),
            "encrypted_cd": (
                build_zip([{"name": "Game.nes", "flags": 0x2000}]),
                "encrypted",
            ),
            "encrypted_long": (
                build_zip([{"name": "a" * 4097 + ".nes", "flags": 0x40}]),
                "encrypted",
            ),
            "encrypted_dir_only": (
                build_zip([{"name": "dir/", "flags": 0x40}]),
                "encrypted",
            ),
            "corrupt_beats_encrypted": (
                build_zip([{"name": "Game.nes", "flags": 0x1, "extra": bad_tlv}]),
                "corrupt",
            ),
            "corrupt_beats_too_many": (
                build_zip(
                    [{"name": "f0.bin", "extra": bad_tlv}]
                    + [f"f{i}.bin" for i in range(1, 5001)]
                ),
                "corrupt",
            ),
            "too_many_beats_encrypted": (
                build_zip([{"name": f"f{i}.bin", "flags": 0x1} for i in range(5001)]),
                "too_many",
            ),
            "empty": (build_zip([]), "empty"),
            "only_dirs": (build_zip(["dir/", "sub/"]), "empty"),
            "only_metadata": (build_zip([".DS_Store", "Thumbs.db", "desktop.ini"]), "empty"),
            "not_zip": (b"not a zip file at all", "corrupt"),
            "truncated_eocd": (build_zip(["Game.nes"])[:-10], "corrupt"),
            "truncated_cd": (build_zip(["Game.nes"])[:20], "corrupt"),
            "bad_cd_magic": (
                build_zip(["Game.nes"]).replace(b"PK\x01\x02", b"PK\x01\x03", 1),
                "corrupt",
            ),
            "bad_cd_offset": (
                build_zip(["Game.nes"], eocd={"cd_size": 100000}),
                "corrupt",
            ),
            "negative_start_dir": (
                build_zip(["Game.nes"], eocd={"cd_size": 0x100000}),
                "corrupt",
            ),
            "fake_eocd_in_comment": (
                build_zip(["Game.nes"], comment=b"hello PK\x05\x06xx"),
                "corrupt",
            ),
            "zip64_multidisk_disk": (
                build_zip(["Game.nes"], zip64=True, locator={"disk": 1}),
                "corrupt",
            ),
            "zip64_multidisk_disks": (
                build_zip(["Game.nes"], zip64=True, locator={"disks": 2}),
                "corrupt",
            ),
            "zip64_bad_record_sig": (
                build_zip(
                    ["Game.nes"],
                    zip64=True,
                    eocd={"entries_disk": 1, "entries_total": 1, "cd_size": 54, "cd_offset": 0},
                ).replace(b"PK\x06\x06", b"XX\x06\x06", 1),
                "corrupt",
            ),
            "zip64_bad_validation": (
                build_zip(["Game.nes"], zip64=True, zip64_eocd={"dirsize": 1}),
                "corrupt",
            ),
            "name_4097": (
                build_zip(["a" * 4097 + ".nes"]),
                "too_large",
            ),
            "long_metadata_name": (
                build_zip(["a" * 4090 + "/.DS_Store"]),
                "too_large",
            ),
            "too_many_5001": (build_zip([f"f{i}.bin" for i in range(5001)]), "too_many"),
            "corrupt_after_too_many": (
                build_zip(
                    [f"f{i}.bin" for i in range(5001)]
                    + [{"name": "bad.bin", "extra": bad_tlv}]
                ),
                "corrupt",
            ),
        }

        paths = {}
        cases = []
        for name, (data, expected) in fixtures.items():
            path = self.write_fixture(f"err_{name}.zip", data)
            paths[name] = path
            cases.append({"id": name, "kind": "file", "path": str(path)})
        out = self.run_cases(cases, timeout=60)
        for name, (data, expected) in fixtures.items():
            with self.subTest(fixture=name):
                result = out[name]
                self.assertNotIn("driver_error", result, result.get("driver_error"))
                self.assertFalse(result.get("ok"), result)
                self.assertEqual(result.get("code"), expected)
                try:
                    py_names = archives.inner_names(paths[name])
                except Exception as exc:  # noqa: BLE001 - oracle reports shape
                    code = getattr(exc, "code", None)
                    if code:
                        self.assertEqual(expected, str(code).rsplit(".", 1)[-1])
                else:
                    if expected == "corrupt":
                        self.fail(f"Python accepted corrupt fixture {name}: {py_names}")

    def test_name_caps_and_limits(self):
        boundary_name = "a" * 4092 + ".nes"
        assert len(boundary_name.encode()) == 4096
        long_names = [
            f"{i:04d}" + "a" * 4088 + ".bin" for i in range(513)
        ]  # 513 * 4096 > 2 MiB
        assert all(len(n.encode()) == 4096 for n in long_names)
        assert len(long_names) * 4096 > 2 * 1024 * 1024

        fixtures = {
            "name_4096_ok": (
                build_zip([boundary_name]),
                {"ok": True, "entries": [boundary_name], "totalEntries": 1},
            ),
            "name_4097": (
                build_zip(["a" * 4093 + ".nes"]),
                {"ok": False, "code": "too_large"},
            ),
            "total_names_over_2mib": (
                build_zip(long_names),
                {"ok": False, "code": "too_large"},
            ),
            "entries_5000": (
                build_zip([f"f{i}.bin" for i in range(5000)]),
                {"ok": True, "entries": [f"f{i}.bin" for i in range(5000)], "totalEntries": 5000},
            ),
            "entries_5001": (
                build_zip([f"f{i}.bin" for i in range(5001)]),
                {"ok": False, "code": "too_many"},
            ),
        }
        paths = {}
        cases = []
        for name, (data, _expected) in fixtures.items():
            path = self.write_fixture(f"limit_{name}.zip", data)
            paths[name] = path
            if name == "entries_5000":
                cases.append({"id": name, "kind": "timed_file", "path": str(path)})
            else:
                cases.append({"id": name, "kind": "file", "path": str(path)})
        # Custom options exercise caps and precedence quickly.
        base_two = self.write_fixture(
            "opt_two.zip", build_zip(["Game.nes", "Other.sfc"])
        )
        cases.extend(
            [
                {"id": "opt_max_entries", "kind": "file", "path": str(base_two), "options": {"maxEntries": 1}},
                {"id": "opt_max_name", "kind": "file", "path": str(base_two), "options": {"maxNameBytes": 3}},
                {
                    "id": "opt_max_total",
                    "kind": "file",
                    "path": str(base_two),
                    "options": {"maxTotalNameBytes": 10},
                },
                {
                    "id": "opt_max_entries_over_large",
                    "kind": "file",
                    "path": str(base_two),
                    "options": {"maxEntries": 1, "maxNameBytes": 1},
                },
                {
                    "id": "opt_max_dir",
                    "kind": "file",
                    "path": str(base_two),
                    "options": {"maxDirectoryBytes": 10},
                },
                {
                    "id": "opt_encrypted_over_large",
                    "kind": "file",
                    "path": str(self.write_fixture("opt_enc_long.zip", build_zip([{"name": "a" * 4097 + ".nes", "flags": 0x1}]))),
                    "options": {"maxNameBytes": 1},
                },
                {
                    "id": "opt_corrupt_over_too_many",
                    "kind": "file",
                    "path": str(
                        self.write_fixture(
                            "opt_corrupt_many.zip",
                            build_zip(
                                [
                                    {"name": "a.nes", "extra": struct.pack("<HH", 1, 9) + b"x"},
                                    "b.nes",
                                ]
                            ),
                        )
                    ),
                    "options": {"maxEntries": 1},
                },
            ]
        )
        out = self.run_cases(cases, timeout=60)
        for name, (_data, expected) in fixtures.items():
            with self.subTest(fixture=name):
                result = out[name]
                self.assertNotIn("driver_error", result, result.get("driver_error"))
                if name == "entries_5000":
                    self.assertLess(result["ms"], 2000)
                    result = result["result"]
                    self.assertEqual(len(result["entries"]), 5000)
                    self.assertEqual(result["totalEntries"], 5000)
                self.assertEqual(result, expected)

        self.assertEqual(out["opt_max_entries"]["code"], "too_many")
        self.assertEqual(out["opt_max_name"]["code"], "too_large")
        self.assertEqual(out["opt_max_total"]["code"], "too_large")
        self.assertEqual(out["opt_max_entries_over_large"]["code"], "too_many")
        self.assertEqual(out["opt_max_dir"]["code"], "unsupported")
        self.assertEqual(out["opt_encrypted_over_large"]["code"], "encrypted")
        self.assertEqual(out["opt_corrupt_over_too_many"]["code"], "corrupt")

        py_5000 = archives.inner_names(paths["entries_5000"])
        self.assertEqual(len(py_5000), 5000)
        self.assertEqual(py_5000[0], "f0.bin")
        self.assertEqual(py_5000[-1], "f4999.bin")
        try:
            archives.inner_names(paths["entries_5001"])
        except Exception as exc:  # noqa: BLE001
            code = getattr(exc, "code", None)
            if code:
                self.assertEqual("too_many", str(code).rsplit(".", 1)[-1])
        else:
            self.fail("Python accepted 5001 entries")

    def test_unsupported_fallbacks_and_never_rejects(self):
        fixtures = {
            "multidisk_disk": (build_zip(["Game.nes"], eocd={"disk": 1}), "unsupported"),
            "multidisk_cd": (build_zip(["Game.nes"], eocd={"cd_disk": 1}), "unsupported"),
            "huge_cd": (
                build_zip(["Game.nes"], eocd={"cd_size": 8 * 1024 * 1024 + 1}),
                "unsupported",
            ),
            "zip64_unsafe_reloff": (
                build_zip(["Game.nes"], zip64=True, locator={"reloff": 2**53}),
                "unsupported",
            ),
            "zip64_unsafe_diroffset": (
                build_zip(["Game.nes"], zip64=True, zip64_eocd={"diroffset": 2**53}),
                "unsupported",
            ),
        }
        paths = {}
        cases = []
        for name, (data, _expected) in fixtures.items():
            path = self.write_fixture(f"unsup_{name}.zip", data)
            paths[name] = path
            cases.append({"id": name, "kind": "file", "path": str(path)})
        cases.extend(
            [
                {"id": "rejecting", "kind": "rejecting", "size": 100},
                {"id": "missing_slice", "kind": "missing_slice"},
                {"id": "null_input", "kind": "null_input"},
                {
                    "id": "opt_max_dir",
                    "kind": "file",
                    "path": str(self.write_fixture("unsup_small.zip", build_zip(["Game.nes"]))),
                    "options": {"maxDirectoryBytes": 1},
                },
            ]
        )
        out = self.run_cases(cases)
        for name, (_data, expected) in fixtures.items():
            with self.subTest(case=name):
                result = out[name]
                self.assertNotIn("driver_error", result, result.get("driver_error"))
                self.assertFalse(result.get("ok"))
                self.assertEqual(result.get("code"), expected)
        for name in ("rejecting", "missing_slice", "null_input"):
            with self.subTest(case=name):
                self.assertFalse(out[name]["rejected"], out[name])
                self.assertEqual(out[name]["result"].get("code"), "unsupported")
                if out[name]["result"].get("detail") is not None:
                    self.assertIsInstance(out[name]["result"]["detail"], str)
        self.assertEqual(out["opt_max_dir"]["code"], "unsupported")

    def test_bounded_slices_on_fake_100mib_file(self):
        zip_bytes = build_zip(
            ["Game.nes", "Other.sfc", "Third.gb", "Fourth.nes", "Fifth.sfc", "Sixth.bin"],
            comment=b"small",
        )
        size = 100 * 1024 * 1024
        cases = [
            {
                "id": "big",
                "kind": "fake",
                "size": size,
                "suffix_b64": base64.b64encode(zip_bytes).decode(),
            },
            {
                "id": "chunked",
                "kind": "fake",
                "size": size,
                "suffix_b64": base64.b64encode(zip_bytes).decode(),
                "options": {"chunkSize": 16},
            },
        ]
        out = self.run_cases(cases, timeout=30)
        for name in ("big", "chunked"):
            with self.subTest(case=name):
                entry = out[name]
                self.assertNotIn("driver_error", entry, entry.get("driver_error"))
                result = entry["result"]
                self.assertEqual(
                    result,
                    {
                        "ok": True,
                        "entries": [
                            "Game.nes",
                            "Other.sfc",
                            "Third.gb",
                            "Fourth.nes",
                            "Fifth.sfc",
                            "Sixth.bin",
                        ],
                        "totalEntries": 6,
                    },
                )
                calls = entry["calls"]
                self.assertTrue(calls)
                lengths = [end - start for start, end in calls]
                self.assertLessEqual(max(lengths), 65633)
                self.assertIn(65633, lengths)
                for start, end in calls:
                    self.assertGreaterEqual(start, 0)
                    self.assertLessEqual(start, end)
                    self.assertLessEqual(end, size)
                    self.assertFalse(start == 0 and end == size, "read whole fake file")
                    if end - start == 65633:
                        self.assertEqual(start, size - 65633)
                    else:
                        self.assertLessEqual(end - start, 65536)
                total_read = sum(lengths)
                self.assertLess(total_read, 1024 * 1024)
                self.assertLess(total_read, len(zip_bytes) + 65633 + 1024)
                if name == "chunked":
                    central = [ln for ln in lengths if ln != 65633]
                    self.assertTrue(central)
                    self.assertLessEqual(max(central), 16)
                    self.assertGreater(len(central), 1)

    def test_concurrent_calls_are_pure(self):
        a = self.write_fixture("conc_a.zip", build_zip(["Game.nes", "dir/Other.sfc"]))
        b = self.write_fixture(
            "conc_b.zip",
            build_zip([{"raw_name": "café.nes".encode("cp437")}]),
        )
        out = self.run_cases(
            [
                {
                    "id": "conc",
                    "kind": "concurrent",
                    "paths": [str(a), str(b), str(a), str(a)],
                }
            ]
        )
        self.assertNotIn("driver_error", out["conc"], out["conc"].get("driver_error"))
        results = out["conc"]["results"]
        self.assertEqual(len(results), 4)
        for result in results:
            self.assertNotIn("rejected", result)
        self.assertEqual(
            results[0],
            {"ok": True, "entries": ["Game.nes", "Other.sfc"], "totalEntries": 2},
        )
        self.assertEqual(
            results[1],
            {"ok": True, "entries": ["café.nes"], "totalEntries": 1},
        )
        self.assertEqual(results[0], results[2])
        self.assertEqual(results[0], results[3])

    def test_deterministic_fuzz_mutations_never_crash(self):
        base = build_zip(
            ["Game.nes", "dir/Other.sfc", "dupe.nes"],
            comment=b"comment",
        )
        rng = random.Random(20261222)
        mutants = []
        for length in (0, 1, 8, 21, 22, 23, 40, len(base) - 1):
            mutants.append(base[:length])
        mutants.extend(
            [
                base + b"junk",
                base + b"PK\x05\x06",
                base + b"PK\x05\x06" + b"\0" * 18,
                base.replace(b"PK\x05\x06", b"PK\x05\x07", 1),
                b"MZ" + base,
                b"\0" * len(base),
            ]
        )
        for _ in range(32):
            data = bytearray(base)
            for _ in range(rng.randint(1, 4)):
                pos = rng.randrange(len(data))
                data[pos] ^= 1 << rng.randrange(8)
            mutants.append(bytes(data))
        cases = [
            {"id": f"m{i}", "kind": "base64", "data_b64": base64.b64encode(m).decode()}
            for i, m in enumerate(mutants)
        ]
        out = self.run_cases(cases, timeout=30)
        allowed = {"corrupt", "encrypted", "empty", "too_many", "too_large", "unsupported"}
        for i in range(len(mutants)):
            with self.subTest(mutation=i):
                result = out[f"m{i}"]
                self.assertNotIn("driver_error", result, result.get("driver_error"))
                self.assertIsInstance(result.get("ok"), bool)
                if result["ok"]:
                    self.assertIsInstance(result.get("entries"), list)
                    self.assertTrue(result["entries"])
                    self.assertTrue(all(isinstance(n, str) for n in result["entries"]))
                    self.assertIsInstance(result.get("totalEntries"), int)
                    self.assertGreaterEqual(result["totalEntries"], len(result["entries"]))
                else:
                    self.assertIn(result.get("code"), allowed)


if __name__ == "__main__":
    unittest.main()
