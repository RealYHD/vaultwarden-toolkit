"""Console-script entry points.

``vault-bw`` and ``vault-get`` exec the bundled bash scripts — they are proven
against real ``bw`` prompts and kept byte-identical on purpose; this module only
resolves and hands off the process. ``vw-rotate`` is pure Python.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent / "_scripts"


def _exec_script(name: str) -> None:
    script = _SCRIPTS / name
    if not script.is_file():
        print(
            f"vaultwarden-toolkit: bundled script {name} missing at {script}",
            file=sys.stderr,
        )
        raise SystemExit(1)
    # Replace this process with bash so exit codes and stdio pass through untouched.
    os.execv("/bin/bash", ["bash", str(script), *sys.argv[1:]])


def run_vault_bw() -> None:
    _exec_script("vault-bw")


def run_vault_get() -> None:
    _exec_script("vault-get")


def run_vw_rotate() -> None:
    from .rotate import main

    raise SystemExit(main())
