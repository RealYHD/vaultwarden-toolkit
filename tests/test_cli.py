"""Entry-point wrapper tests (no vault, no network)."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


class TestWrappers(unittest.TestCase):
    def test_bundled_scripts_exist(self):
        scripts = SRC / "vaultwarden_toolkit" / "_scripts"
        for name in ("vault-bw", "vault-get"):
            self.assertTrue((scripts / name).is_file(), f"{name} missing from package")

    def test_vault_get_wrapper_passes_usage_error_through(self):
        # The wrapper execs the bundled script; with no arguments the script
        # must fail with a usage error — proving exec + exit-code passthrough.
        env = dict(os.environ, PYTHONPATH=str(SRC))
        r = subprocess.run(
            [
                sys.executable,
                "-c",
                "from vaultwarden_toolkit.cli import run_vault_get; run_vault_get()",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertNotEqual(r.returncode, 0)

    def test_rotate_entry_point_is_importable(self):
        env = dict(os.environ, PYTHONPATH=str(SRC))
        r = subprocess.run(
            [
                sys.executable,
                "-c",
                "from vaultwarden_toolkit.cli import run_vw_rotate; "
                "import vaultwarden_toolkit.rotate; "
                "assert callable(run_vw_rotate); assert callable(vaultwarden_toolkit.rotate.main)",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
