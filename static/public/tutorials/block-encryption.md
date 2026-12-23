# Tutorial: Block Encryption Driver

This tutorial builds a user-space block encryption layer — like dm-crypt, but running entirely in user-space via the portal block shim.

## Architecture

```
Application: write to /dev/portalblk0
  → blk-mq → portal_blk.ko
    → Portal → CryptoBlock driver (this tutorial)
      → encrypt data → write to real block device
    ← reply OK
  ← application write completes
```

## Prerequisites

```bash
sudo modprobe portal
sudo modprobe portal_blk size_mb=64
```

## The Complete Driver

Create `crypto_blk.cpp`:

```cpp
#include <driverkit/DriverKit.h>

extern "C" {
#include <portal_shim.h>
}

#include <cstring>
#include <vector>
#include <fcntl.h>
#include <unistd.h>

using namespace dk;

/*
 * Simple XOR encryption for demonstration.
 * In production, use OpenSSL AES-XTS or libsodium.
 */

class CryptoBlock : public DKService {
    std::vector<uint8_t> m_storage;   // in-memory backend
    uint8_t              m_key[32];
    uint64_t             m_reads  = 0;
    uint64_t             m_writes = 0;

    void xorCrypt(const uint8_t *in, uint8_t *out, uint32_t len,
                  uint64_t sector) {
        for (uint32_t i = 0; i < len; i++)
            out[i] = in[i] ^ m_key[(i + sector) % 32];
    }

public:
    bool init(DKDictionary *props) override {
        if (!DKService::init(props)) return false;
        setProperty("encryption", "XOR-demo");
        setProperty("vendor", "diamSystems");
        return true;
    }

    bool start() override {
        // Generate a demo key
        for (int i = 0; i < 32; i++)
            m_key[i] = (uint8_t)(0xA5 ^ i);

        // 64 MB in-memory backend
        m_storage.resize(64 * 1024 * 1024, 0);

        // Stats timer
        getWorkLoop()->addTimer(10000, [this]() {
            DKLogInfo("stats: reads=%lu writes=%lu", m_reads, m_writes);
        });

        DKLogInfo("crypto block device ready (64 MB, XOR encryption)");
        return true;
    }

    DKMessageResult handleMessage(const portal_message &msg) override {
        if (msg.payload_len < sizeof(portal_blk_req))
            return DKMessageResult::NotHandled;

        auto *req = (portal_blk_req *)msg.payload;
        size_t offset = req->sector * 512;
        size_t length = req->nr_sectors * 512;

        switch (req->op) {
        case PORTAL_BLK_OP_READ:
            return doRead(msg, offset, length, req->sector);
        case PORTAL_BLK_OP_WRITE:
            return doWrite(msg, req, offset, length, req->sector);
        case PORTAL_BLK_OP_FLUSH:
            replyOK(msg);
            return DKMessageResult::Handled;
        case PORTAL_BLK_OP_DISCARD:
            if (offset + length <= m_storage.size())
                memset(m_storage.data() + offset, 0, length);
            replyOK(msg);
            return DKMessageResult::Handled;
        default:
            return DKMessageResult::NotHandled;
        }
    }

    DKMessageResult handleUrgentMessage(const portal_message &msg) override {
        // Emergency flush on power loss
        DKLogWarn("urgent: flushing!");
        replyOK(msg);
        return DKMessageResult::Handled;
    }

    void stop() override {
        memset(m_key, 0, sizeof(m_key));  // scrub key
        DKLogInfo("stopped, key scrubbed (reads=%lu writes=%lu)",
                  m_reads, m_writes);
    }

private:
    DKMessageResult doRead(const portal_message &msg,
                           size_t offset, size_t length, uint64_t sector) {
        if (offset + length > m_storage.size()) {
            replyError(msg, "read out of bounds");
            return DKMessageResult::Handled;
        }

        uint8_t buf[PORTAL_MAX_PAYLOAD];
        portal_blk_resp resp = {0, (uint32_t)length};
        memcpy(buf, &resp, sizeof(resp));

        // Decrypt: storage is encrypted, so decrypt before returning
        uint8_t plaintext[4096];
        uint32_t copy = (length > sizeof(plaintext)) ?
                        sizeof(plaintext) : (uint32_t)length;
        xorCrypt(m_storage.data() + offset, plaintext, copy, sector);

        memcpy(buf + sizeof(resp), plaintext, copy);
        replyRaw(msg, PORTAL_RESP_OK, buf, sizeof(resp) + copy);

        m_reads++;
        return DKMessageResult::Handled;
    }

    DKMessageResult doWrite(const portal_message &msg,
                            const portal_blk_req *req,
                            size_t offset, size_t length, uint64_t sector) {
        if (offset + length > m_storage.size()) {
            replyError(msg, "write out of bounds");
            return DKMessageResult::Handled;
        }

        const uint8_t *data = msg.payload + sizeof(*req);
        uint32_t data_len = msg.payload_len - sizeof(*req);
        if (data_len > length) data_len = (uint32_t)length;

        // Encrypt before storing
        xorCrypt(data, m_storage.data() + offset, data_len, sector);

        portal_blk_resp resp = {0, data_len};
        replyRaw(msg, PORTAL_RESP_OK, &resp, sizeof(resp));

        m_writes++;
        return DKMessageResult::Handled;
    }
};

DKDRIVER_REGISTER(CryptoBlock, "crypto-blk", PORTAL_CAP_BLOCK);

int main(int argc, char *argv[]) {
    return dk::driverkit_main(argc, argv);
}
```

## Compile and Run

```bash
g++ -std=c++17 -o crypto_blk crypto_blk.cpp \
    -I/usr/include -ldriverkit -lportal -lpthread

# Start the driver
sudo ./crypto_blk &

# Format and mount
sudo mkfs.ext4 /dev/portalblk0
sudo mount /dev/portalblk0 /mnt

# Use it — data is transparently encrypted
echo "secret data" > /mnt/secret.txt
cat /mnt/secret.txt

# Unmount
sudo umount /mnt
```

## Key Takeaways

1. **The driver encrypts all data** before storing it — applications see plaintext, storage sees ciphertext
2. **Zero kernel code** — the entire encryption layer runs in user-space
3. **Hot-upgradable** — swap the encryption algorithm by restarting the driver
4. **Debuggable** — attach gdb, add logging, run valgrind
5. **Crash-safe** — if the driver crashes, the kernel block device just returns I/O errors; no kernel panic

## Production Improvements

For a real encryption driver, replace the XOR demo with:
- OpenSSL `EVP_aes_256_xts()` for AES-XTS (standard disk encryption)
- Key derivation from a passphrase via PBKDF2 or Argon2
- IV per sector (sector number as tweak)
- Key stored in TPM via `PORTAL_CAP_SECURITY` server
- Backend: `pread()`/`pwrite()` on a real block device instead of in-memory
