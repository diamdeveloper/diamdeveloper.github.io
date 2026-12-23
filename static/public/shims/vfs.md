# portal_vfs — Filesystem Shim

## Overview

`portal_vfs.ko` registers a filesystem type called **portalfs**. When mounted, all file operations — read, write, lookup, stat, readdir, create, mkdir, unlink — are forwarded through the portal to a user-space `PORTAL_CAP_FS` server.

This is similar to FUSE, but uses shared memory ring buffers instead of `/dev/fuse`, making it lower latency.

## Usage

```bash
# Load the shim
modprobe portal_vfs

# Start your filesystem server (must be running before mount)
sudo ./my-fs-driver &

# Mount
mount -t portalfs none /mnt/portal

# Use it like any filesystem
ls /mnt/portal
echo "hello" > /mnt/portal/test.txt
cat /mnt/portal/test.txt

# Unmount
umount /mnt/portal
```

## Operations Forwarded

| VFS Operation | portal_fs_req.op | Portal Type |
|---------------|------------------|-------------|
| `lookup()` | `PORTAL_FS_OP_LOOKUP` (1) | `PORTAL_REQ_FS_READ` |
| `read()` | `PORTAL_FS_OP_READ` (2) | `PORTAL_REQ_FS_READ` |
| `write()` | `PORTAL_FS_OP_WRITE` (3) | `PORTAL_REQ_FS_WRITE` |
| `getattr()` | `PORTAL_FS_OP_GETATTR` (4) | `PORTAL_REQ_FS_STAT` |
| `setattr()` | `PORTAL_FS_OP_SETATTR` (5) | `PORTAL_REQ_FS_STAT` |
| `mkdir()` | `PORTAL_FS_OP_MKDIR` (6) | `PORTAL_REQ_FS_WRITE` |
| `rmdir()` | `PORTAL_FS_OP_RMDIR` (7) | `PORTAL_REQ_FS_WRITE` |
| `unlink()` | `PORTAL_FS_OP_UNLINK` (8) | `PORTAL_REQ_FS_WRITE` |
| `create()` | `PORTAL_FS_OP_CREATE` (9) | `PORTAL_REQ_FS_WRITE` |
| `readdir()` | `PORTAL_FS_OP_READDIR` (10) | `PORTAL_REQ_FS_READ` |
| `fsync()` | `PORTAL_FS_OP_SYNC` (11) | `PORTAL_REQ_FS_SYNC` |

## Request Format

```c
struct portal_fs_req {
    uint32_t op;           // PORTAL_FS_OP_*
    uint64_t ino;          // inode number
    uint64_t offset;       // file offset (for read/write)
    uint32_t size;         // requested byte count
    uint32_t flags;        // open flags, mode bits
    uint32_t name_len;     // filename length (for lookup/create/unlink)
    // followed by: name bytes (if name_len > 0)
    // followed by: data bytes (for write)
};
```

## Response Format

```c
struct portal_fs_resp {
    int32_t  error;        // 0 = success, negative errno on error
    uint32_t size;         // bytes returned (read) or written (write)
    uint64_t ino;          // inode number (for lookup/create)
    uint32_t mode;         // file mode (for getattr/lookup)
    uint64_t file_size;    // file size in bytes (for getattr)
    // followed by: data bytes (for read/readdir)
};
```

## Readdir Format

For `PORTAL_FS_OP_READDIR`, the response data after `portal_fs_resp` is packed directory entries:

```
For each entry:
  uint64_t ino        (8 bytes)  — inode number
  uint32_t type       (4 bytes)  — DT_REG, DT_DIR, etc.
  uint16_t name_len   (2 bytes)  — filename length
  char     name[]     (variable) — filename (not null-terminated)
```

Entries are packed back-to-back until `portal_fs_resp.size` bytes consumed.

## Example: In-Memory Filesystem Server

```cpp
#include <driverkit/DriverKit.h>
#include <portal_shim.h>
#include <map>
#include <string>
#include <vector>

using namespace dk;

struct File {
    uint64_t ino;
    uint32_t mode;
    std::vector<uint8_t> data;
    std::string name;
};

class MemFS : public DKService {
    std::map<uint64_t, File> files;
    uint64_t next_ino = 2;

public:
    bool start() override {
        // Create root directory
        files[1] = {1, S_IFDIR | 0755, {}, "/"};
        DKLogInfo("in-memory filesystem ready");
        return true;
    }

    DKMessageResult handleMessage(const portal_message &msg) override {
        auto *req = (portal_fs_req *)msg.payload;

        switch (req->op) {
        case PORTAL_FS_OP_LOOKUP:
            return doLookup(msg, req);
        case PORTAL_FS_OP_READ:
            return doRead(msg, req);
        case PORTAL_FS_OP_WRITE:
            return doWrite(msg, req);
        case PORTAL_FS_OP_CREATE:
            return doCreate(msg, req);
        // ... implement other ops ...
        default:
            return DKMessageResult::NotHandled;
        }
    }

    // ... operation implementations ...
};

DKDRIVER_REGISTER(MemFS, "memfs", PORTAL_CAP_FS);
int main(int argc, char *argv[]) { return dk::driverkit_main(argc, argv); }
```

## Limitations

- **Max file size per read/write**: ~4 KB (limited by `PORTAL_MAX_PAYLOAD` minus header overhead). Large files require chunked reads.
- **No page cache integration**: portalfs does not use the kernel page cache. Every read/write goes through the portal.
- **No atime/mtime**: The shim does not track timestamps internally; the server must maintain them.
