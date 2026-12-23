# libportal API Reference

`libportal.so` is the C user-space library that wraps the portal kernel interface. Header: `server_api.h`.

## Lifecycle

### portal_open

```c
portal_ctx_t *portal_open(uint32_t capabilities, const char *name);
```

Open `/dev/portal`, register with the given capability mask and human-readable name, and mmap the per-server shared memory.

**Parameters:**
- `capabilities` — Bitmask of `PORTAL_CAP_*` values. Must not be 0.
- `name` — Server name (up to 31 characters). Used for diagnostics. Pass `NULL` for "unnamed".

**Returns:** Opaque context pointer on success, `NULL` on failure (check `errno`).

**Common errors:**
- `EPERM` — not running as root / missing `CAP_SYS_ADMIN`
- `ENOSPC` — all 16 server slots full
- `EINVAL` — capabilities is 0
- `EPROTO` — shared memory magic mismatch (kernel/user version mismatch)

---

### portal_close

```c
void portal_close(portal_ctx_t *ctx);
```

Unregister from the portal, unmap shared memory, close the file descriptor, and free the context. Safe to call with `NULL`.

---

## Receiving Messages

### portal_recv

```c
int portal_recv(portal_ctx_t *ctx, struct portal_message *msg, int timeout_ms);
```

Receive the next message, checking the **urgent ring first**, then the normal ring.

**Parameters:**
- `ctx` — Portal context from `portal_open()`
- `msg` — Output: filled with the next message
- `timeout_ms` — `0` = non-blocking, `>0` = block up to N ms, `-1` = block forever

**Returns:** `0` on success, `-1` on error/timeout.

**Common errors:**
- `EAGAIN` — non-blocking and no messages available
- `ETIMEDOUT` — timeout expired
- `EINTR` — interrupted by signal
- `EPROTO` — corrupted message (magic mismatch, skipped)

---

### portal_recv_urgent

```c
int portal_recv_urgent(portal_ctx_t *ctx, struct portal_message *msg);
```

Receive from the urgent ring only (non-blocking). Returns `0` on success, `-1` if empty (`errno = EAGAIN`).

---

## Sending Messages

### portal_send

```c
int portal_send(portal_ctx_t *ctx, uint32_t type, uint32_t msg_id,
                uint32_t flags, const void *payload, uint32_t len);
```

Post a message to the user-to-kernel ring.

**Parameters:**
- `type` — Message type (`PORTAL_RESP_OK`, custom types, etc.)
- `msg_id` — Should echo the request's `msg_id` for responses
- `flags` — `PORTAL_MSG_FLAG_RESPONSE` for replies, `0` for independent commands
- `payload` — Data to send (can be `NULL` if `len` is 0)
- `len` — Payload length (0–4096)

**Returns:** `0` on success, `-1` on error.

**Common errors:**
- `ENOSPC` — u2k ring is full
- `EMSGSIZE` — payload > 4096 bytes

---

### portal_reply (inline)

```c
static inline int portal_reply(portal_ctx_t *ctx,
                               const struct portal_message *req,
                               uint32_t type,
                               const void *payload, uint32_t len);
```

Convenience: reply to a received message with `PORTAL_MSG_FLAG_RESPONSE` set.

---

### portal_reply_ok (inline)

```c
static inline int portal_reply_ok(portal_ctx_t *ctx,
                                  const struct portal_message *req,
                                  const void *payload, uint32_t len);
```

Convenience: reply with `PORTAL_RESP_OK`.

---

### portal_reply_error (inline)

```c
static inline int portal_reply_error(portal_ctx_t *ctx,
                                     const struct portal_message *req,
                                     const char *errmsg);
```

Convenience: reply with `PORTAL_RESP_ERROR` and an error string payload.

---

### portal_post_to_server

```c
int portal_post_to_server(portal_ctx_t *ctx, uint32_t server_id,
                          uint32_t type, uint32_t priority,
                          const void *payload, uint32_t len);
```

Post a message into **another** server's k2u ring (server→server via the
kernel, `PORTAL_IOC_POST`). The ctl channel portalfs uses: it writes
commands to a server's ctl file, which lands here and reaches the
driver as a normal upcall.

**Returns:** `0` on success, `-1` on error (`ENODEV` if no such server).

---

## Capabilities

### portal_update_caps

```c
int portal_update_caps(portal_ctx_t *ctx, uint32_t new_capabilities);
```

Update this server's capability mask at runtime. The kernel immediately starts/stops routing messages based on the new mask.

---

## Diagnostics

### portal_get_stats

```c
int portal_get_stats(portal_ctx_t *ctx, struct portal_stats *stats);
```

Fetch ring statistics for this server: pending messages, totals, server info.

---

### portal_peer_stats

```c
int portal_peer_stats(portal_ctx_t *ctx, uint32_t server_id,
                      struct portal_stats *stats);
```

Fetch ring statistics for another server by slot id
(`PORTAL_IOC_PEER_STATS` — unlike `portal_get_stats`, which is
self-only). Returns `0`, or `-1` with `errno = ENODEV` if absent.

---

### portal_list_servers

```c
int portal_list_servers(portal_ctx_t *ctx,
                        struct portal_server_info *info,
                        int max_count);
```

List all connected servers. Fills `info[]` with up to `max_count` entries. Returns actual count, or `-1` on error.

---

### portal_is_alive

```c
bool portal_is_alive(portal_ctx_t *ctx);
```

Returns `true` if the portal connection is healthy (shared memory valid, `server_alive` flag set).

---

### portal_server_id

```c
uint32_t portal_server_id(portal_ctx_t *ctx);
```

Get this server's assigned slot ID (0–15).

---

### portal_fd

```c
int portal_fd(portal_ctx_t *ctx);
```

Get the raw file descriptor for integration with `epoll()`, `select()`, or `poll()`.

---

## Example: Minimal Server

```c
#include <portal/server_api.h>
#include <stdio.h>

int main(void) {
    portal_ctx_t *ctx = portal_open(PORTAL_CAP_CUSTOM, "echo-server");
    if (!ctx) { perror("portal_open"); return 1; }

    printf("Connected as server #%u\n", portal_server_id(ctx));

    struct portal_message msg;
    while (portal_recv(ctx, &msg, -1) == 0) {
        printf("Got type=0x%04x len=%u\n", msg.type, msg.payload_len);
        portal_reply_ok(ctx, &msg, msg.payload, msg.payload_len);
    }

    portal_close(ctx);
    return 0;
}
```

Compile:
```bash
gcc -o echo-server echo-server.c -lportal
sudo ./echo-server
```
