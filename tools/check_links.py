#!/usr/bin/env python3
"""
Check all relative file and image links in active Markdown files (excluding archive/).
Exits non-zero if any linked local target path does not exist.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
HTML_SRC_RE = re.compile(r"""(?:src|href)=["']([^"']+)["']""", re.IGNORECASE)

SKIP_PREFIXES = ("http://", "https://", "mailto:", "repo://", "tel:", "data:", "javascript:", "#")


def iter_active_markdown() -> list[Path]:
    """Collect active Markdown files: root *.md, docs/**/*.md, proofs/**/*.md, .github/**/*.md, and module docs (skipping archive/)."""
    files: list[Path] = []
    for p in ROOT.rglob("*.md"):
        rel = p.relative_to(ROOT).as_posix()
        if (
            rel.startswith("archive/")
            or "/archive/" in rel
            or rel.startswith(".git/")
            or rel.startswith("node_modules/")
            or "/node_modules/" in rel
            or rel.startswith("vivado/")
            or rel.startswith("judge_rag/node_modules/")
            or rel.startswith("golden/data/")
        ):
            continue
        files.append(p)
    return sorted(files)


def normalize_target(raw: str) -> str:
    # Handle optional title in [text](path "title") and <path>
    s = raw.strip()
    if s.startswith("<") and ">" in s:
        s = s[1 : s.index(">")].strip()
    else:
        s = re.split(r'\s+["\']', s, maxsplit=1)[0].strip()
    if "#" in s:
        s = s.split("#", 1)[0]
    if "?" in s:
        s = s.split("?", 1)[0]
    return s


def main() -> int:
    broken: list[tuple[str, int, str, str]] = []
    checked = 0

    md_files = iter_active_markdown()
    for md in md_files:
        text = md.read_text(encoding="utf-8", errors="ignore")
        rel_md = md.relative_to(ROOT).as_posix()
        in_fence = False
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue

            # Ignore inline code spans to avoid false positives like `foo(bar)`
            cleaned = re.sub(r"`[^`]*`", "", line)
            targets = [m.group(1) for m in LINK_RE.finditer(cleaned)]
            targets += [m.group(1) for m in HTML_SRC_RE.finditer(cleaned)]

            for raw in targets:
                if not raw or raw.strip().lower().startswith(SKIP_PREFIXES):
                    continue
                target = normalize_target(raw)
                if not target or target.lower().startswith(SKIP_PREFIXES):
                    continue
                checked += 1
                # Relative to file parent; also accept repo-root paths if starts with /
                if target.startswith("/"):
                    cand = (ROOT / target.lstrip("/")).resolve()
                else:
                    cand = (md.parent / target).resolve()
                if not cand.exists():
                    broken.append((rel_md, lineno, raw, cand.relative_to(ROOT).as_posix() if str(cand).startswith(str(ROOT)) else str(cand)))

    print(f"Checked {checked} links across {len(md_files)} Markdown files.")
    if broken:
        print(f"FAIL: Found {len(broken)} broken relative link(s):")
        for rel_md, lineno, raw, resolved in broken:
            print(f"  {rel_md}:{lineno} -> ({raw}) [missing: {resolved}]")
        return 1

    print("PASS: All relative Markdown links resolve cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
