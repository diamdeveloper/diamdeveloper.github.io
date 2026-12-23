# diamFS API

diamFS is diamOS's per-user file indexing daemon. It watches your home
directory with inotify, keeps a SQLite index of every file's name, path,
type and metadata, and serves queries to any application running as the
same user — the Files app, Lexi, Music, or your own software.

This document is the contract for talking to it. Everything here is
stable enough to build third-party apps on.

## What ships

| Component | Path | Purpose |
|-----------|------|---------|
| `diamfsd` | `/usr/bin/diamfsd` | The indexing daemon (runs per-user) |
| `libdiamfs-client.so` | `/usr/lib/libdiamfs-client.so.1` | Shared C client library |
| Headers | `/usr/include/diamfs/` | `client.h`, `diamfs_types.h`, `database.h` |
| pkg-config | `/usr/lib/pkgconfig/diamfs-client.pc` | `cflags`/`libs` for build systems |
| `diamfs-query` | `/usr/bin/diamfs-query` | CLI search tool |
| `diamfs-ctl` | `/usr/bin/diamfs-ctl` | CLI daemon control (`stats`, `shutdown`) |

The daemon is started automatically for every user session by the
systemd **user** service `diamfs.service` (enabled in
`default.target.wants`). Check it with:

```sh
systemctl --user status diamfs
```

## Daemon layout

- **Socket:** `/tmp/diamfs-<uid>.sock` — one per user, mode `0600`
- **Index:** `~/.local/share/diamfs/diamfs.db` (SQLite)
- **Scope:** `$HOME` (override with `diamfsd -d <dir>`); hidden files
  and the diamFS database itself are excluded
- **Updates:** inotify watches keep the index live as files change

## Using the API

Pick whichever fits your language. All of them talk to the same daemon.

### Command line

```sh
diamfs-query "report"          # substring search on file names
diamfs-query -t photo vacation # only photos
diamfs-query -s                # index statistics
diamfs-ctl stats               # same, via control tool
diamfs-ctl shutdown            # stop the daemon (systemd restarts it)
```

### C / C++ — libdiamfs-client

Link with `pkg-config --cflags --libs diamfs-client` (or
`-ldiamfs-client -I/usr/include/diamfs`).

```c
#include <diamfs/client.h>
#include <stdio.h>

int main(void) {
    diamfs_client_t client;
    diamfs_query_result_t result;
    char sock[64];
    snprintf(sock, sizeof(sock), "/tmp/diamfs-%d.sock", getuid());

    if (diamfs_client_connect(&client, sock) != 0) {
        fprintf(stderr, "diamFS not running\n");
        return 1;
    }

    if (diamfs_client_query(&client, "invoice", &result) == 0) {
        for (size_t i = 0; i < result.count; i++)
            printf("%s\n", result.objects[i].path);
        free(result.objects);
    }

    diamfs_client_disconnect(&client);
    return 0;
}
```

Client functions (`client.h`):

| Function | Description |
|----------|-------------|
| `diamfs_client_connect(client, socket_path)` | Connect to the daemon socket |
| `diamfs_client_disconnect(client)` | Close the connection |
| `diamfs_client_query(client, pattern, result)` | Substring search on file **names** |
| `diamfs_client_get_by_id(client, id, obj)` | Fetch one object by index ID |
| `diamfs_client_get_by_path(client, path, obj)` | Fetch one object by absolute path |
| `diamfs_client_get_by_type(client, type, result)` | All objects of a type (max 1000) |
| `diamfs_client_get_stats(client, stats)` | Index statistics |
| `diamfs_client_shutdown(client)` | Ask the daemon to exit |
| `diamfs_type_to_string(type)` | Human-readable type name |

Query results are `diamfs_query_result_t` — an array of
`diamfs_object_t` plus `count`/`capacity`. Free the array with
`free(result.objects)` when done.

### Vala / other languages — the wire protocol

If your language can't link the C library, the protocol is a single
request/response exchange over the Unix socket. It uses native C struct
layout — same endianness and alignment as the host (little-endian on
x86-64 and arm64). All integers are fixed-width; `time_t` and `size_t`
are 64-bit.

**Request** — send exactly 536 bytes:

```
offset  size  field
0       4     type          (int32, message type — see table)
4       4     _pad          (alignment padding)
8       512   query         (char[], NUL-padded; pattern or path)
520     4     object_type   (int32, for GET_BY_TYPE)
524     4     _pad          (alignment padding)
528     8     object_id     (uint64, for GET_BY_ID)
```

