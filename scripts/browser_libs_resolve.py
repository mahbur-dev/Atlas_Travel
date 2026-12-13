#!/usr/bin/env python3
"""Extract the Chromium runtime dependency closure without root.

The sandbox has no root access, so the shared libraries Playwright's bundled
Chromium links against are resolved from the official Debian package index,
downloaded as .deb archives and extracted into $ATLAS_INFRA/browserlibs.

Usage:  python3 scripts/browser_libs_resolve.py
"""
from __future__ import annotations

import io
import lzma
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

INFRA = Path(os.environ.get("ATLAS_INFRA", Path.home() / "atlas-infra"))
PREFIX = INFRA / "browserlibs"
DEB_CACHE = INFRA / "debs"
MIRROR = os.environ.get("DEBIAN_MIRROR", "http://deb.debian.org/debian")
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


def fetch(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 - fixed mirror
        return resp.read()


def load_index() -> dict[str, dict[str, str]]:
    """name -> {version, filename, depends, arch, source} from Packages.xz."""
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


def resolve(index: dict[str, dict[str, str]]) -> list[str]:
    """Breadth-first dependency closure over Depends."""
    wanted: list[str] = []
    seen: set[str] = set()
    queue = list(ROOTS)
    missing: set[str] = set()
    while queue:
        name = queue.pop(0)
        if name in seen or name in DENY:
            continue
        seen.add(name)
        meta = index.get(name)
        if meta is None:
            missing.add(name)
            continue
        wanted.append(name)
        for clause in (meta.get("depends") or "").split(","):
            clause = clause.strip()
            if not clause:
                continue
            # "a (>= 1) | b" -> take the first satisfiable alternative
            for alt in clause.split("|"):
                alt = alt.strip().split(" ")[0].split("(")[0].strip()
                alt = alt.split(":")[0]
                if alt and alt not in seen and alt not in DENY:
                    queue.append(alt)
                    break
    if missing:
        print(f"[libs] not in index (skipped): {sorted(missing)}", flush=True)
    return wanted


def extract(names: list[str], index: dict[str, dict[str, str]]) -> None:
    PREFIX.mkdir(parents=True, exist_ok=True)
    DEB_CACHE.mkdir(parents=True, exist_ok=True)
    ok = failed = 0
    for name in names:
        filename = index[name]["filename"]
        target = DEB_CACHE / Path(filename).name
        if not target.exists():
            url = f"{MIRROR}/{filename}"
            try:
                target.write_bytes(fetch(url))
            except Exception as exc:  # noqa: BLE001 - report and continue
                print(f"[libs] download failed {name}: {exc}", flush=True)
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


def write_library_path() -> str:
    """Record every library directory the extracted packages use.

    Debian ships some libraries under ``/usr/lib`` and others under ``/lib``;
    Chromium links against both, so a single directory in ``LD_LIBRARY_PATH``
    leaves libdbus (and anything else in ``/lib``) unresolved.
    """
    dirs = [
        PREFIX / "usr/lib/x86_64-linux-gnu",
        PREFIX / "lib/x86_64-linux-gnu",
    ]
    present = [str(path) for path in dirs if path.is_dir()]
    (INFRA / "browserlibs.path").write_text(":".join(present) + "\n", encoding="utf-8")
    print(f"[libs] LD_LIBRARY_PATH={':'.join(present)}", flush=True)
    return ":".join(present)


def main() -> int:
    index = load_index()
    names = resolve(index)
    print(f"[libs] dependency closure: {len(names)} packages", flush=True)
    extract(names, index)
    libdir = PREFIX / "usr/lib/x86_64-linux-gnu"
    count = len(list(libdir.glob("*"))) if libdir.is_dir() else 0
    print(f"[libs] {count} library files in {libdir}", flush=True)
    write_library_path()
    print(
        "[libs] a fontconfig file with real fonts is required too; see "
        "scripts/browser_libs_setup.sh",
        flush=True,
    )
    return 0 if count else 1


if __name__ == "__main__":
    sys.exit(main())
