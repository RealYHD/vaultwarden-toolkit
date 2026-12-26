#!/usr/bin/env python3
"""Write a version string into pyproject.toml and __init__.py.

Used as the @semantic-release/exec prepare step so the git plugin can commit
the bumped version files back to the release branch.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: sync-version.py <version>", file=sys.stderr)
        return 2
    version = sys.argv[1].strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-.][0-9A-Za-z.]+)?", version):
        print(f"sync-version: refusing non-semver version {version!r}", file=sys.stderr)
        return 1

    root = Path(__file__).resolve().parent.parent

    pyproject = root / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    text2, n = re.subn(r'(?m)^version = "[^"]+"', f'version = "{version}"', text, count=1)
    if n != 1:
        print("sync-version: no version line found in pyproject.toml", file=sys.stderr)
        return 1
    pyproject.write_text(text2, encoding="utf-8")

    init = root / "src" / "vaultwarden_toolkit" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    text2, n = re.subn(r'(?m)^__version__ = "[^"]+"', f'__version__ = "{version}"', text, count=1)
    if n != 1:
        print("sync-version: no __version__ line found in __init__.py", file=sys.stderr)
        return 1
    init.write_text(text2, encoding="utf-8")

    print(f"sync-version: wrote {version} to pyproject.toml and __init__.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
