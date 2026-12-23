# Capability System

## Overview

The portal uses a **bitmask-based capability system** to route messages from the kernel to the correct user-space server. When a server registers, it declares which domains it handles. When the kernel posts an upcall, the portal finds a server whose capability mask includes the message's domain.

## Capability Domains

Each domain is a single bit in a 32-bit mask:

```c
#define PORTAL_CAP_FS         (1U <<  0)   // Filesystem operations
#define PORTAL_CAP_NET        (1U <<  1)   // Network / packet operations
#define PORTAL_CAP_BLOCK      (1U <<  2)   // Block device operations
#define PORTAL_CAP_INPUT      (1U <<  3)   // HID / input device operations
#define PORTAL_CAP_DISPLAY    (1U <<  4)   // Display / GPU operations
#define PORTAL_CAP_AUDIO      (1U <<  5)   // Audio device operations
#define PORTAL_CAP_USB        (1U <<  6)   // USB device operations
#define PORTAL_CAP_SENSOR     (1U <<  7)   // Sensor / accel / gyro
#define PORTAL_CAP_POWER      (1U <<  8)   // Power management
#define PORTAL_CAP_SECURITY   (1U <<  9)   // Crypto / TPM / auth
#define PORTAL_CAP_MONITOR    (1U << 30)   // Passive monitor (tee copies via TAP flag)
#define PORTAL_CAP_CUSTOM     (1U << 31)   // Vendor / application-specific
#define PORTAL_CAP_ALL        0xFFFFFFFF   // Accept everything
```

Bits 10–29 are reserved for future domains. `PORTAL_CAP_MONITOR` is
special: a monitor observes traffic — upcalls routed to other servers
are also delivered to monitors as copies flagged
`PORTAL_MSG_FLAG_TAP` with the original `route_id` preserved, so
monitors can filter per-server without consuming messages.

## Registration

A server declares its capabilities when calling `portal_open()`:

```c
// Handle only filesystem operations
portal_ctx_t *ctx = portal_open(PORTAL_CAP_FS, "my-fs-driver");

// Handle both filesystem and block operations
portal_ctx_t *ctx = portal_open(PORTAL_CAP_FS | PORTAL_CAP_BLOCK, "storage-driver");

// Accept everything (for debugging/monitoring)
portal_ctx_t *ctx = portal_open(PORTAL_CAP_ALL, "monitor");
```

## Routing

When the kernel posts a message, the portal maps the request type to a capability domain:

```c
// Built-in mapping: type's upper byte → domain
static inline uint32_t portal_req_to_cap(uint32_t type) {
    switch (type & 0xFF00) {
    case 0x0100: return PORTAL_CAP_FS;
    case 0x0200: return PORTAL_CAP_NET;
    case 0x0300: return PORTAL_CAP_BLOCK;
    case 0x0400: return PORTAL_CAP_INPUT;
    case 0x0500: return PORTAL_CAP_DISPLAY;
    case 0x0600: return PORTAL_CAP_AUDIO;
    case 0x0700: return PORTAL_CAP_USB;
    case 0x0800: return PORTAL_CAP_POWER;
    case 0x0900: return PORTAL_CAP_SECURITY;
    case 0xF000: return PORTAL_CAP_CUSTOM;
    default:     return PORTAL_CAP_CUSTOM;
    }
}
```

The routing algorithm:

1. Compute `cap = portal_req_to_cap(msg.type)`
2. Iterate server slots 0–15
3. Find the **first** server where `(server.capabilities & cap) != 0` and `server_alive == 1`
4. Post the message to that server's ring buffer

If no server matches, `portal_post_upcall()` returns `-ENODEV`.

## Multi-Server Coexistence

Multiple servers can run simultaneously, each handling different domains:

```
Server 0: "fs-driver"      caps = PORTAL_CAP_FS
Server 1: "net-driver"     caps = PORTAL_CAP_NET
Server 2: "usb-driver"     caps = PORTAL_CAP_USB
Server 3: "crypto-driver"  caps = PORTAL_CAP_SECURITY | PORTAL_CAP_BLOCK
```

The kernel routes FS messages to server 0, NET messages to server 1, etc.

### Overlapping Capabilities

If two servers register the same capability, the **first one found** (lowest slot index) receives the message. This is deterministic — the first server to connect and register gets priority.

### Broadcast

For messages that should reach **all** capable servers:

```c
// Kernel-side: send to every server with PORTAL_CAP_NET
portal_broadcast(PORTAL_REQ_NET_CTRL, PORTAL_PRIO_NORMAL, payload, len);
```

Broadcast messages have the `PORTAL_MSG_FLAG_BROADCAST` flag set.

## Runtime Capability Updates

A server can change its capabilities at runtime:

```c
// C library
portal_update_caps(ctx, PORTAL_CAP_FS | PORTAL_CAP_NET);

// DriverKit
// Automatically handled via portal_update_caps()
```

This issues a `PORTAL_IOC_UPDATE_CAPS` ioctl. The kernel updates both the server struct and the shared memory header.

## Listing Servers

Any connected server can query the full server list:

```c
struct portal_server_info info[PORTAL_MAX_SERVERS];
int count = portal_list_servers(ctx, info, PORTAL_MAX_SERVERS);

for (int i = 0; i < count; i++) {
    printf("Server %u: \"%s\" caps=0x%08x alive=%u\n",
           info[i].server_id, info[i].name,
           info[i].capabilities, info[i].alive);
}
```
