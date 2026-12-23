# portal_blk — Block Device Shim

## Overview

`portal_blk.ko` registers a virtual block device called **/dev/portalblk0**. All block I/O requests (read, write, flush, discard) are forwarded through the portal to a user-space `PORTAL_CAP_BLOCK` server.

## Usage

```bash
# Load with default 256 MB size
modprobe portal_blk

# Or specify a custom size
modprobe portal_blk size_mb=1024

# Start your block server
sudo ./my-block-driver &

# Format and mount
mkfs.ext4 /dev/portalblk0
mount /dev/portalblk0 /mnt

# Use it like any block device
cp /etc/hosts /mnt/
ls -la /mnt/
```

## Module Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `size_mb` | 256 | Virtual device size in megabytes |

## Operations Forwarded

| Block Operation | portal_blk_req.op | Priority |
|-----------------|-------------------|----------|
| Read sectors | `PORTAL_BLK_OP_READ` (1) | NORMAL |
| Write sectors | `PORTAL_BLK_OP_WRITE` (2) | NORMAL |
| Flush / sync | `PORTAL_BLK_OP_FLUSH` (3) | HIGH |
| Discard / trim | `PORTAL_BLK_OP_DISCARD` (4) | NORMAL |

## Request Format

```c
struct portal_blk_req {
    uint32_t op;           // PORTAL_BLK_OP_*
    uint64_t sector;       // starting sector (512-byte units)
    uint32_t nr_sectors;   // number of sectors
    uint32_t flags;        // REQ_* flags from the kernel
    // For writes: followed by sector data
};
```

## Response Format

```c
struct portal_blk_resp {
    int32_t  error;        // 0 = success, negative errno
    uint32_t size;         // bytes returned (for reads)
    // For reads: followed by sector data
};
```

## Device Properties

- **Sector size**: 512 bytes (logical), PAGE_SIZE (physical)
- **Queue depth**: 64 (blk-mq)
- **Hardware queues**: 1
- **Max sectors per request**: Limited by `PORTAL_MAX_PAYLOAD` (~7 sectors per message)

## Use Cases

- **Disk encryption**: Encrypt/decrypt sectors in user-space (like dm-crypt but user-space)
- **Deduplication**: Detect and collapse duplicate blocks
- **Thin provisioning**: Allocate storage on demand
- **Network block device**: Forward I/O over the network (like NBD but portal-based)
- **RAM disk with custom logic**: In-memory storage with compression
- **Snapshot / COW**: Copy-on-write block device for instant backups

## Example: RAM Block Server

```cpp
class RamBlock : public DKService {
    std::vector<uint8_t> storage;

public:
    bool start() override {
        storage.resize(256 * 1024 * 1024);  // 256 MB
        DKLogInfo("RAM block device ready (256 MB)");
        return true;
    }

    DKMessageResult handleMessage(const portal_message &msg) override {
        auto *req = (portal_blk_req *)msg.payload;
        size_t offset = req->sector * 512;
        size_t length = req->nr_sectors * 512;

        switch (req->op) {
        case PORTAL_BLK_OP_READ: {
            portal_blk_resp resp = {0, (uint32_t)length};
            uint8_t buf[PORTAL_MAX_PAYLOAD];
            memcpy(buf, &resp, sizeof(resp));
            memcpy(buf + sizeof(resp), storage.data() + offset, length);
            replyRaw(msg, PORTAL_RESP_OK, buf, sizeof(resp) + length);
            return DKMessageResult::Handled;
        }
        case PORTAL_BLK_OP_WRITE: {
            const uint8_t *data = msg.payload + sizeof(*req);
            memcpy(storage.data() + offset, data, length);
            portal_blk_resp resp = {0, (uint32_t)length};
            replyRaw(msg, PORTAL_RESP_OK, &resp, sizeof(resp));
            return DKMessageResult::Handled;
        }
        case PORTAL_BLK_OP_FLUSH:
            replyOK(msg);
            return DKMessageResult::Handled;
        default:
            return DKMessageResult::NotHandled;
        }
    }
};

DKDRIVER_REGISTER(RamBlock, "ram-blk", PORTAL_CAP_BLOCK);
```

## Limitations

- **Throughput**: Limited by ring buffer size and portal message overhead. Not suitable for NVMe-speed devices.
- **Max I/O per request**: ~3.5 KB (4096 payload minus header). Large I/O is split by blk-mq into multiple requests.
- **Single device**: Only `/dev/portalblk0` is created. Multiple devices need shim changes.
