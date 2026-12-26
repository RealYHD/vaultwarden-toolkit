# vaultwarden-toolkit

Host-side toolkit for [Vaultwarden](https://github.com/dani-garcia/vaultwarden) — the
self-hosted, Bitwarden-compatible password manager — built on top of the official
[`bw` CLI](https://bitwarden.com/help/cli/).

It formalizes a small, battle-tested set of conventions for letting scripts and agents
consume secrets from a Vaultwarden server **at runtime**, without keeping plaintext
copies on disk:

| Command | What it does |
| --- | --- |
| `vault-bw <bw args...>` | Run any `bw` CLI command against the vault, logging in and unlocking automatically (headless). |
| `vault-get <relative-path>` | Print the secret value (item *notes*) stored under the given vault item name. |
| `vw-rotate` | Rotate the account's API key and update every consumer that holds it — together, or not at all. |

**Security contract:** secret values never appear in this repository, in command output,
or in logs. `vw-rotate` prints HTTP statuses and booleans only.

## Install

Requires Python ≥ 3.10, `bash`, `jq`, and the Bitwarden CLI (`bw`) on PATH.

```bash
# from a checkout
uv tool install --editable .        # or: pip install .
```

Entry points land on PATH as `vault-bw`, `vault-get`, `vw-rotate`.

## Configuration

All three commands read one credentials JSON (default
`~/.secrets/murphy/vaultwarden/murphy-agent.json`; override with `VAULT_BW_CREDS` or
`VW_TOOLKIT_CREDS`). Keep it `chmod 600` and **outside** any repository:

```json
{
  "email": "agent@example.com",
  "password": "<account master password>",
  "api_key": "<API key minted in the Bitwarden web vault>",
  "client_id": "user.<uuid>",
  "server_url": "https://vault.example.com"
}
```

`client_id` and `server_url` may also come from the environment (`VAULT_BW_CLIENT_ID`,
`VW_TOOLKIT_SERVER_URL`) or from `vw-rotate` flags (`--client-id`, `--server-url`).
Nothing identifying is hardcoded in this package.

The API key is minted through the Bitwarden web vault (account settings → security) and
is the only credential the headless path needs; the account password is used solely to
unlock the local vault session.

## vault-bw

```bash
vault-bw list items          # any bw command; arguments pass through
```

On first use (or after `bw logout`) it re-authenticates with the API key through a PTY —
`bw login --apikey` prompts interactively, and the wrapper answers the prompts for you —
then unlocks the vault with the account password from the credentials file. The session
lives in the standard `bw` state directory; `BW_SESSION` is exported only for the wrapped
command.

## vault-get

```bash
vault-get services/example.token   # prints the item's notes to stdout
```

Convention: the vault item's **name** is the secret's logical path (this mirrors a
retired `~/.secrets`-style tree, which keeps existing docs and intuition intact).
Exits 1 with a clear message when the item does not exist.

## vw-rotate

```bash
vw-rotate --dry-run   # validate the current key and print the plan; mutate nothing
vw-rotate             # rotate, then update every consumer
```

Rotation calls Vaultwarden's `POST /api/accounts/rotate-api-key`; the old key dies
server-side at that moment. The tool therefore updates the credentials JSON and — when
present — `BW_CLIENTSECRET` in the Hermes env file (`~/.hermes/.env`) **together**,
aborting *before any mutation* if the env file does not contain exactly one
`BW_CLIENTSECRET` line (update-both-or-fail-loudly). Skip the env file with
`--no-hermes-env` only when no consumer reads it. After a successful rotation, restart
any long-running Hermes gateway so it picks up the new key.

## Development

```bash
pip install -e .
python -m unittest discover -s tests -v          # unit tests, no network
shellcheck src/vaultwarden_toolkit/_scripts/*    # bash lint
```

Live-vault integration test (gated, read-only, never prints values):

```bash
VW_TOOLKIT_LIVE=1 VW_TOOLKIT_LIVE_ITEM=services/example.token \
  python -m unittest tests.test_live -v
```

## Releasing

`semantic-release` (versions pinned in `package.json`) cuts releases from `master`
using Conventional Commits; `scripts/sync-version.py` keeps `pyproject.toml` and
`__init__.py` in step. Gitflow: `develop` for integration, `master` for releases.

## License

MIT — see [LICENSE](LICENSE).
