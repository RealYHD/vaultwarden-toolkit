"""Unit tests for vw-rotate: frozen crypto vectors + pure logic. No network."""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vaultwarden_toolkit import rotate  # noqa: E402

# Frozen known-answer vector, computed 2026-12-26 with the proven recipe:
#   master_key = PBKDF2-SHA256(password, email.strip().lower(), 600000, 32)
#   mph        = base64(PBKDF2-SHA256(master_key, password, 1, 32))
# The email is deliberately mixed-case: it locks the strip().lower() behavior.
FROZEN_EMAIL = "Rotate-Test@Example.COM"
FROZEN_PASSWORD = "frozen-vector-password"
FROZEN_MASTER_KEY_HEX = (
    "41bfbceb2c2349eb6bdd0d3c2c2cc415ed83fdcfcfc8843da07edcfc0b85e0a1"
)
FROZEN_MPH = "r/v1Fljy8umRsIKMS6/RIMB0haByTYChn+Glt4KoydE="


class TestCryptoRecipe(unittest.TestCase):
    def test_master_key_frozen_vector(self):
        salt = FROZEN_EMAIL.strip().lower().encode()
        master_key = rotate.pbkdf2(FROZEN_PASSWORD.encode(), salt, 600000)
        self.assertEqual(master_key.hex(), FROZEN_MASTER_KEY_HEX)

    def test_master_password_hash_frozen_vector(self):
        self.assertEqual(
            rotate.master_password_hash(FROZEN_EMAIL, FROZEN_PASSWORD), FROZEN_MPH
        )

    def test_email_normalization_is_stable(self):
        # strip().lower() means padded/lowercased input hashes identically.
        self.assertEqual(
            rotate.master_password_hash(
                "  " + FROZEN_EMAIL.lower() + "  ", FROZEN_PASSWORD
            ),
            FROZEN_MPH,
        )


class TestTokenForm(unittest.TestCase):
    def test_scope_is_exactly_api(self):
        # The identity endpoint rejects anything but scope=api for API keys.
        captured = {}

        def fake_http(url, data=None, headers=None, **kwargs):
            captured["url"] = url
            captured["form"] = urllib.parse.parse_qs(data.decode())
            return 200, {"access_token": "***"}

        original = rotate.http_json
        rotate.http_json = fake_http
        try:
            rotate.token_request("https://vault.example.test", "user.x", "key")
        finally:
            rotate.http_json = original

        self.assertEqual(captured["url"], "https://vault.example.test/identity/connect/token")
        self.assertEqual(captured["form"]["scope"], ["api"])
        self.assertEqual(captured["form"]["grant_type"], ["client_credentials"])
        self.assertIn("device_identifier", captured["form"])


class TestEnvUpdate(unittest.TestCase):
    def test_count_env_matches(self):
        self.assertEqual(rotate.count_env_matches("BW_CLIENTSECRET=***\nOTHER=1\n"), 1)
        self.assertEqual(
            rotate.count_env_matches("BW_CLIENTSECRET=a\nBW_CLIENTSECRET=b\n"), 2
        )
        self.assertEqual(rotate.count_env_matches("OTHER=1\n"), 0)

    def test_subn_roundtrip(self):
        text = "A=1\nBW_CLIENTSECRET=***\nB=2\n"
        text2, n = re.subn(
            r"(?m)^BW_CLIENTSECRET=.*$", "BW_CLIENTSECRET=***", text, count=1
        )
        self.assertEqual(n, 1)
        self.assertEqual(text2, "A=1\nBW_CLIENTSECRET=***\nB=2\n")


class TestCredsLoading(unittest.TestCase):
    def test_missing_keys_fail_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "creds.json"
            p.write_text(json.dumps({"email": "a@b.c"}))  # missing password/api_key
            args = type("A", (), {"creds": str(p), "server_url": None, "client_id": None})()
            with self.assertRaises(SystemExit) as cm:
                rotate.resolve(args)
            self.assertIn("missing keys", str(cm.exception))

    def test_unconfigured_server_or_client_id_fails_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "creds.json"
            p.write_text(
                json.dumps({"email": "a@b.c", "password": "pw", "api_key": "k"})
            )
            args = type("A", (), {"creds": str(p), "server_url": None, "client_id": None})()
            with self.assertRaises(SystemExit) as cm:
                rotate.resolve(args)
            self.assertIn("server_url not configured", str(cm.exception))


class TestCliSurface(unittest.TestCase):
    def test_help_parses_without_network(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with self.assertRaises(SystemExit) as cm:
                rotate.main(["--help"])
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("--dry-run", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
