#!/usr/bin/env python3
"""Check repository-local Markdown links without fetching remote resources."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def markdown_files() -> list[Path]:
    ignored = {".git", "node_modules", ".venv", "dist", "build"}
    return [
        path
        for path in ROOT.rglob("*.md")
        if not any(part in ignored for part in path.relative_to(ROOT).parts)
    ]


def check_file(path: Path) -> list[str]:
    errors: list[str] = []
    in_fence = False
    fence_char = ""
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        marker = FENCE.match(line)
        if marker:
            current = marker.group(1)[0]
            if not in_fence:
                in_fence, fence_char = True, current
            elif current == fence_char:
                in_fence = False
            continue
        if in_fence:
            continue
        for match in LINK.finditer(line):
            target = match.group(1).strip().split()[0].strip("<>")
            if not target or target.startswith("#"):
                continue
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc:
                continue
            local_path = unquote(parsed.path)
            if not local_path:
                continue
            resolved = (path.parent / local_path).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                errors.append(
                    f"{path.relative_to(ROOT)}:{line_number}: link escapes repository: {target}"
                )
                continue
            if not resolved.exists():
                errors.append(
                    f"{path.relative_to(ROOT)}:{line_number}: missing local link: {target}"
                )
    return errors


def main() -> int:
    files = markdown_files()
    errors = [error for path in files for error in check_file(path)]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked local Markdown links in {len(files)} files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
