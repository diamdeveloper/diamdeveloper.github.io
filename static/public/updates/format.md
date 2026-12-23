# Update Bundle Format

How diamOS™ updates are packaged, signed, and served — and how to consume them from a server (e.g. an updates page on a website, a mirror, or a monitoring tool).

## Overview

Updates live on a plain HTTPS CDN (GitHub Pages):

```
https://diamosupdates.github.io/
├── updates.json                     ← manifest, single source of truth
└── releases/
    ├── update-2.0.1.zip             ← the bundle
    └── update-2.0.1.zip.sig         ← detached GPG signature (when signed)
```

Machines poll `updates.json` on a timer. Servers and tools can do the same — there is no API beyond static files, and no auth.

## The manifest: `updates.json`

One manifest serves every product. Each machine reads only the block
matching its product channel (`/etc/diamos-product`, stamped at image
build — `desktop`, `server`, `tablet`, `iot`) and ignores the rest.
A machine whose product has no block sees "nothing published" and
never installs another product's bundle — the selection fails closed.

```json
{
  "latest_version": "2.0.1",
  "products": {
    "desktop": {
      "latest_version": "2.0.1",
      "min_required_version": "2.0.0",
      "release_date": "2026-10-30",
      "release_notes": "february 2026\ndiamOS™ Bloom, build 2.0.1\n- bug fixes— ...",
      "archive": {
        "url": "https://diamosupdates.github.io/releases/update-2.0.1.zip",
        "sha256": "a6a3eb9b…",
        "size_bytes": 48211392,
        "signature": "https://diamosupdates.github.io/releases/update-2.0.1.zip.sig"
      }
    },
    "server": {
      "latest_version": "2027.1",
      "min_required_version": "2027.0",
      "release_date": "2026-10-30",
      "release_notes": "diamOS™ Server 2027.1 — security rollup",
      "arches": ["amd64", "arm64"],
      "archive": {
        "url": "https://diamosupdates.github.io/releases/update-server-2027.1.zip",
        "sha256": "b1c4de…",
        "size_bytes": 31200844,
        "signature": "https://diamosupdates.github.io/releases/update-server-2027.1.zip.sig"
      }
    }
  }
}
```

The top-level `latest_version` is the **legacy flat form** — daemons
that predate product channels read it as their update. Keep it
mirroring the desktop block until the whole fleet is product-aware.

### Per-product fields

Each product block uses the full schema below, plus:

| Field | Type | Meaning |
|---|---|---|
| `arches` | array, optional | Debian arch names (`amd64`, `arm64`) this block applies to. Absent = all arches. A machine whose arch isn't listed sees nothing published. |

| Field | Type | Meaning |
|---|---|---|
| `latest_version` | string | Version offered to machines. Compared against `/etc/diamos-version`. |
| `min_required_version` | string | Oldest version that may apply this update. Machines below it are told to update through an intermediate release first. |
| `release_date` | string | ISO 8601 date (`YYYY-MM-DD`) the bundle was generated. |
| `release_notes` | string | Human-readable release notes, same text as `description.txt` inside the bundle. Newlines are `\n`; may be empty. |
| `archive.url` | string | Direct URL to the bundle zip. |
| `archive.sha256` | string | SHA-256 of the zip. Machines verify before applying. |
| `archive.size_bytes` | number | Zip size; used for progress display and sanity checks. |
| `archive.signature` | string, optional | URL of the detached GPG signature. Present when the bundle was signed. |

## Product channels

A machine knows its channel from `/etc/diamos-product` — one word,
stamped at image build from the edition (`desktop`, `server`,
`tablet`, `iot`). Resolution order for `updaterd`:

1. `UPDATERD_PRODUCT` environment variable (testing)
2. `product=` in `/Library/Preferences/diamos/updaterd.conf` (admin override)
3. `/etc/diamos-product` (normal path)
4. `desktop` (fallback)

Every check/status response reports `product` and `arch` so tools can
confirm which channel a machine consumes.

### The `updater` CLI

`updaterd.py` speaks JSON; `/usr/bin/updater` speaks lines — it's the
human face for SSH sessions and the diamOS™ Console updates view:

```console
$ updater status
  product         server
  arch            arm64
  installed       2027.0

$ updater check
  product         server
  installed       2027.0
  offered         2027.1

  update available — run: sudo updater apply
```

Verbs: `status`, `check`, `apply` (download + install, root),
`download`, `defer`, `rollback`, `release-notes`.

## The bundle: `update-<version>.zip`

```
update-2.0.1.zip
├── overlay/                    ← filesystem overlay, applied as cp -avf overlay/. /
│   └── etc/
│       └── diamos-version      ← stamped to the new version by the generator
├── update.sh                   ← entry point: hooks → deploy overlay → daemon-reload
├── description.txt             ← release notes, plain UTF-8 text
├── pre-install.sh              ← optional hook, runs before overlay deploy
└── post-install.sh             ← optional hook, runs after overlay deploy
```

### `update.sh` contract

Executed by `updaterd` from the extracted bundle directory, as root, at boot (before the display manager starts) or when the user picks "Install now". Must exit `0` on success. The stock script:

1. Runs `pre-install.sh` if present
2. `cp -avf ./overlay/. /`
3. `systemctl daemon-reload`
4. Runs `post-install.sh` if present

### `description.txt`

Plain UTF-8 text — the release notes, identical to the manifest's `release_notes`. The house style follows the diamOS 1 announcements:

```
february 2026
diamOS Bloom, build 2.0.1
- bug fixes— this update includes many bug fixes such as the dock crashing randomly.
- branding fixes— fixing mismatched branding to create a consistent environment.
- improved performance— several optimisations that improve responsiveness.
- improved security— security vulnerabilities have been patched.
diamOS Bloom, 2.0.1 is now available for download.
```

## Signatures

Bundles produced on the release machine carry a detached ed25519 signature:

```
gpg --verify update-2.0.1.zip.sig update-2.0.1.zip
```

The verifying public key ships inside every diamOS install at `/usr/share/updaterd/diamos-release.gpg`. `updaterd` fails closed: bad signature → the bundle is deleted and never applied. Machines running images built before the keyring shipped accept unsigned bundles (`require_signature=false` in `/Library/Preferences/diamos/updaterd.conf`) until the fleet carries the key.

## Consuming updates from a server

### Option A — manifest only (cheapest)

Poll `updates.json`; when `latest_version` changes, render `release_notes` and `release_date` on your page. One small GET, no zip download.

### Option B — archive of every release

Fetch each `releases/update-*.zip` and extract the notes without keeping the whole bundle:

```bash
curl -sO https://diamosupdates.github.io/releases/update-2.0.1.zip
unzip -p update-2.0.1.zip description.txt
rm update-2.0.1.zip
```

`unzip -p` streams a single member to stdout — no need to extract the gigabytes of overlay.

### Integrity (recommended)

```bash
curl -sO https://diamosupdates.github.io/releases/update-2.0.1.zip
echo "$(jq -r .archive.sha256 updates.json)  update-2.0.1.zip" | shasum -a 256 -c -
```

## Version semantics

- Versions compare component-wise (`2.0.1` > `2.0.0` > `1.9.9`)
- A machine on `current` sees `latest_version` when `current < latest` **and** `current >= min_required_version`
- A machine below `min_required_version` gets the blocked reason instead of the download — publish an intermediate release rather than widening the floor casually
