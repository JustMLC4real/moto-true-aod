"""Generate and sign the True AOD overlay APK without the Android SDK.

The overlay holds one resource, bool/config_dozeAlwaysOnDisplayAvailable = true,
targeting the framework ("android"). The binary manifest (AXML) and resource
table (ARSC) are written by hand, then the APK gets a v1 (JAR) signature made
with openssl.

Why targetSdkVersion 28: Android only enforces framework <overlayable> policies
for overlays targeting Q (29) or later. A preinstalled overlay targeting 28 may
replace any framework resource without the platform signature, and a v1
signature is accepted for apps targeting below 30.
"""
import base64
import hashlib
import io
import shutil
import struct
import subprocess
import zipfile
from pathlib import Path

ANDROID_NS = "http://schemas.android.com/apk/res/android"

# android:attr resource IDs (from the framework's public attrs)
ATTR_IDS = {
    "hasCode": 0x0101000C,
    "priority": 0x0101001C,
    "targetPackage": 0x01010021,
    "minSdkVersion": 0x0101020C,
    "versionCode": 0x0101021B,
    "versionName": 0x0101021C,
    "targetSdkVersion": 0x01010270,
    "isStatic": 0x0101055A,
}

TYPE_STRING, TYPE_INT_DEC, TYPE_INT_BOOLEAN = 0x03, 0x10, 0x12


def _pad4(b: bytes) -> bytes:
    return b + b"\0" * (-len(b) % 4)


def string_pool(strings, utf8=False) -> bytes:
    data = b""
    offsets = []
    for s in strings:
        offsets.append(len(data))
        if utf8:
            enc = s.encode("utf-8")
            assert len(s) < 0x80 and len(enc) < 0x80
            data += bytes([len(s), len(enc)]) + enc + b"\0"
        else:
            enc = s.encode("utf-16le")
            data += struct.pack("<H", len(s)) + enc + b"\0\0"
    data = _pad4(data)
    header_size = 28
    strings_start = header_size + 4 * len(strings)
    size = strings_start + len(data)
    head = struct.pack("<HHIIIIII", 0x0001, header_size, size, len(strings), 0,
                       0x100 if utf8 else 0, strings_start, 0)
    return head + struct.pack("<%dI" % len(strings), *offsets) + data


def build_manifest(package: str, version_name: str, version_code: int) -> bytes:
    attr_names = list(ATTR_IDS)  # resource-mapped names must come first, in ID order
    others = ["android", ANDROID_NS, "manifest", "package", "uses-sdk", "overlay",
              "application", package, version_name]
    strings = attr_names + [s for s in others if s not in attr_names]
    idx = {s: i for i, s in enumerate(strings)}
    NONE = 0xFFFFFFFF

    def attr(name, value, ns=True):
        if isinstance(value, bool):
            raw, typ, data = NONE, TYPE_INT_BOOLEAN, 0xFFFFFFFF if value else 0
        elif isinstance(value, int):
            raw, typ, data = NONE, TYPE_INT_DEC, value
        else:
            raw, typ, data = idx[value], TYPE_STRING, idx[value]
        return struct.pack("<IIIHBBI", idx[ANDROID_NS] if ns else NONE, idx[name], raw, 8, 0, typ, data)

    def start(name, attrs):
        body = b"".join(attrs)
        size = 36 + len(body)
        return struct.pack("<HHIII", 0x0102, 16, size, 1, NONE) + struct.pack(
            "<IIHHHHHH", NONE, idx[name], 0x14, 0x14, len(attrs), 0, 0, 0) + body

    def end(name):
        return struct.pack("<HHIIIII", 0x0103, 16, 24, 1, NONE, NONE, idx[name])

    chunks = [
        string_pool(strings),
        struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(attr_names)) + struct.pack("<%dI" % len(attr_names), *ATTR_IDS.values()),
        struct.pack("<HHIIIII", 0x0100, 16, 24, 1, NONE, idx["android"], idx[ANDROID_NS]),
        start("manifest", [attr("versionCode", version_code), attr("versionName", version_name),
                           attr("package", package, ns=False)]),
        start("uses-sdk", [attr("minSdkVersion", 28), attr("targetSdkVersion", 28)]),
        end("uses-sdk"),
        start("overlay", [attr("priority", 1), attr("targetPackage", "android"), attr("isStatic", True)]),
        end("overlay"),
        start("application", [attr("hasCode", False)]),
        end("application"),
        end("manifest"),
        struct.pack("<HHIIIII", 0x0101, 16, 24, 1, NONE, idx["android"], idx[ANDROID_NS]),
    ]
    body = b"".join(chunks)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(body)) + body


