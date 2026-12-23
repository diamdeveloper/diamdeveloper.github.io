# Portal Overview

## What is the Portal?

The Portal is a Linux kernel module (`portal.ko`) that creates a high-performance, bidirectional IPC bridge between kernel-space and user-space. It exposes `/dev/portal` — a character device that privileged user-space servers connect to in order to receive kernel upcalls and send responses.

Think of it as a **message bus** between the kernel and user-space, optimized for driver-like workloads where latency and throughput matter.

## Key Features

- **Zero-copy shared memory** — Messages are exchanged through mmap'd ring buffers, no syscall per message
- **Multi-server** — Up to 16 servers can connect simultaneously
- **Capability-based routing** — The kernel routes messages to the right server based on registered capability domains
- **Priority scheduling** — Three priority levels: Normal, High, Urgent (with a dedicated urgent ring)
- **Broadcast** — Send a message to all servers that handle a given domain
- **Synchronous & asynchronous** — Blocking waits with timeout, or non-blocking polling

## How It Works

### 1. Server Connects

A user-space process opens `/dev/portal` and registers with a capability mask:

```c
portal_ctx_t *ctx = portal_open(PORTAL_CAP_FS, "my-fs-driver");
```

The kernel allocates a per-server shared memory region, initializes ring buffers, and assigns a server slot (0–15).

### 2. Server Maps Shared Memory

The library automatically mmap's the shared memory region. Both kernel and user-space now have direct access to the same memory — no copying needed.

### 3. Kernel Posts Messages

When a kernel shim (or another kernel module) needs a user-space server to handle something:

```c
portal_post_upcall(PORTAL_REQ_FS_READ, PORTAL_PRIO_NORMAL, payload, len);
```

The portal finds the server with `PORTAL_CAP_FS`, writes the message to its k2u ring buffer, and wakes the server.

### 4. Server Receives and Replies

```c
struct portal_message msg;
portal_recv(ctx, &msg, -1);    // blocks until message arrives
// ... process ...
portal_reply_ok(ctx, &msg, response_data, len);
```

### 5. Kernel Reads Response

```c
struct portal_message resp;
portal_read_response(server_id, &resp, timeout_jiffies);
```

## Ring Buffer Architecture

Each server has three SPSC (Single-Producer, Single-Consumer) ring buffers:

```
┌─────────────────────────────────────────────────┐
│              Per-Server Shared Memory            │
├─────────────────────────────────────────────────┤
│  Header: magic, version, server_id, caps        │
│  Indices: k2u_head/tail, u2k_head/tail,         │
│           k2u_urg_head/tail, server_alive        │
├─────────────────────────────────────────────────┤
│  k2u_ring[16]     — kernel → user (normal)      │
│  u2k_ring[16]     — user → kernel               │
│  k2u_urgent[4]    — kernel → user (urgent)      │
└─────────────────────────────────────────────────┘
```

- **k2u (kernel-to-user)**: Kernel writes, server reads. Used for upcalls.
- **u2k (user-to-kernel)**: Server writes, kernel reads. Used for responses.
- **k2u_urgent**: Small 4-slot ring for time-critical messages. Server drains this first.

## Module Dependencies

```
portal.ko          ← core module, must be loaded first
  ├── portal_vfs.ko
  ├── portal_net.ko
  ├── portal_blk.ko
  └── portal_input.ko
```

All shims depend on `portal.ko` via `EXPORT_SYMBOL_GPL`. Linux's `depmod` handles the dependency chain automatically.
