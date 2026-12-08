"""Extract translatable strings and build the Bengali catalogue.

The project deliberately avoids a gettext toolchain dependency in CI: this
script walks the templates and Python sources, collects every ``{% trans %}``,
``{% blocktrans %}`` and ``gettext``/``_()`` string, and writes
``locale/bn/LC_MESSAGES/django.po`` plus the compiled ``.mo``.

Translations live in ``scripts/bn_translations.py`` — that mapping is the single
source of truth for Bengali copy. A string with no entry is reported as missing
(``--strict`` fails), so translation coverage is testable.

    python scripts/extract_i18n.py            # write .po/.mo
    python scripts/extract_i18n.py --check    # report missing, write nothing
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.bn_translations import TRANSLATIONS  # noqa: E402

TEMPLATE_DIRS = [ROOT / "templates"]
PY_DIRS = [ROOT / "apps", ROOT / "atlas"]
PO_PATH = ROOT / "locale" / "bn" / "LC_MESSAGES" / "django.po"
MO_PATH = ROOT / "locale" / "bn" / "LC_MESSAGES" / "django.mo"

TRANS_RE = re.compile(r"{%\s*trans\s+(?P<q>[\"'])(?P<text>(?:\\.|(?!\1).)*)\1")
BLOCKTRANS_RE = re.compile(
    r"{%\s*blocktrans[^%]*%}(?P<body>.*?){%\s*endblocktrans\s*%}", re.S
)
#: Only customer-facing apps are translated; admin/technical strings are English.
CUSTOMER_APPS = {
    "core", "accounts", "destinations", "hotels", "packages", "bookings",
    "payments", "quotes", "agencies", "cms", "inventory",
}


def _unescape(raw: str) -> str:
    return raw.replace("\\'", "'").replace('\\"', '"')


def _normalise_block(text: str) -> str:
    """Collapse template indentation exactly like gettext's blocktrans does."""
    lines = [line.strip() for line in text.strip().splitlines()]
    return " ".join(line for line in lines if line)


def extract_from_templates() -> set[str]:
    found: set[str] = set()
    for base in TEMPLATE_DIRS:
        for path in sorted(base.rglob("*.html")):
            source = path.read_text(encoding="utf-8")
            for match in TRANS_RE.finditer(source):
                found.add(_unescape(match.group("text")))
            for match in BLOCKTRANS_RE.finditer(source):
                body = _normalise_block(match.group("body"))
                if body:
                    found.add(body)
    return found


def extract_from_python() -> set[str]:
    found: set[str] = set()
    for base in PY_DIRS:
        for path in sorted(base.rglob("*.py")):
            relative = path.relative_to(base)
            app = relative.parts[0] if relative.parts else ""
            if app not in CUSTOMER_APPS:
                continue
            if "migrations" in relative.parts or path.name == "seed_demo.py":
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except SyntaxError:  # pragma: no cover - defensive
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                func = node.func
                name = getattr(func, "id", None) or getattr(func, "attr", None)
                if name not in {"_", "gettext", "gettext_lazy"}:
                    continue
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    found.add(arg.value)
    return found


def collect() -> list[str]:
    return sorted(extract_from_templates() | extract_from_python())


def _po_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def write_po(messages: list[str], translated: dict[str, str]) -> None:
    PO_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        'msgid ""',
        'msgstr ""',
        '"Project-Id-Version: Atlas Travel Marketplace\\n"',
        '"Report-Msgid-Bugs-To: ops@atlas.local\\n"',
        '"POT-Creation-Date: 2026-11-30 00:00+0000\\n"',
        '"PO-Revision-Date: 2026-11-30 00:00+0000\\n"',
        '"Last-Translator: Atlas product team\\n"',
        '"Language-Team: Bengali (Bangladesh)\\n"',
        '"Language: bn\\n"',
        '"MIME-Version: 1.0\\n"',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
        '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"',
        "",
    ]
    for msgid in messages:
        msgstr = translated.get(msgid, "")
        lines.append(f'msgid "{_po_escape(msgid)}"')
        lines.append(f'msgstr "{_po_escape(msgstr)}"')
        lines.append("")
    PO_PATH.write_text("\n".join(lines), encoding="utf-8")


def compile_mo() -> None:
    """Write a GNU .mo file without requiring the gettext binaries."""
    entries = {}
    current_id = None
    pending = ""
    for line in PO_PATH.read_text(encoding="utf-8").splitlines():
        if line.startswith("msgid "):
            pending = line[6:]
            current_id = None
        elif line.startswith("msgstr "):
            current_id = pending
            value = line[7:]
            pending = value
        elif line.startswith('"') and current_id is not None:
            pending = pending[:-1] + line[1:]
            value = pending
            entries[current_id] = value
        elif line.startswith('"') and current_id is None and pending:
            pending = pending[:-1] + line[1:]
        elif not line.strip() and current_id is not None:
            entries[current_id] = pending
            current_id = None
            pending = ""
    # Re-parse with polib when available: it handles escaping correctly.
    try:
        import polib  # type: ignore
    except ImportError:  # pragma: no cover - polib is a dev dependency
        raise SystemExit("polib is required to compile the catalogue: pip install polib")
    po = polib.pofile(str(PO_PATH))
    po.save_as_mofile(str(MO_PATH))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    messages = collect()
    missing = [m for m in messages if not TRANSLATIONS.get(m)]
    if args.check:
        print(f"{len(messages)} strings, {len(messages) - len(missing)} translated")
        for item in missing:
            print("MISSING:", item)
        return 1 if (missing and args.strict) else 0

    write_po(messages, TRANSLATIONS)
    compile_mo()
    print(f"Wrote {PO_PATH.relative_to(ROOT)} and {MO_PATH.relative_to(ROOT)}")
    print(f"{len(messages)} strings, {len(missing)} untranslated (English fallback)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