def build_arsc(package: str) -> bytes:
    type_strings = string_pool(["bool"])
    key_strings = string_pool(["config_dozeAlwaysOnDisplayAvailable"])
    type_spec = struct.pack("<HHIBBHII", 0x0202, 16, 20, 1, 0, 0, 1, 0)
    config = struct.pack("<I", 64) + b"\0" * 60
    entries_start = 20 + len(config) + 4
    entry = struct.pack("<HHI", 8, 0, 0) + struct.pack("<HBBI", 8, 0, TYPE_INT_BOOLEAN, 0xFFFFFFFF)
    type_chunk = struct.pack("<HHIBBHII", 0x0201, 20 + len(config), entries_start + len(entry),
                             1, 0, 0, 1, entries_start) + config + struct.pack("<I", 0) + entry
    name = package.encode("utf-16le").ljust(256, b"\0")
    pkg_header_size = 288
    pkg_body = type_strings + key_strings + type_spec + type_chunk
    pkg = struct.pack("<HHII", 0x0200, pkg_header_size, pkg_header_size + len(pkg_body), 0x7F) + name + struct.pack(
        "<IIIII", pkg_header_size, 0, pkg_header_size + len(type_strings), 0, 0) + pkg_body
    global_pool = string_pool([])
    body = global_pool + pkg
    return struct.pack("<HHII", 0x0002, 12, 12 + len(body), 1) + body


def _b64sha(b: bytes) -> str:
    return base64.b64encode(hashlib.sha256(b).digest()).decode()


def ensure_key(key_dir: Path, openssl: str):
    key_dir.mkdir(exist_ok=True)
    key, cert = key_dir / "overlay-key.pem", key_dir / "overlay-cert.pem"
    if not key.exists():
        subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key),
                        "-out", str(cert), "-days", "10000", "-sha256", "-subj", "/CN=Moto True AOD overlay"],
                       check=True, capture_output=True)
    return key, cert


def build_apk(out: Path, package: str, version_name: str, version_code: int, key_dir: Path, openssl: str = None) -> None:
    openssl = openssl or shutil.which("openssl")
    if not openssl:
        raise SystemExit("FAIL: openssl not found (needed to sign the overlay)")
    key, cert = ensure_key(key_dir, openssl)
    manifest = build_manifest(package, version_name, version_code)
    arsc = build_arsc(package)

    entries = [("resources.arsc", arsc), ("AndroidManifest.xml", manifest)]
    mf = "Manifest-Version: 1.0\r\nCreated-By: 1.0 (Android)\r\n\r\n"
    sections = []
    for name, data in entries:
        section = f"Name: {name}\r\nSHA-256-Digest: {_b64sha(data)}\r\n\r\n"
        sections.append((name, section))
        mf += section
    sf = f"Signature-Version: 1.0\r\nCreated-By: 1.0 (Android)\r\nSHA-256-Digest-Manifest: {_b64sha(mf.encode())}\r\n\r\n"
    for name, section in sections:
        sf += f"Name: {name}\r\nSHA-256-Digest: {_b64sha(section.encode())}\r\n\r\n"
    signed = subprocess.run([openssl, "smime", "-sign", "-binary", "-noattr", "-outform", "DER", "-md", "sha256",
                             "-signer", str(cert), "-inkey", str(key)],
                            input=sf.encode(), capture_output=True, check=True).stdout

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        info = zipfile.ZipInfo("resources.arsc", date_time=(2026, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_STORED  # uncompressed, and at offset 44 so 4-byte aligned
        z.writestr(info, arsc)
        for name, data in [("AndroidManifest.xml", manifest), ("META-INF/MANIFEST.MF", mf.encode()),
                           ("META-INF/CERT.SF", sf.encode()), ("META-INF/CERT.RSA", signed)]:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(buf.getvalue())
