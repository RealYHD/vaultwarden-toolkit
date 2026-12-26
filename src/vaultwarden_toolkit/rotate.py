#!/usr/bin/env python3
"""vw-rotate — rotate a Vaultwarden API key. Never prints secret values.

Procedure (matches the server's ``accounts/rotate-api-key`` endpoint):

1. Derive ``masterPasswordHash`` from the account password (PBKDF2 recipe below).
2. Obtain an access token with the CURRENT api key (client_credentials grant).
3. ``POST /api/accounts/rotate-api-key`` — the old key dies server-side here.
4. Update the credentials JSON and — when present — ``BW_CLIENTSECRET`` in the
   Hermes env file, so no consumer is left holding a dead key
   (update-both-or-fail-loudly; ``--no-hermes-env`` to skip the env file).
5. Verify: old key rejected, new key accepted.

``--dry-run`` performs steps 1-2 only and mutates nothing.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_CREDS_PATH = "~/.secrets/murphy/vaultwarden/murphy-agent.json"
DEFAULT_HERMES_ENV_PATH = "~/.hermes/.env"
CLIENT_VERSION = "2026.12.0"


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def pbkdf2(password: bytes, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password, salt, iterations, dklen=32)


def master_password_hash(email: str, password: str) -> str:
    """Vaultwarden/Bitwarden masterPasswordHash recipe (registration-proven).

    salt   = email.strip().lower()
    master = PBKDF2-SHA256(password, salt, 600000, 32)
    hash   = base64(PBKDF2-SHA256(master, password, 1, 32))
    """
    salt = email.strip().lower().encode()
    master_key = pbkdf2(password.encode(), salt, 600000)
    return b64(pbkdf2(master_key, password.encode(), 1))


def http_json(url, data=None, headers=None, method=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode() or "{}")
        except Exception:  # noqa: BLE001 - non-JSON error bodies are fine to ignore
            body = {}
        return exc.code, body


def token_request(server_url: str, client_id: str, api_key: str):
    """client_credentials grant. The scope must be exactly 'api'."""
    form = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": api_key,
            "scope": "api",
            "device_identifier": "vw-rotate",
            "device_name": "vw-rotate",
            "device_type": "0",
            "device_display_name": "vw-rotate",
        }
    ).encode()
    return http_json(
        server_url.rstrip("/") + "/identity/connect/token",
        form,
        {
            "Content-Type": "application/x-www-form-urlencoded",
            "Bitwarden-Client-Version": CLIENT_VERSION,
        },
    )


def load_creds(path):
    creds = json.loads(Path(path).read_text())
    missing = [k for k in ("email", "password", "api_key") if not creds.get(k)]
    if missing:
        raise SystemExit(
            f"vw-rotate: credentials file {path} missing keys: {', '.join(missing)}"
        )
    return creds


def resolve(args):
    creds_path = Path(
        os.path.expanduser(
            args.creds
            or os.environ.get("VW_TOOLKIT_CREDS")
            or DEFAULT_CREDS_PATH
        )
    )
    creds = load_creds(creds_path)
    server_url = (
        args.server_url
        or os.environ.get("VW_TOOLKIT_SERVER_URL")
        or creds.get("server_url")
    )
    client_id = (
        args.client_id
        or os.environ.get("VAULT_BW_CLIENT_ID")
        or creds.get("client_id")
    )
    if not server_url:
        raise SystemExit(
            "vw-rotate: server_url not configured "
            "(--server-url, VW_TOOLKIT_SERVER_URL, or 'server_url' in the credentials JSON)"
        )
    if not client_id:
        raise SystemExit(
            "vw-rotate: client_id not configured "
            "(--client-id, VAULT_BW_CLIENT_ID, or 'client_id' in the credentials JSON)"
        )
    return creds_path, creds, server_url.rstrip("/"), client_id


def count_env_matches(env_text: str) -> int:
    return len(re.findall(r"(?m)^BW_CLIENTSECRET=", env_text))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="vw-rotate",
        description="Rotate a Vaultwarden API key. Never prints secret values.",
    )
    parser.add_argument(
        "--creds",
        help=f"credentials JSON path (default: $VW_TOOLKIT_CREDS or {DEFAULT_CREDS_PATH})",
    )
    parser.add_argument("--server-url", help="Vaultwarden base URL")
    parser.add_argument("--client-id", help="OAuth client_id (user.<uuid>)")
    parser.add_argument(
        "--hermes-env-path",
        default=DEFAULT_HERMES_ENV_PATH,
        help="env file to update BW_CLIENTSECRET in (default: ~/.hermes/.env)",
    )
    parser.add_argument(
        "--no-hermes-env",
        action="store_true",
        help="do not touch the env file (default: update it when present)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the current key and print the plan; mutate nothing",
    )
    args = parser.parse_args(argv)

    creds_path, creds, server_url, client_id = resolve(args)
    email, password, old_key = creds["email"], creds["password"], creds["api_key"]
    mph = master_password_hash(email, password)

    status, body = token_request(server_url, client_id, old_key)
    access = body.get("access_token")
    print(f"token with current key: HTTP {status}")
    if status != 200 or not access:
        raise SystemExit(
            "vw-rotate: cannot get a token with the current key; aborting (nothing changed)"
        )

    env_path = Path(os.path.expanduser(args.hermes_env_path))
    env_exists = env_path.is_file()

    if args.dry_run:
        print("dry run: current key accepted; rotation would now:")
        print(f"  1. POST {server_url}/api/accounts/rotate-api-key")
        print(f"  2. update {creds_path} (api_key)")
        if not args.no_hermes_env:
            if env_exists:
                n = count_env_matches(env_path.read_text())
                print(f"  3. update BW_CLIENTSECRET in {env_path} (matches found: {n})")
                if n != 1:
                    print(
                        "vw-rotate: env file check would fail "
                        "(expected exactly 1 BW_CLIENTSECRET line)",
                        file=sys.stderr,
                    )
                    return 1
            else:
                print(f"  3. skip env file ({env_path} not present)")
        print("  4. verify old key dead / new key alive")
        return 0

    # update-both-or-fail-loudly: validate the env file BEFORE any mutation,
    # so a mismatch never leaves creds updated and env stale (or vice versa).
    if not args.no_hermes_env and env_exists:
        n = count_env_matches(env_path.read_text())
        if n != 1:
            raise SystemExit(
                f"vw-rotate: {env_path} has {n} BW_CLIENTSECRET lines "
                "(expected exactly 1); aborting before any change"
            )

    status, body = http_json(
        server_url + "/api/accounts/rotate-api-key",
        json.dumps({"masterPasswordHash": mph}).encode(),
        {
            "Authorization": f"Bearer {access}",
            "Content-Type": "application/json",
            "Bitwarden-Client-Version": CLIENT_VERSION,
        },
    )
    print(f"rotate-api-key: HTTP {status}")
    if status != 200 or not body.get("apiKey"):
        raise SystemExit(
            f"vw-rotate: rotation failed (HTTP {status}); the old key may still be active"
        )
    new_key = body["apiKey"]

    # The old key is already dead server-side — persist the new one immediately.
    creds["api_key"] = new_key
    creds_path.write_text(json.dumps(creds, indent=2))
    os.chmod(creds_path, 0o600)
    print(f"updated: {creds_path}")

    if not args.no_hermes_env:
        if env_exists:
            text = env_path.read_text()
            text2, _n = re.subn(
                r"(?m)^BW_CLIENTSECRET=.*$",
                f"BW_CLIENTSECRET={new_key}",
                text,
                count=1,
            )
            env_path.write_text(text2)
            print(f"updated: BW_CLIENTSECRET in {env_path}")
            print(
                "note: restart the long-running Hermes gateway so it picks up the new key"
            )
        else:
            print(f"note: {env_path} not present; skipped env update")

    old_status, _ = token_request(server_url, client_id, old_key)
    new_status, new_body = token_request(server_url, client_id, new_key)
    print(f"old key now: HTTP {old_status} (expect non-200)")
    print(
        f"new key now: HTTP {new_status} (expect 200), "
        f"token issued: {bool(new_body.get('access_token'))}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
