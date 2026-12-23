# portal.h API Reference

`portal.h` is the shared header used by both the kernel module and user-space library. It defines all structures, constants, and ioctl commands.

## Constants

```c
#define PORTAL_MAGIC           0x504F5254   // "PORT"
#define PORTAL_VERSION         3
#define PORTAL_DEVICE_NAME     "portal"
#define PORTAL_DEVICE_PATH     "/dev/portal"
#define PORTAL_MAX_SERVERS     16
#define PORTAL_RING_SLOTS      16           // normal ring depth
#define PORTAL_URGENT_SLOTS    4            // urgent ring depth
#define PORTAL_MAX_PAYLOAD     4096         // max payload bytes per message
#define PORTAL_SERVER_NAME_LEN 32           // max server name length
```

## Capability Defines

```c
PORTAL_CAP_FS         (1U <<  0)   // Filesystem
PORTAL_CAP_NET        (1U <<  1)   // Network
PORTAL_CAP_BLOCK      (1U <<  2)   // Block device
PORTAL_CAP_INPUT      (1U <<  3)   // Input / HID
PORTAL_CAP_DISPLAY    (1U <<  4)   // Display / GPU
PORTAL_CAP_AUDIO      (1U <<  5)   // Audio
PORTAL_CAP_USB        (1U <<  6)   // USB
PORTAL_CAP_SENSOR     (1U <<  7)   // Sensors
PORTAL_CAP_POWER      (1U <<  8)   // Power management
PORTAL_CAP_SECURITY   (1U <<  9)   // Security / crypto
PORTAL_CAP_MONITOR    (1U << 30)   // Passive monitor (tee copies via TAP flag)
PORTAL_CAP_CUSTOM     (1U << 31)   // Custom / vendor
PORTAL_CAP_ALL        0xFFFFFFFF   // All domains
```

## Priority Levels

```c
PORTAL_PRIO_NORMAL    0   // Normal ring
PORTAL_PRIO_HIGH      1   // Normal ring (higher logical priority)
PORTAL_PRIO_URGENT    2   // Urgent ring
```

## Message Flags

```c
PORTAL_MSG_FLAG_NONE      0x00
PORTAL_MSG_FLAG_URGENT    0x01   // Delivered via urgent ring
PORTAL_MSG_FLAG_RESPONSE  0x02   // Response to a previous upcall
PORTAL_MSG_FLAG_LAST      0x04   // Last in a multi-part sequence
PORTAL_MSG_FLAG_BROADCAST 0x08   // Sent to all capable servers
PORTAL_MSG_FLAG_TAP     0x10   // Monitor tee copy (CAP_MONITOR)
```

## Request Types (`portal_msg_type_t`)

### Filesystem (0x01xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_FS_READ` | 0x0100 | Read file data |
| `PORTAL_REQ_FS_WRITE` | 0x0101 | Write file data |
| `PORTAL_REQ_FS_STAT` | 0x0102 | Get file attributes |
| `PORTAL_REQ_FS_SYNC` | 0x0103 | Sync to storage |

### Network (0x02xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_NET_TX` | 0x0200 | Transmit packet |
| `PORTAL_REQ_NET_RX` | 0x0201 | Receive packet |
| `PORTAL_REQ_NET_CTRL` | 0x0202 | Control / config |

### Block (0x03xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_BLK_READ` | 0x0300 | Read sectors |
| `PORTAL_REQ_BLK_WRITE` | 0x0301 | Write sectors |
| `PORTAL_REQ_BLK_FLUSH` | 0x0302 | Flush write cache |

### Input (0x04xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_INPUT_EVENT` | 0x0400 | Input event (key/axis/button) |

### Display (0x05xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_DISP_FLIP` | 0x0500 | Page flip / vsync |
| `PORTAL_REQ_DISP_MODE` | 0x0501 | Mode set |

### Audio (0x06xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_AUDIO_WRITE` | 0x0600 | Write audio samples |
| `PORTAL_REQ_AUDIO_READ` | 0x0601 | Read audio samples |

### USB (0x07xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_USB_XFER` | 0x0700 | USB transfer |
| `PORTAL_REQ_USB_CTRL` | 0x0701 | USB control message |

