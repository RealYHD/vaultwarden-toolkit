"""Live-vault integration test — gated behind VW_TOOLKIT_LIVE=1.

Read-only against a real Vaultwarden server. Asserts only counts and lengths —
secret values are never printed, logged, or compared.

Run with:
    VW_TOOLKIT_LIVE=1 VW_TOOLKIT_LIVE_ITEM=<vault item name> \\
    [VW_TOOLKIT_CREDS=/path/to/creds.json] python -m unittest tests.test_live -v
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest

LIVE = os.environ.get("VW_TOOLKIT_LIVE") == "1"
CREDS = os.environ.get("VW_TOOLKIT_CREDS", "~/.secrets/murphy/vaultwarden/murphy-agent.json")
ITEM = os.environ.get("VW_TOOLKIT_LIVE_ITEM", "")


@unittest.skipUnless(
    LIVE and ITEM,
    "set VW_TOOLKIT_LIVE=1 and VW_TOOLKIT_LIVE_ITEM=<vault item name> to run",
)
class TestLiveVault(unittest.TestCase):
    def _vault_bw(self, *args):
        env = dict(os.environ, VAULT_BW_CREDS=CREDS)
        r = subprocess.run(
            ["vault-bw", *args], capture_output=True, text=True, env=env, timeout=120
        )
        # Surface stderr truncated: bw error messages do not echo secret values.
        self.assertEqual(r.returncode, 0, f"vault-bw failed: {r.stderr[:200]}")
        return r.stdout

    def test_list_items_returns_items(self):
        items = json.loads(self._vault_bw("list", "items"))
        self.assertIsInstance(items, list)
        self.assertGreater(len(items), 0)

    def test_get_known_item_has_notes(self):
        items = json.loads(self._vault_bw("list", "items"))
        ids = [i["id"] for i in items if i.get("name") == ITEM]
        self.assertEqual(len(ids), 1, f"expected exactly 1 item named {ITEM!r}")
        item = json.loads(self._vault_bw("get", "item", ids[0]))
        notes = item.get("notes") or ""
        # The value exists — length only, never content.
        self.assertGreater(len(notes), 0)


if __name__ == "__main__":
    unittest.main()