**Response** — 272-byte header, then payload:

```
offset  size  field
0       4     success       (int32, 1 = ok)
4       4     error_code    (int32, currently unused/-1 on failure)
8       256   error_msg     (char[], NUL-padded)
264     8     result_count  (uint64)
```

Payload follows the header, sized by `result_count`:

- `QUERY`, `GET_BY_TYPE` → `result_count` × 4440-byte objects
- `GET_BY_ID`, `GET_BY_PATH` → one 4440-byte object
- `STATS` → one 40-byte stats struct
- `SHUTDOWN` → no response; the daemon just exits

**Object record** (4440 bytes each):

```
offset  size  field
0       8     id            (uint64, index ID)
8       4096  path          (char[], absolute path)
4104    256   name          (char[], file name)
4360    32    extension     (char[], e.g. ".pdf" — may be empty)
4392    4     type          (int32, see type table)
4400    8     size          (uint64, bytes; 0 for directories)
4408    8     created       (int64, Unix time)
4416    8     modified      (int64, Unix time)
4424    8     indexed       (int64, Unix time)
4432    4     is_directory  (int32, 0/1)
```

**Stats record** (40 bytes): `total_objects`, `total_files`,
`total_directories` (uint64 each), `indexed_size` (uint64 bytes),
`last_index_time` (int64 Unix time).

**Message types:**

| Value | Name | `query` field | `object_type` | `object_id` |
|-------|------|---------------|---------------|-------------|
| 1 | `QUERY` | name substring | — | — |
| 2 | `GET_BY_ID` | — | — | object ID |
| 3 | `GET_BY_PATH` | absolute path | — | — |
| 4 | `GET_BY_TYPE` | — | type filter | — |
| 5 | `STATS` | — | — | — |
| 6 | `REINDEX` | *(reserved — not yet implemented)* | | |
| 7 | `SHUTDOWN` | — | — | — |

**Object types:** `0` Unknown, `1` Folder, `2` Audio, `3` Video,
`4` Photo, `5` Document, `6` Executable, `7` Archive, `8` Text,
`9` Code.

A Python sketch of a raw client:

```python
import socket, struct, os

SOCK = f"/tmp/diamfs-{os.getuid()}.sock"
# '<' = standard sizes, no alignment padding — the 4x fields below are
# the explicit padding bytes the C compiler inserts.
REQ = struct.Struct("<i4x512si4xQ")                 # 536 bytes
HDR = struct.Struct("<i i 256s Q")                 # 272 bytes
OBJ = struct.Struct("<Q4096s256s32si4xQqqqi4x")    # 4440 bytes

def _recv_all(s, n):
    data = b""
    while len(data) < n:
        chunk = s.recv(n - len(data))
        if not chunk:
            raise ConnectionError("diamFS closed early")
        data += chunk
    return data

def query(pattern):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(SOCK)
    s.sendall(REQ.pack(1, pattern.encode(), 0, 0))
    ok, err, msg, count = HDR.unpack(_recv_all(s, HDR.size))
    if not ok:
        return []
    data = _recv_all(s, count * OBJ.size)
    return [OBJ.unpack_from(data, i * OBJ.size) for i in range(count)]
```

> The C struct layouts above assume default LP64 alignment with no
> padding surprises — verify against `sizeof()` if you target an
> unusual platform. When in doubt, link `libdiamfs-client` instead;
> it's the supported path and absorbs any layout change.

## Query semantics

- `QUERY` matches a **case-insensitive substring of the file name**
  (not the full path). The daemon wraps your pattern in `%…%` for SQL
  `LIKE`, so `%` and `_` in your pattern act as wildcards.
- Results are ordered by name and capped at **1000** per query.
- `GET_BY_TYPE` returns up to 1000 objects of that type, also by name.
- The index only covers `$HOME`. Files outside the home directory are
  invisible to the API.

## Security model

- The daemon runs **as you, per user session** — it can only ever see
  your files, and the socket is mode `0600`, so other users on the
  machine cannot connect, query, or shut it down.
- There is no authentication *within* your session: any process running
  as you can use the API. That's deliberate — it's your index.
- `SHUTDOWN` stops the daemon; systemd restarts it after 5 seconds, so
  it's safe to call but pointless to rely on.

## Stability

The socket protocol is **version 1**. The C client library is the
supported interface for compiled apps; the wire format is documented
for scripting languages and is not expected to change without notice,
but new message types may be appended. If you need something the API
doesn't expose yet, file it — the daemon is small and additions are cheap.