### Power (0x08xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_PWR_STATE` | 0x0800 | Power state change |

### Security (0x09xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_SEC_AUTH` | 0x0900 | Authentication request |

### Custom (0xF0xx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_REQ_CUSTOM_BASE` | 0xF000 | Start of custom range |
| `PORTAL_REQ_CUSTOM_CMD` | 0xF001 | Generic custom command |

### Responses (0xFFxx)
| Type | Value | Description |
|------|-------|-------------|
| `PORTAL_RESP_OK` | 0xFF00 | Success |
| `PORTAL_RESP_ERROR` | 0xFF01 | Error (payload = error message) |
| `PORTAL_RESP_BUSY` | 0xFF02 | Server busy, retry later |

## ioctl Commands

### PORTAL_IOC_REGISTER

Register as a server with a capability mask.

```c
struct portal_register_args {
    uint32_t capabilities;                    // in: PORTAL_CAP_* bitmask
    char     name[PORTAL_SERVER_NAME_LEN];    // in: human-readable name
    uint32_t server_id;                       // out: assigned slot 0–15
    uint32_t shm_size;                        // out: mmap size in bytes
};
ioctl(fd, PORTAL_IOC_REGISTER, &args);
```

### PORTAL_IOC_UNREGISTER

Unregister this server. Sets `server_alive = 0`.

```c
ioctl(fd, PORTAL_IOC_UNREGISTER);
```

### PORTAL_IOC_KICK

Wake the kernel wait queue (signal that responses have been posted).

```c
ioctl(fd, PORTAL_IOC_KICK);
```

### PORTAL_IOC_WAIT

Block until a message arrives (normal or urgent).

```c
struct portal_wait_args {
    uint32_t timeout_ms;     // in: 0 = infinite
    uint32_t woke_urgent;    // out: 1 if urgent message waiting
};
ioctl(fd, PORTAL_IOC_WAIT, &args);
```

Returns `-ETIMEDOUT` on timeout, `-EINTR` on signal.

### PORTAL_IOC_STATS

Get per-server statistics.

```c
struct portal_stats {
    uint32_t server_id;
    uint32_t capabilities;
    uint32_t k2u_pending;
    uint32_t k2u_urg_pending;
    uint32_t u2k_pending;
    uint32_t total_upcalls;
    uint32_t total_urgent;
    uint32_t total_responses;
    char     name[PORTAL_SERVER_NAME_LEN];
};
ioctl(fd, PORTAL_IOC_STATS, &stats);
```

### PORTAL_IOC_UPDATE_CAPS

Change capabilities at runtime.

```c
struct portal_caps_args {
    uint32_t capabilities;   // new PORTAL_CAP_* bitmask
};
ioctl(fd, PORTAL_IOC_UPDATE_CAPS, &args);
```

### PORTAL_IOC_POST

Post a message into another server's k2u ring (server→server via the
kernel). This is the ctl channel portalfs uses: it writes commands to a
server's ctl file, which lands here and reaches the driver as a normal
upcall.

```c
struct portal_post_args {
    uint32_t server_id;           // in: destination slot
    uint32_t type;                // in: portal_msg_type_t
    uint32_t priority;            // in: PORTAL_PRIO_*
    uint32_t payload_len;         // in: bytes in payload[]
    uint8_t  payload[PORTAL_MAX_PAYLOAD];
};
ioctl(fd, PORTAL_IOC_POST, &args);
```

### PORTAL_IOC_PEER_STATS

Fetch ring statistics for a specific server by slot id — unlike
`PORTAL_IOC_STATS`, which is self-only. `server_id` is IN (the arg is
read before being filled).

```c
ioctl(fd, PORTAL_IOC_PEER_STATS, &stats);   // stats.server_id set in
```

### PORTAL_IOC_LIST

List all connected servers.

```c
struct portal_list_args {
    uint32_t count;          // in: max; out: actual count
    uint32_t _reserved;
    struct portal_server_info servers[PORTAL_MAX_SERVERS];
};
ioctl(fd, PORTAL_IOC_LIST, &args);
```

## Helper Function

```c
static inline uint32_t portal_req_to_cap(uint32_t type);
```

Maps a request type to its capability domain by masking the upper byte. Used by both the kernel (for routing) and user-space (for filtering).
