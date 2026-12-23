# Tutorial: User-Space Filesystem Driver

This tutorial walks you through building a complete in-memory filesystem that handles real `read()`, `write()`, `mkdir()`, and `ls` operations via the portal VFS shim.

## Architecture

```
Application: cat /mnt/portal/hello.txt
  → VFS → portalfs (portal_vfs.ko)
    → Portal → your FS server (this tutorial)
      → server reads from in-memory store
    ← reply with file data
  ← VFS returns data to application
```

## Prerequisites

```bash
sudo modprobe portal
sudo modprobe portal_vfs
```

## The Complete Driver

Create `memfs_driver.cpp`:

```cpp
#include <driverkit/DriverKit.h>

extern "C" {
#include <portal_shim.h>
}

#include <map>
#include <string>
#include <vector>
#include <cstring>
#include <sys/stat.h>

using namespace dk;

/* ── In-Memory File Entry ─────────────────────────────────────────────── */

struct FSEntry {
    uint64_t              ino;
    uint32_t              mode;
    std::string           name;
    std::vector<uint8_t>  data;       // file content
    uint64_t              parent_ino; // parent directory inode
};

/* ── The Filesystem Driver ────────────────────────────────────────────── */

class MemFS : public DKService {
    std::map<uint64_t, FSEntry>  m_entries;  // ino → entry
    std::map<std::pair<uint64_t, std::string>, uint64_t> m_names;
                                              // (parent_ino, name) → ino
    uint64_t m_nextIno = 2;

    uint64_t allocIno() { return m_nextIno++; }

    FSEntry *findByIno(uint64_t ino) {
        auto it = m_entries.find(ino);
        return (it != m_entries.end()) ? &it->second : nullptr;
    }

    FSEntry *lookup(uint64_t parent_ino, const char *name, uint32_t name_len) {
        std::string n(name, name_len);
        auto it = m_names.find({parent_ino, n});
        if (it == m_names.end()) return nullptr;
        return findByIno(it->second);
    }

    void sendFSResp(const portal_message &msg, int32_t error,
                    uint32_t size, uint64_t ino, uint32_t mode,
                    uint64_t file_size,
                    const void *data = nullptr, uint32_t data_len = 0) {
        uint8_t buf[PORTAL_MAX_PAYLOAD];
        portal_fs_resp *resp = (portal_fs_resp *)buf;
        resp->error     = error;
        resp->size      = size;
        resp->ino       = ino;
        resp->mode      = mode;
        resp->file_size = file_size;
        uint32_t total = sizeof(*resp);
        if (data && data_len > 0) {
            memcpy(buf + total, data, data_len);
            total += data_len;
        }
        replyRaw(msg, PORTAL_RESP_OK, buf, total);
    }

    void sendError(const portal_message &msg, int32_t err) {
        sendFSResp(msg, err, 0, 0, 0, 0);
    }

public:
    bool start() override {
        // Create root directory (inode 1)
        FSEntry root;
        root.ino        = 1;
        root.mode       = S_IFDIR | 0755;
        root.name       = "/";
        root.parent_ino = 0;
        m_entries[1]    = root;

        DKLogInfo("in-memory filesystem ready (root ino=1)");
        return true;
    }

    DKMessageResult handleMessage(const portal_message &msg) override {
        if (msg.payload_len < sizeof(portal_fs_req))
            return DKMessageResult::NotHandled;

        auto *req = (portal_fs_req *)msg.payload;
        const char *name_ptr = (const char *)(msg.payload + sizeof(*req));

        switch (req->op) {
        case PORTAL_FS_OP_LOOKUP:  return doLookup(msg, req, name_ptr);
        case PORTAL_FS_OP_GETATTR: return doGetattr(msg, req);
        case PORTAL_FS_OP_READ:    return doRead(msg, req);
        case PORTAL_FS_OP_WRITE:   return doWrite(msg, req, name_ptr);
        case PORTAL_FS_OP_CREATE:  return doCreate(msg, req, name_ptr);
        case PORTAL_FS_OP_MKDIR:   return doMkdir(msg, req, name_ptr);
        case PORTAL_FS_OP_UNLINK:  return doUnlink(msg, req, name_ptr);
        case PORTAL_FS_OP_READDIR: return doReaddir(msg, req);
        default:
            DKLogWarn("unknown FS op %u", req->op);
            sendError(msg, -ENOSYS);
            return DKMessageResult::Handled;
        }
    }

    /* ── LOOKUP ───────────────────────────────────────────────────────── */

    DKMessageResult doLookup(const portal_message &msg,
                              const portal_fs_req *req, const char *name) {
        FSEntry *e = lookup(req->ino, name, req->name_len);
        if (!e) {
            sendError(msg, -ENOENT);
            return DKMessageResult::Handled;
        }
        sendFSResp(msg, 0, 0, e->ino, e->mode, e->data.size());
        return DKMessageResult::Handled;
    }

    /* ── GETATTR ──────────────────────────────────────────────────────── */

    DKMessageResult doGetattr(const portal_message &msg,
                               const portal_fs_req *req) {
        FSEntry *e = findByIno(req->ino);
        if (!e) { sendError(msg, -ENOENT); return DKMessageResult::Handled; }
        sendFSResp(msg, 0, 0, e->ino, e->mode, e->data.size());
        return DKMessageResult::Handled;
    }

    /* ── READ ─────────────────────────────────────────────────────────── */

    DKMessageResult doRead(const portal_message &msg,
                            const portal_fs_req *req) {
        FSEntry *e = findByIno(req->ino);
        if (!e) { sendError(msg, -ENOENT); return DKMessageResult::Handled; }
        if (S_ISDIR(e->mode)) {
            sendError(msg, -EISDIR);
            return DKMessageResult::Handled;
        }

        uint64_t off = req->offset;
        uint32_t len = req->size;
        if (off >= e->data.size()) {
            sendFSResp(msg, 0, 0, e->ino, e->mode, e->data.size());
            return DKMessageResult::Handled;
        }
        if (off + len > e->data.size())
            len = (uint32_t)(e->data.size() - off);

        sendFSResp(msg, 0, len, e->ino, e->mode, e->data.size(),
                   e->data.data() + off, len);
        return DKMessageResult::Handled;
    }

    /* ── WRITE ────────────────────────────────────────────────────────── */

    DKMessageResult doWrite(const portal_message &msg,
                             const portal_fs_req *req, const char *) {
        FSEntry *e = findByIno(req->ino);
        if (!e) { sendError(msg, -ENOENT); return DKMessageResult::Handled; }

        const uint8_t *wdata = msg.payload + sizeof(*req);
        uint64_t off = req->offset;
        uint32_t len = req->size;

        if (off + len > e->data.size())
            e->data.resize(off + len);

        memcpy(e->data.data() + off, wdata, len);

        sendFSResp(msg, 0, len, e->ino, e->mode, e->data.size());
        return DKMessageResult::Handled;
    }

    /* ── CREATE ───────────────────────────────────────────────────────── */

    DKMessageResult doCreate(const portal_message &msg,
                              const portal_fs_req *req, const char *name) {
        std::string n(name, req->name_len);
        if (m_names.count({req->ino, n})) {
            sendError(msg, -EEXIST);
            return DKMessageResult::Handled;
        }

        uint64_t ino = allocIno();
        FSEntry e;
        e.ino = ino;
        e.mode = req->flags & 0xFFFF;
        if (!S_ISREG(e.mode)) e.mode |= S_IFREG;
        e.name = n;
        e.parent_ino = req->ino;

        m_entries[ino] = e;
        m_names[{req->ino, n}] = ino;

        DKLogInfo("create: %s (ino=%lu)", n.c_str(), ino);
        sendFSResp(msg, 0, 0, ino, e.mode, 0);
        return DKMessageResult::Handled;
    }

    /* ── MKDIR ────────────────────────────────────────────────────────── */

    DKMessageResult doMkdir(const portal_message &msg,
                             const portal_fs_req *req, const char *name) {
        std::string n(name, req->name_len);
        if (m_names.count({req->ino, n})) {
            sendError(msg, -EEXIST);
            return DKMessageResult::Handled;
        }

        uint64_t ino = allocIno();
        FSEntry e;
        e.ino = ino;
        e.mode = S_IFDIR | (req->flags & 0777);
        e.name = n;
        e.parent_ino = req->ino;

        m_entries[ino] = e;
        m_names[{req->ino, n}] = ino;

        DKLogInfo("mkdir: %s (ino=%lu)", n.c_str(), ino);
        sendFSResp(msg, 0, 0, ino, e.mode, 0);
        return DKMessageResult::Handled;
    }

    /* ── UNLINK ───────────────────────────────────────────────────────── */

    DKMessageResult doUnlink(const portal_message &msg,
                              const portal_fs_req *req, const char *name) {
        std::string n(name, req->name_len);
        auto key = std::make_pair(req->ino, n);
        auto it = m_names.find(key);
        if (it == m_names.end()) {
            sendError(msg, -ENOENT);
            return DKMessageResult::Handled;
        }

        uint64_t ino = it->second;
        m_entries.erase(ino);
        m_names.erase(it);

        DKLogInfo("unlink: %s", n.c_str());
        sendFSResp(msg, 0, 0, 0, 0, 0);
        return DKMessageResult::Handled;
    }

    /* ── READDIR ──────────────────────────────────────────────────────── */

    DKMessageResult doReaddir(const portal_message &msg,
                               const portal_fs_req *req) {
        uint8_t buf[PORTAL_MAX_PAYLOAD];
        portal_fs_resp *resp = (portal_fs_resp *)buf;
        uint32_t off = sizeof(*resp);

        resp->error = 0;
        resp->ino   = req->ino;
        resp->mode  = 0;
        resp->file_size = 0;

        for (auto &[key, ino] : m_names) {
            if (key.first != req->ino) continue;

            FSEntry *e = findByIno(ino);
            if (!e) continue;

            uint16_t nlen = (uint16_t)e->name.size();
            if (off + 14 + nlen > PORTAL_MAX_PAYLOAD) break;

            memcpy(buf + off, &e->ino, 8);                off += 8;
            uint32_t dtype = S_ISDIR(e->mode) ? DT_DIR : DT_REG;
            memcpy(buf + off, &dtype, 4);                  off += 4;
            memcpy(buf + off, &nlen, 2);                   off += 2;
            memcpy(buf + off, e->name.c_str(), nlen);      off += nlen;
        }

        resp->size = off - sizeof(*resp);
        replyRaw(msg, PORTAL_RESP_OK, buf, off);
        return DKMessageResult::Handled;
    }

    void stop() override {
        DKLogInfo("filesystem stopped (%zu entries)", m_entries.size());
    }
};

DKDRIVER_REGISTER(MemFS, "memfs", PORTAL_CAP_FS);

int main(int argc, char *argv[]) {
    return dk::driverkit_main(argc, argv);
}
```

## Compile and Run

```bash
g++ -std=c++17 -o memfs_driver memfs_driver.cpp \
    -I/usr/include -ldriverkit -lportal -lpthread

sudo ./memfs_driver &

# Mount the filesystem
sudo mount -t portalfs none /mnt/portal

# Use it!
echo "Hello diamOS™!" > /mnt/portal/hello.txt
cat /mnt/portal/hello.txt
mkdir /mnt/portal/subdir
ls -la /mnt/portal/
rm /mnt/portal/hello.txt

# Unmount
sudo umount /mnt/portal
```

## What You Learned

1. The VFS shim translates kernel VFS operations into portal messages
2. Your driver handles the messages and manages the actual file storage
3. Standard POSIX tools (`cat`, `ls`, `echo`) work transparently
4. The filesystem is entirely in user-space — crash it, restart it, debug it with gdb
