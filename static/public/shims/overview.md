# Kernel Shims Overview

## What Are Shims?

Shims are thin kernel modules that hook into a Linux subsystem (VFS, networking, block I/O, input) and forward all operations through the portal to a user-space server. They translate the kernel's internal API into portal messages, wait for the user-space response, and return the result to the kernel.

```
Application → Linux subsystem → Shim → Portal → User-space driver
                                              ← Reply
                                Shim ← Portal ←
Application ← Linux subsystem ← Shim
```

## Why Shims?

Without shims, the portal is just a message bus — nothing actually intercepts real kernel operations. Shims are the bridge that makes user-space drivers handle real system calls.

| Without shims | With shims |
|---------------|------------|
| User-space server can receive custom commands | Server handles real `read()`, `write()`, `stat()` syscalls |
| Portal is a custom IPC mechanism | Portal replaces kernel code paths |
| Applications need portal-aware code | Applications use standard POSIX APIs |

## Available Shims

| Module | Subsystem | Creates | Server Capability |
|--------|-----------|---------|-------------------|
| `portal_vfs.ko` | VFS | `portalfs` filesystem type | `PORTAL_CAP_FS` |
| `portal_net.ko` | netdev | `portal0` virtual NIC | `PORTAL_CAP_NET` |
| `portal_blk.ko` | blk-mq | `/dev/portalblk0` block device | `PORTAL_CAP_BLOCK` |
| `portal_input.ko` | input core | Virtual input device | `PORTAL_CAP_INPUT` |

## Load Order

```bash
# portal.ko must be loaded first (provides EXPORT_SYMBOL_GPL APIs)
modprobe portal

# Load shims as needed
modprobe portal_vfs       # for portalfs
modprobe portal_net       # for portal0
modprobe portal_blk       # for portalblk0
modprobe portal_input     # for virtual input
```

`depmod` handles dependencies automatically — `modprobe portal_vfs` will auto-load `portal.ko` if it isn't already loaded.

## Shim Architecture

Every shim follows the same pattern:

1. **Register** with a Linux subsystem (VFS filesystem type, netdev, blk-mq, input device)
2. **Intercept** operations (read, write, xmit, queue_rq, event)
3. **Build** a portal message with a shim-specific header (defined in `portal_shim.h`)
4. **Call** `portal_shim_call()` — a synchronous post-and-wait helper
5. **Parse** the response
6. **Return** the result to the kernel

### Common Helper

All shims use the same synchronous call helper:

```c
static inline int portal_shim_call(
    uint32_t cap,                    // PORTAL_CAP_*
    uint32_t type,                   // PORTAL_REQ_*
    uint32_t priority,               // PORTAL_PRIO_*
    const void *payload, uint32_t len,
    struct portal_message *resp)
{
    int server_id = portal_find_server(cap);
    if (server_id < 0) return -ENODEV;

    int ret = portal_post_upcall(type, priority, payload, len);
    if (ret < 0) return ret;

    return portal_read_response(server_id, resp, PORTAL_SHIM_TIMEOUT);
}
```

Default timeout: **5 seconds** (`PORTAL_SHIM_TIMEOUT_MS`).

## Shim Request/Response Headers

Each shim defines its own message header that prefixes the payload:

- `struct portal_fs_req` / `portal_fs_resp` — filesystem operations
- `struct portal_net_req` — network packets
- `struct portal_blk_req` / `portal_blk_resp` — block I/O
- `struct portal_input_req` — input events

These are defined in `portal_shim.h` and shared between kernel shims and user-space drivers. The user-space driver casts `msg.payload` to the appropriate header type.

## Error Handling

If no user-space server is connected for a given capability:
- Shim's `portal_find_server()` returns `-ENODEV`
- The operation fails gracefully (e.g. mount fails, network xmit drops)

If the server is slow:
- Shim blocks for up to 5 seconds (`PORTAL_SHIM_TIMEOUT`)
- On timeout, returns `-ETIMEDOUT` to the kernel subsystem
- The application sees an I/O error

If the server crashes mid-operation:
- Kernel detects `server_alive == 0`
- Waiting shim returns `-ENODEV`
- New server can reconnect and take over
