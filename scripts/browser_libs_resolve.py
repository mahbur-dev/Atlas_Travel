#!/usr/bin/env python3
"""Extract the Chromium runtime dependency closure without root.

The sandbox has no root access, so the shared libraries Playwright's bundled
Chromium links against are resolved from the official Debian package index,
downloaded as .deb archives and extracted into $ATLAS_INFRA/browserlibs.

Hardening (Phase 2.11J/2.11L):
  * HTTPS mirror by default.
  * Every .deb is verified against the Size and SHA256 fields published in
    the Debian Packages metadata before extraction.
  * Unresolved dependencies, failed downloads/extractions and missing
    required libraries make the process exit non-zero.
  * Debian virtual packages (Provides) are resolved: an allowed provider is
    used; a virtual whose only providers are denied (e.g. debconf-2.0) is
    recorded as an intentional exclusion, not a failure.

Usage:  python3 scripts/browser_libs_resolve.py
"""
from __future__ import annotations

import hashlib
import lzma
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

INFRA = Path(os.environ.get("ATLAS_INFRA", Path.home() / "atlas-infra"))
PREFIX = INFRA / "browserlibs"
DEB_CACHE = INFRA / "debs"
MIRROR = os.environ.get("DEBIAN_MIRROR", "https://deb.debian.org/debian")
SUITE = "bookworm"
COMPONENTS = ("main",)

# Top-level packages the Chromium headless shell needs. Their own dependencies
# are resolved recursively from the package index.
ROOTS = [
    "libnss3", "libnspr4", "libatk1.0-0", "libatk-bridge2.0-0", "libatspi2.0-0",
    "libgbm1", "libxkbcommon0", "libxkbcommon-x11-0", "libxcomposite1",
    "libxdamage1", "libxrandr2", "libxfixes3", "libxi6", "libxtst6",
    "libasound2", "libcups2", "libdrm2", "libpango-1.0-0", "libpangocairo-1.0-0",
    "libcairo2", "libexpat1", "libdbus-1-3", "libfontconfig1", "libfreetype6",
    "libharfbuzz0b", "libfribidi0", "libthai0", "libpng16-16", "libxcb1",
    "libx11-6", "libx11-data", "libxext6", "libbsd0", "libmd0", "libbrotli1",
    "libgcrypt20", "libgpg-error0", "liblz4-1", "liblzma5", "libzstd1",
    "libwayland-server0", "libwayland-client0", "libxau6", "libxdmcp6",
    "libxcb-render0", "libxcb-shm0", "libxcb-glx0", "libxcb-dri3-0",
    "libxcb-present0", "libxcb-sync1", "libxcb-xfixes0", "libxcb-randr0",
    "libxcb-shape0", "libxcb-xkb1", "libxcb-icccm4", "libxcb-image0",
    "libxcb-keysyms1", "libxcb-render-util0", "libxcb-util1", "libglib2.0-0",
    "libpcre2-8-0", "libffi8", "libuuid1", "libxrender1", "libglvnd0",
]

# Never shadow the system C runtime / loader: extracting these breaks the
# dynamic loader instead of helping it.
DENY = {
    "libc6", "libc-bin", "libgcc-s1", "libstdc++6", "zlib1g", "libcrypt1",
    "debconf", "dpkg", "base-files", "libselinux1", "init-system-helpers",
}

# Libraries Chromium's host validator requires. Their .so files must exist
# after extraction.
REQUIRED_PACKAGES = [
    "libnss3", "libatk1.0-0", "libgbm1", "libdbus-1-3", "libxcomposite1",
    "libxdamage1", "libxext6", "libxfixes3", "libxrandr2", "libxcb1",
    "libxi6", "libglib2.0-0",
]
REQUIRED_LIB_FILES = [
    "libnss3.so", "libatk-1.0.so.0", "libgbm.so.1", "libdbus-1.so.3",
    "libXcomposite.so.1", "libXdamage.so.1", "libXext.so.6", "libXfixes.so.3",
    "libXrandr.so.2", "libxcb.so.1", "libXi.so.6", "libglib-2.0.so.0",
]

# Virtual packages that are intentionally excluded because their only providers
# are in DENY and they are not required for the Chromium runtime.
INTENTIONALLY_EXCLUDED_VIRTUALS = frozenset({"debconf-2.0"})


