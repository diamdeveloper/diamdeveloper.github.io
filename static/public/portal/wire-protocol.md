# Wire Protocol

## Message Format

Every message in both ring buffers uses the same fixed-size structure:

```c
struct portal_message {
    uint32_t magic;                        // Must be 0x504F5254 ("PORT")
    uint32_t msg_id;                       // Monotonic, kernel-assigned ID
    uint32_t type;                         // portal_msg_type_t
    uint32_t flags;                        // PORTAL_MSG_FLAG_*
    uint32_t payload_len;                  // Actual bytes used in payload[]
    uint32_t priority;                     // PORTAL_PRIO_*
    uint32_t route_id;                     // k2u: destination server slot
    uint8_t  payload[4096];                // Inline data
};
```

**Total size per slot**: 4124 bytes (28-byte header + 4096-byte payload)

### Fields

| Field | Size | Description |
|-------|------|-------------|
| `magic` | 4 bytes | Always `0x504F5254`. Used for corruption detection. |
| `msg_id` | 4 bytes | Unique ID assigned by the kernel. Monotonically increasing. Responses must echo this ID. |
| `type` | 4 bytes | Message type (see Request Types below). |
| `flags` | 4 bytes | Bitfield: urgent, response, last, broadcast. |
| `payload_len` | 4 bytes | Number of valid bytes in `payload[]`. 0–4096. |
| `priority` | 4 bytes | 0 = Normal, 1 = High, 2 = Urgent. |
| `route_id` | 4 bytes | k2u only: destination server slot. TAP copies keep the original target's id so monitors can filter per-server. |
| `payload` | 4096 bytes | Raw data. Interpretation depends on `type`. |

## Shared Memory Layout

Each server gets its own mmap'd region:

```c
struct portal_shm_layout {
    // Header (offset 0)
    uint32_t magic;           // 0x504F5254
    uint32_t version;         // 3
    uint32_t server_id;       // 0–15
    uint32_t capabilities;    // PORTAL_CAP_* bitmask

    // k2u normal ring indices
    atomic   k2u_head;        // written by kernel
    atomic   k2u_tail;        // written by user-space

    // u2k ring indices
    atomic   u2k_head;        // written by user-space
    atomic   u2k_tail;        // written by kernel

    // k2u urgent ring indices
    atomic   k2u_urg_head;    // written by kernel
    atomic   k2u_urg_tail;    // written by user-space

    // Sync
    atomic   server_alive;    // 1 = connected

    uint8_t  _pad[24];        // align to 64-byte cache line

    // Ring data
    portal_message k2u_ring[16];      // normal kernel→user
    portal_message u2k_ring[16];      // user→kernel
    portal_message k2u_urgent[4];     // urgent kernel→user
};
```

**Total SHM size**: ~149 KB per server (header + 16×4124 + 16×4124 + 4×4124)

## Ring Buffer Protocol

All rings are **SPSC** (Single-Producer, Single-Consumer) bounded queues.

### Producing (writing a message)

```
1. Read tail (published by consumer) with acquire fence
2. Check if ring is full: (head - tail) & (slots - 1) == slots - 1
3. Write message at ring[head & (slots - 1)]
4. Write fence (ensure payload visible before head advance)
5. Set head = (head + 1) & (slots - 1)
6. Write fence
7. Wake consumer
```

### Consuming (reading a message)

```
1. Read head (published by producer) with acquire fence
2. Check if ring is empty: head == tail
3. Validate ring[tail & (slots - 1)].magic == PORTAL_MAGIC
4. Validate ring[tail].payload_len <= PORTAL_MAX_PAYLOAD
5. Copy message out
6. Release fence
7. Set tail = (tail + 1) & (slots - 1)
```

### Empty and Full Conditions

```
Empty:  head == tail
Full:   (head - tail) & (slots - 1) == slots - 1
Count:  (head - tail) & (slots - 1)
```

Indices wrap modulo `slots` (which is always a power of 2), so simple bitwise AND works for masking.

## Request Types

Types are namespaced by domain using the upper byte:

| Range | Domain | Examples |
|-------|--------|----------|
| `0x0100–0x01FF` | Filesystem | `FS_READ`, `FS_WRITE`, `FS_STAT`, `FS_SYNC` |
| `0x0200–0x02FF` | Network | `NET_TX`, `NET_RX`, `NET_CTRL` |
| `0x0300–0x03FF` | Block | `BLK_READ`, `BLK_WRITE`, `BLK_FLUSH` |
| `0x0400–0x04FF` | Input | `INPUT_EVENT` |
| `0x0500–0x05FF` | Display | `DISP_FLIP`, `DISP_MODE` |
| `0x0600–0x06FF` | Audio | `AUDIO_WRITE`, `AUDIO_READ` |
| `0x0700–0x07FF` | USB | `USB_XFER`, `USB_CTRL` |
| `0x0800–0x08FF` | Power | `PWR_STATE` |
| `0x0900–0x09FF` | Security | `SEC_AUTH` |
| `0xF000–0xFFFE` | Custom | `CUSTOM_CMD` and user-defined |
| `0xFF00–0xFF02` | Response | `RESP_OK`, `RESP_ERROR`, `RESP_BUSY` |

The mapping from type to capability domain is done by masking: `type & 0xFF00`.

## Message Flags

| Flag | Value | Meaning |
|------|-------|---------|
| `PORTAL_MSG_FLAG_NONE` | 0x00 | No flags |
| `PORTAL_MSG_FLAG_URGENT` | 0x01 | Message was delivered via urgent ring |
| `PORTAL_MSG_FLAG_RESPONSE` | 0x02 | This is a response to a previous upcall |
| `PORTAL_MSG_FLAG_LAST` | 0x04 | Last message in a multi-part sequence |
| `PORTAL_MSG_FLAG_BROADCAST` | 0x08 | Sent to all capable servers |
| `PORTAL_MSG_FLAG_TAP` | 0x10 | Monitor tee copy (requires `PORTAL_CAP_MONITOR`) |

## Synchronization

The portal uses **memory fences** (not locks) for ring buffer access:

- **Kernel side**: `smp_rmb()` before reading indices, `smp_wmb()` after writing data/indices
- **User-space side**: `__atomic_thread_fence(__ATOMIC_ACQUIRE)` before reads, `__ATOMIC_RELEASE` after writes
- **Wait/wake**: Kernel `wait_queue_head_t` + `wake_up_interruptible()` for blocking, user-space `PORTAL_IOC_WAIT` ioctl

This is lock-free for the common path (non-empty ring) — the only syscall is the `PORTAL_IOC_WAIT` when the ring is empty and the server needs to block.
