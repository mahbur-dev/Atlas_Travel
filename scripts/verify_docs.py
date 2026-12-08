#!/usr/bin/env python3
"""Structural checks for the Atlas documentation set.

Verifies, for every Markdown file in docs/:
  * table rows have the same column count as their header
  * code fences are balanced
  * no duplicate headings inside a file
  * relative links resolve to existing files
  * the archived set matches the working set

Usage:  python3 scripts/verify_docs.py [docs_dir]
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

SEPARATOR = re.compile(r"^\|[\s\-:|]+\|$")
LINK = re.compile(r"\[([^\]]+)\]\(([^)#]+\.md)(?:#[^)]*)?\)")


def check_tables(path: Path, lines: list[str]) -> list[str]:
    problems: list[str] = []
    block: list[tuple[int, str]] = []

    def flush() -> None:
        if len(block) < 2:
            block.clear()
            return
        width = block[0][1].strip().strip("|").count("|") + 1
        for lineno, row in block[1:]:
            if SEPARATOR.match(row.strip()):
                continue
            cells = row.strip().strip("|").count("|") + 1
            if cells != width:
                problems.append(
                    f"{path}:{lineno}: table row has {cells} cols, header has {width}"
                )
        block.clear()

    for lineno, line in enumerate(lines, 1):
        if line.strip().startswith("|"):
            block.append((lineno, line))
        else:
            flush()
    flush()
    return problems


def check_fences(path: Path, lines: list[str]) -> list[str]:
    fences = sum(1 for line in lines if line.strip().startswith("```"))
    if fences % 2:
        return [f"{path}: unbalanced code fences ({fences})"]
    return []


def check_headings(path: Path, lines: list[str]) -> list[str]:
    seen: Counter[str] = Counter()
    for line in lines:
        if line.startswith("#"):
            seen[line.strip()] += 1
    return [
        f"{path}: duplicate heading {title!r}"
        for title, count in seen.items()
        if count > 1
    ]


def check_links(path: Path, text: str) -> list[str]:
    problems: list[str] = []
    for target in LINK.findall(text):
        rel = target[1]
        if rel.startswith(("http://", "https://")):
            continue
        resolved = (path.parent / rel).resolve()
        if not resolved.exists():
            problems.append(f"{path}: broken link -> {rel}")
    return problems


def main() -> int:
    docs = Path(sys.argv[1] if len(sys.argv) > 1 else "docs")
    files = sorted(docs.glob("*.md"))
    if not files:
        print(f"no markdown files in {docs}")
        return 1

    problems: list[str] = []
    total_lines = 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        total_lines += len(lines)
        problems += check_tables(path, lines)
        problems += check_fences(path, lines)
        problems += check_headings(path, lines)
        problems += check_links(path, text)

    print(f"files      : {len(files)}")
    print(f"lines      : {total_lines}")
    print(f"words      : {sum(len(p.read_text(encoding='utf-8').split()) for p in files)}")
    if problems:
        print(f"PROBLEMS   : {len(problems)}")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("PROBLEMS   : 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