def fetch(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 - fixed mirror
        return resp.read()


def load_index() -> dict[str, dict[str, str]]:
    """name -> {version, filename, depends, arch, source, size, sha256, provides, ...}."""
    index: dict[str, dict[str, str]] = {}
    for component in COMPONENTS:
        url = f"{MIRROR}/dists/{SUITE}/{component}/binary-amd64/Packages.xz"
        print(f"[libs] fetching index {url}", flush=True)
        raw = fetch(url)
        text = lzma.decompress(raw).decode("utf-8", "replace")
        for stanza in text.split("\n\n"):
            if not stanza.strip():
                continue
            fields: dict[str, str] = {}
            key = None
            for line in stanza.splitlines():
                if line.startswith((" ", "\t")) and key:
                    fields[key] += " " + line.strip()
                elif ":" in line:
                    key, _, value = line.partition(":")
                    key = key.strip().lower()
                    fields[key] = value.strip()
            pkg = fields.get("package")
            if not pkg:
                continue
            existing = index.get(pkg)
            if existing and existing.get("version", "") >= fields.get("version", ""):
                continue
            index[pkg] = fields
    print(f"[libs] index has {len(index)} packages", flush=True)
    return index


def build_provides(index: dict[str, dict[str, str]]) -> dict[str, list[str]]:
    """Map virtual package name -> list of real provider package names."""
    provides: dict[str, list[str]] = {}
    for name, meta in index.items():
        for clause in (meta.get("provides") or "").split(","):
            clause = clause.strip()
            if not clause:
                continue
            vname = clause.split(" ")[0].split("(")[0].strip().split(":")[0]
            if vname:
                provides.setdefault(vname, []).append(name)
    return provides


def resolve(
    index: dict[str, dict[str, str]],
    provides: dict[str, list[str]] | None = None,
) -> tuple[list[str], set[str], set[str]]:
    """Breadth-first dependency closure over Depends.

    Returns (wanted, missing, excluded_virtuals).
    * missing: genuinely unresolved package names (causes failure).
    * excluded_virtuals: virtual packages whose providers are all denied;
      recorded as intentional exclusions, not failures.
    """
    if provides is None:
        provides = build_provides(index)
    wanted: list[str] = []
    seen: set[str] = set()
    queue = list(ROOTS)
    missing: set[str] = set()
    excluded: set[str] = set()
    while queue:
        name = queue.pop(0)
        if name in seen or name in DENY:
            continue
        seen.add(name)
        meta = index.get(name)
        if meta is None:
            # Virtual package?
            providers_list = provides.get(name)
            if providers_list:
                allowed = [p for p in providers_list if p not in DENY and p not in seen]
                if allowed:
                    queue.append(allowed[0])
                    continue
                # All providers denied (or already seen): intentional exclusion.
                excluded.add(name)
                continue
            missing.add(name)
            continue
        wanted.append(name)
        for clause in (meta.get("depends") or "").split(","):
            clause = clause.strip()
            if not clause:
                continue
            for alt in clause.split("|"):
                alt = alt.strip().split(" ")[0].split("(")[0].strip()
                alt = alt.split(":")[0]
                if alt and alt not in seen and alt not in DENY:
                    queue.append(alt)
                    break
    if missing:
        print(f"[libs] not in index (skipped): {sorted(missing)}", flush=True)
    if excluded:
        print(f"[libs] intentionally excluded virtual packages: {sorted(excluded)}", flush=True)
    return wanted, missing, excluded


def _verify_deb(target: Path, meta: dict[str, str]) -> tuple[bool, str]:
    """Verify a downloaded .deb against Size and SHA256 from metadata."""
    expected_size_raw = (meta.get("size") or "").strip()
    expected_sha = (meta.get("sha256") or "").strip()
    if not expected_size_raw or not expected_sha:
        return False, "missing Size or SHA256 in metadata"
    try:
        expected_size = int(expected_size_raw)
    except ValueError:
        return False, "invalid Size in metadata"
    try:
        actual_size = target.stat().st_size
    except OSError as exc:
        return False, f"cannot stat file: {exc}"
    if actual_size != expected_size:
        return False, f"size mismatch ({actual_size} != {expected_size})"
    h = hashlib.sha256()
    try:
        with target.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
    except OSError as exc:
        return False, f"cannot read file: {exc}"
    if h.hexdigest().lower() != expected_sha.lower():
        return False, "sha256 mismatch"
    return True, ""


def extract(names: list[str], index: dict[str, dict[str, str]]) -> tuple[int, int]:
    """Download and extract packages. Returns (ok, failed)."""
    PREFIX.mkdir(parents=True, exist_ok=True)
    DEB_CACHE.mkdir(parents=True, exist_ok=True)
    ok = failed = 0
    for name in names:
        meta = index.get(name) or {}
        filename = meta.get("filename")
        if not filename:
            print(f"[libs] no filename for {name}", flush=True)
            failed += 1
            continue
        target = DEB_CACHE / Path(filename).name
        if not target.exists():
            url = f"{MIRROR}/{filename}"
            try:
                target.write_bytes(fetch(url))
            except Exception as exc:  # noqa: BLE001 - report and continue
                print(f"[libs] download failed {name}: {exc}", flush=True)
                failed += 1
                continue
        verified, reason = _verify_deb(target, meta)
        if not verified:
            print(f"[libs] verification failed {name}: {reason}", flush=True)
            target.unlink(missing_ok=True)
            failed += 1
            continue
        proc = subprocess.run(
            ["dpkg-deb", "-x", str(target), str(PREFIX)],
            capture_output=True, check=False,
        )
        if proc.returncode == 0:
            ok += 1
            target.unlink(missing_ok=True)
        else:
            failed += 1
            print(f"[libs] extract failed {name}: {proc.stderr.decode()[:200]}", flush=True)
    print(f"[libs] extracted {ok} packages, {failed} failed", flush=True)
    return ok, failed


def write_library_path() -> str:
    """Record every library directory the extracted packages use."""
    dirs = [
        PREFIX / "usr/lib/x86_64-linux-gnu",
        PREFIX / "lib/x86_64-linux-gnu",
    ]
    present = [str(path) for path in dirs if path.is_dir()]
    (INFRA / "browserlibs.path").write_text(":".join(present) + "\n", encoding="utf-8")
    print(f"[libs] LD_LIBRARY_PATH={':'.join(present)}", flush=True)
    return ":".join(present)


def verify_required_libraries(prefix: Path = PREFIX) -> list[str]:
    """Return list of required .so files not found under prefix."""
    present: set[str] = set()
    for subdir in ("usr/lib/x86_64-linux-gnu", "lib/x86_64-linux-gnu"):
        d = prefix / subdir
        if d.is_dir():
            for p in d.iterdir():
                present.add(p.name)
    missing = [f for f in REQUIRED_LIB_FILES if f not in present]
    return missing


def main() -> int:
    index = load_index()
    provides = build_provides(index)
    names, missing, excluded = resolve(index, provides)
    print(f"[libs] dependency closure: {len(names)} packages", flush=True)
    if excluded:
        unexpected = sorted(excluded - INTENTIONALLY_EXCLUDED_VIRTUALS)
        if unexpected:
            print(f"[libs] WARNING: unexpected virtual exclusions: {unexpected}", flush=True)
        print(f"[libs] intentionally excluded virtual packages: {sorted(excluded)}", flush=True)
    if missing:
        print(f"[libs] unresolved dependencies: {sorted(missing)}", flush=True)
    _ok, failed = extract(names, index)
    libdir = PREFIX / "usr/lib/x86_64-linux-gnu"
    count = len(list(libdir.glob("*"))) if libdir.is_dir() else 0
    print(f"[libs] {count} library files in {libdir}", flush=True)
    write_library_path()
    lib_missing = verify_required_libraries(PREFIX)
    if lib_missing:
        print(f"[libs] required libraries missing: {lib_missing}", flush=True)
    print(
        "[libs] a fontconfig file with real fonts is required too; see "
        "scripts/browser_libs_setup.sh",
        flush=True,
    )
    unresolved_required = [p for p in REQUIRED_PACKAGES if p not in names]
    if unresolved_required:
        print(f"[libs] required packages unresolved: {unresolved_required}", flush=True)
    if missing or failed or lib_missing or count == 0 or unresolved_required:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
