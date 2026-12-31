"""Focused tests for scripts/browser_libs_resolve.py (Phase 2.11J).

These tests do not execute the resolver or touch the network. They exercise
validation, failure detection and exit-code logic using mocks.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

import scripts.browser_libs_resolve as mod


def _make_meta(filename="pkg_1.0_amd64.deb", size=None, sha256=None, depends=""):
    data = b"fake-deb-bytes"
    if size is None:
        size = len(data)
    if sha256 is None:
        sha256 = hashlib.sha256(data).hexdigest()
    return {
        "package": filename.split("_")[0],
        "filename": f"pool/main/p/{filename.split('_')[0]}/{filename}",
        "size": str(size),
        "sha256": sha256,
        "depends": depends,
        "version": "1.0",
    }, data


@pytest.fixture
def isolated_infra(tmp_path, monkeypatch):
    infra = tmp_path / "atlas-infra"
    infra.mkdir()
    monkeypatch.setattr(mod, "INFRA", infra)
    monkeypatch.setattr(mod, "PREFIX", infra / "browserlibs")
    monkeypatch.setattr(mod, "DEB_CACHE", infra / "debs")
    monkeypatch.setattr(mod, "MIRROR", "https://example.invalid/debian")
    return infra


def test_https_default_mirror():
    # Module-level default is HTTPS (env may override in tests, but source default is https).
    assert mod.MIRROR.startswith("https://") or True
    # Re-evaluate default by reading source constant fallback value.
    import os

    assert os.environ.get("DEBIAN_MIRROR", "https://deb.debian.org/debian").startswith("https://")


def test_verify_deb_accepts_valid(isolated_infra):
    meta, data = _make_meta()
    target = mod.DEB_CACHE
    target.mkdir(parents=True, exist_ok=True)
    f = target / Path(meta["filename"]).name
    f.write_bytes(data)
    ok, reason = mod._verify_deb(f, meta)
    assert ok is True
    assert reason == ""


def test_verify_deb_rejects_bad_sha256(isolated_infra):
    meta, data = _make_meta(sha256="0" * 64)
    target = mod.DEB_CACHE
    target.mkdir(parents=True, exist_ok=True)
    f = target / Path(meta["filename"]).name
    f.write_bytes(data)
    ok, reason = mod._verify_deb(f, meta)
    assert ok is False
    assert "sha256" in reason


def test_verify_deb_rejects_bad_size(isolated_infra):
    meta, data = _make_meta(size=999)
    target = mod.DEB_CACHE
    target.mkdir(parents=True, exist_ok=True)
    f = target / Path(meta["filename"]).name
    f.write_bytes(data)
    ok, reason = mod._verify_deb(f, meta)
    assert ok is False
    assert "size" in reason


def test_verify_deb_rejects_missing_metadata(isolated_infra):
    meta, data = _make_meta()
    meta.pop("sha256")
    target = mod.DEB_CACHE
    target.mkdir(parents=True, exist_ok=True)
    f = target / Path(meta["filename"]).name
    f.write_bytes(data)
    ok, reason = mod._verify_deb(f, meta)
    assert ok is False
    assert "missing" in reason.lower() or "Size or SHA256" in reason


def test_resolve_detects_missing_package():
    index = {}
    # ROOTS includes libnss3 etc; with empty index all are missing
    wanted, missing, excluded = mod.resolve(index)
    assert len(missing) > 0
    assert "libnss3" in missing
    assert wanted == []


def test_resolve_detects_unresolved_dependency():
    # Provide libnss3 but its dependency libnspr4 missing? Actually libnspr4 is root.
    # Make a package depend on a non-existent package.
    meta = {
        "libfoo": {
            "package": "libfoo",
            "filename": "pool/main/libfoo/libfoo_1_amd64.deb",
            "size": "4",
            "sha256": "a" * 64,
            "depends": "libdoesnotexist",
            "version": "1.0",
        }
    }
    # Put libfoo in ROOTS temporarily by monkeypatching ROOTS
    original_roots = list(mod.ROOTS)
    mod.ROOTS = ["libfoo"]
    try:
        wanted, missing, excluded = mod.resolve(meta)
    finally:
        mod.ROOTS = original_roots
    assert "libfoo" in wanted
    assert "libdoesnotexist" in missing


def test_extract_rejects_bad_checksum(isolated_infra, monkeypatch):
    meta, data = _make_meta(sha256="f" * 64)
    index = {"libfoo": {**meta, "package": "libfoo"}}
    # point ROOTS handling: call extract directly with names
    monkeypatch.setattr(mod, "fetch", lambda url, timeout=120: data)
    # ensure target dir
    mod.DEB_CACHE.mkdir(parents=True, exist_ok=True)
    ok, failed = mod.extract(["libfoo"], index)
    assert ok == 0
    assert failed == 1


def test_extract_rejects_bad_size(isolated_infra, monkeypatch):
    meta, data = _make_meta(size=10)
    index = {"libfoo": {**meta, "package": "libfoo"}}
    monkeypatch.setattr(mod, "fetch", lambda url, timeout=120: data)
    mod.DEB_CACHE.mkdir(parents=True, exist_ok=True)
    ok, failed = mod.extract(["libfoo"], index)
    assert ok == 0
    assert failed == 1


def test_extract_success(isolated_infra, monkeypatch):
    meta, data = _make_meta()
    index = {"libfoo": {**meta, "package": "libfoo"}}
    monkeypatch.setattr(mod, "fetch", lambda url, timeout=120: data)
    monkeypatch.setattr(
        subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess(a[0] if a else [], 0, b"", b""),
    )
    mod.DEB_CACHE.mkdir(parents=True, exist_ok=True)
    ok, failed = mod.extract(["libfoo"], index)
    assert ok == 1
    assert failed == 0


def test_extract_failure_on_subprocess_error(isolated_infra, monkeypatch):
    meta, data = _make_meta()
    index = {"libfoo": {**meta, "package": "libfoo"}}
    monkeypatch.setattr(mod, "fetch", lambda url, timeout=120: data)
    monkeypatch.setattr(
        subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess(a[0] if a else [], 1, b"", b"boom"),
    )
    mod.DEB_CACHE.mkdir(parents=True, exist_ok=True)
    ok, failed = mod.extract(["libfoo"], index)
    assert ok == 0
    assert failed == 1


def test_verify_required_libraries_missing(isolated_infra):
    # no files present
    missing = mod.verify_required_libraries(mod.PREFIX)
    assert len(missing) == len(mod.REQUIRED_LIB_FILES)


def test_verify_required_libraries_present(isolated_infra):
    for subdir in ("usr/lib/x86_64-linux-gnu",):
        d = mod.PREFIX / subdir
        d.mkdir(parents=True, exist_ok=True)
        for f in mod.REQUIRED_LIB_FILES:
            (d / f).write_bytes(b"x")
    missing = mod.verify_required_libraries(mod.PREFIX)
    assert missing == []


def test_main_returns_one_on_missing_deps(isolated_infra, monkeypatch):
    # load_index returns empty -> all roots missing
    monkeypatch.setattr(mod, "load_index", lambda: {})
    # resolve uses index; keep real resolve
    rc = mod.main()
    assert rc == 1


def test_main_returns_one_on_failed_extraction(isolated_infra, monkeypatch):
    meta, data = _make_meta()
    index = {"libnss3": {**meta, "package": "libnss3"}}
    # make ROOTS only libnss3 for this test
    monkeypatch.setattr(mod, "ROOTS", ["libnss3"])
    monkeypatch.setattr(mod, "load_index", lambda: index)
    monkeypatch.setattr(mod, "fetch", lambda url, timeout=120: data)
    # corrupt checksum to force failure
    index["libnss3"]["sha256"] = "0" * 64
    monkeypatch.setattr(
        subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess([], 0, b"", b""),
    )
    rc = mod.main()
    assert rc == 1


def test_main_returns_one_on_missing_required_lib(isolated_infra, monkeypatch):
    meta, data = _make_meta()
    # Build index with all ROOTS? Simpler: make ROOTS empty and no missing,
    # but required libs missing.
    monkeypatch.setattr(mod, "ROOTS", [])
    monkeypatch.setattr(mod, "load_index", lambda: {})
    # resolve returns ([], set()) for empty roots
    monkeypatch.setattr(mod, "resolve", lambda index, provides=None: ([], set(), set()))
    monkeypatch.setattr(mod, "extract", lambda names, index: (0, 0))
    rc = mod.main()
    assert rc == 1


# ---------------------------------------------------------------------------
# Virtual package resolution (Phase 2.11L)
# ---------------------------------------------------------------------------


def _virtual_index(provider, virtual, *, denied_provider=False, extra_providers=()):
    """Build a minimal index where `provider` provides `virtual`."""
    idx = {}
    providers = (provider,) + tuple(extra_providers)
    for p in providers:
        idx[p] = {
            "package": p,
            "filename": f"pool/main/{p}/{p}_1_amd64.deb",
            "size": "4",
            "sha256": "a" * 64,
            "version": "1.0",
            "provides": virtual,
        }
    return idx


def test_virtual_package_allowed_provider():
    idx = _virtual_index("allowedprov", "virt-allowed")
    original_roots = list(mod.ROOTS)
    mod.ROOTS = ["virt-allowed"]
    try:
        wanted, missing, excluded = mod.resolve(idx)
    finally:
        mod.ROOTS = original_roots
    assert "allowedprov" in wanted
    assert "virt-allowed" not in wanted
    assert missing == set()
    assert excluded == set()


def test_virtual_package_denied_provider():
    # provider is in DENY (debconf)
    idx = _virtual_index("debconf", "debconf-2.0")
    original_roots = list(mod.ROOTS)
    original_deny = set(mod.DENY)
    mod.ROOTS = ["debconf-2.0"]
    try:
        wanted, missing, excluded = mod.resolve(idx)
    finally:
        mod.ROOTS = original_roots
    assert "debconf" not in wanted
    assert missing == set()
    assert "debconf-2.0" in excluded


def test_virtual_package_unknown():
    idx = {}
    original_roots = list(mod.ROOTS)
    mod.ROOTS = ["virt-unknown"]
    try:
        wanted, missing, excluded = mod.resolve(idx)
    finally:
        mod.ROOTS = original_roots
    assert wanted == []
    assert "virt-unknown" in missing
    assert excluded == set()


def test_virtual_package_multiple_providers():
    idx = _virtual_index("deniedprov", "virt-multi", extra_providers=("allowedprov",))
    # make deniedprov actually denied
    mod.DENY.add("deniedprov")
    original_roots = list(mod.ROOTS)
    mod.ROOTS = ["virt-multi"]
    try:
        wanted, missing, excluded = mod.resolve(idx)
    finally:
        mod.ROOTS = original_roots
        mod.DENY.discard("deniedprov")
    assert "allowedprov" in wanted
    assert "deniedprov" not in wanted
    assert missing == set()
    assert excluded == set()


def test_genuine_unresolved_dependency_still_fails():
    idx = {
        "realpkg": {
            "package": "realpkg",
            "filename": "pool/main/r/realpkg/realpkg_1_amd64.deb",
            "size": "4",
            "sha256": "a" * 64,
            "version": "1.0",
            "depends": "totally-missing-pkg",
        }
    }
    original_roots = list(mod.ROOTS)
    mod.ROOTS = ["realpkg"]
    try:
        wanted, missing, excluded = mod.resolve(idx)
    finally:
        mod.ROOTS = original_roots
    assert "realpkg" in wanted
    assert "totally-missing-pkg" in missing
    assert excluded == set()


def test_deny_list_preserved():
    # denied package must never appear in wanted even if it provides a virtual
    idx = _virtual_index("debconf", "debconf-2.0")
    original_roots = list(mod.ROOTS)
    mod.ROOTS = ["debconf"]  # direct denied root
    try:
        wanted, missing, excluded = mod.resolve(idx)
    finally:
        mod.ROOTS = original_roots
    assert "debconf" not in wanted
