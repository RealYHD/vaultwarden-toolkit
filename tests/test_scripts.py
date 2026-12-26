"""Unit tests for the bundled bash scripts: syntax, lint, pure-logic fixtures.

No vault and no network required — the jq selector and the usage-error path are
exercised against fixtures and argument shapes only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "src" / "vaultwarden_toolkit" / "_scripts"
VAULT_BW = SCRIPTS / "vault-bw"
VAULT_GET = SCRIPTS / "vault-get"

SAMPLE_ITEMS = [
    {"id": "item-1", "name": "services/example.token", "notes": "value-1"},
    {"id": "item-2", "name": "other.key", "notes": "value-2"},
]

# The exact jq expression vault-get uses for name -> id lookup.
SELECTOR = '[.[] | select(.name == $n) | .id][0] // empty'


class TestScriptSyntax(unittest.TestCase):
    def test_scripts_exist_and_parse(self):
        for script in (VAULT_BW, VAULT_GET):
            self.assertTrue(script.is_file(), f"{script} missing")
            r = subprocess.run(
                ["bash", "-n", str(script)], capture_output=True, text=True
            )
            self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipIf(shutil.which("shellcheck") is None, "shellcheck not installed")
    def test_shellcheck_clean(self):
        r = subprocess.run(
            ["shellcheck", str(VAULT_BW), str(VAULT_GET)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestVaultGetSelector(unittest.TestCase):
    def test_found(self):
        r = subprocess.run(
            ["jq", "-r", "--arg", "n", "services/example.token", SELECTOR],
            input=json.dumps(SAMPLE_ITEMS),
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.stdout.strip(), "item-1")

    def test_not_found_is_empty(self):
        r = subprocess.run(
            ["jq", "-r", "--arg", "n", "nope", SELECTOR],
            input=json.dumps(SAMPLE_ITEMS),
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.stdout.strip(), "")

    def test_exact_match_only(self):
        # 'services/example' must NOT match 'services/example.token'
        r = subprocess.run(
            ["jq", "-r", "--arg", "n", "services/example", SELECTOR],
            input=json.dumps(SAMPLE_ITEMS),
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.stdout.strip(), "")


class TestUsageErrors(unittest.TestCase):
    def test_vault_get_without_args_fails_before_touching_vault(self):
        r = subprocess.run(
            ["bash", str(VAULT_GET)],
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin"},
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("usage", r.stderr.lower())

    def test_vault_bw_without_creds_file_fails_loudly(self):
        r = subprocess.run(
            ["bash", str(VAULT_BW), "list", "items"],
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin", "VAULT_BW_CREDS": "/nonexistent/creds.json"},
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing credentials file", r.stderr)


if __name__ == "__main__":
    unittest.main()
