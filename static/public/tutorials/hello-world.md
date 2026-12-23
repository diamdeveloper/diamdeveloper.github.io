# Tutorial: Hello World Driver

This tutorial walks you through creating, compiling, and running your first DriverKit driver.

## What You'll Build

A minimal driver that:
- Connects to the portal with `PORTAL_CAP_CUSTOM`
- Logs when it starts and stops
- Echoes back any message it receives
- Has a periodic heartbeat timer

## Step 1: Create the Source File

Create `hello_driver.cpp`:

```cpp
#include <driverkit/DriverKit.h>
#include <cstring>

using namespace dk;

class HelloDriver : public DKService {
    uint32_t m_messageCount = 0;

public:
    bool init(DKDictionary *props) override {
        if (!DKService::init(props)) return false;

        setProperty("version", "1.0.0");
        setProperty("vendor", "diamSystems");

        DKLogInfo("initialized");
        return true;
    }

    bool start() override {
        DKLogInfo("started! Waiting for messages...");

        // Heartbeat every 5 seconds
        getWorkLoop()->addTimer(5000, [this]() {
            DKLogDebug("heartbeat: %u messages processed", m_messageCount);
        });

        return true;
    }

    DKMessageResult handleMessage(const portal_message &msg) override {
        m_messageCount++;
        DKLogInfo("message #%u: type=0x%04x len=%u",
                  m_messageCount, msg.type, msg.payload_len);

        // Echo the payload back
        const char *reply = "Hello from DriverKit!";
        replyOK(msg, reply, (uint32_t)strlen(reply));
        return DKMessageResult::Handled;
    }

    DKMessageResult handleUrgentMessage(const portal_message &msg) override {
        DKLogWarn("URGENT message: type=0x%04x", msg.type);
        replyOK(msg);
        return DKMessageResult::Handled;
    }

    void stop() override {
        DKLogInfo("stopping after %u messages", m_messageCount);
    }
};

DKDRIVER_REGISTER(HelloDriver, "hello-driver", PORTAL_CAP_CUSTOM);

int main(int argc, char *argv[]) {
    return dk::driverkit_main(argc, argv);
}
```

## Step 2: Compile

```bash
g++ -std=c++17 -o hello_driver hello_driver.cpp \
    -I/usr/include -ldriverkit -lportal -lpthread
```

## Step 3: Load the Portal

```bash
sudo modprobe portal
```

Verify:
```bash
ls -la /dev/portal
# crw------- 1 root root 234, 0 Jun  1 15:00 /dev/portal
```

## Step 4: Run

```bash
sudo ./hello_driver
```

Expected output:
```
[DriverKit:INFO] DriverKit: starting driver 'hello-driver' (caps=0x80000000)
[DriverKit:INFO] hello-driver: opening portal (caps=0x80000000)...
[DriverKit:INFO] hello-driver: connected as server #0
[DriverKit:INFO] hello-driver: initialized
[DriverKit:INFO] hello-driver: started! Waiting for messages...
[DriverKit:INFO] hello-driver: driver started successfully
[DriverKit:INFO] hello-driver: work loop running
```

## Step 5: Test with Debug Mode

```bash
sudo ./hello_driver --debug
```

Now the heartbeat timer logs are visible:
```
[DriverKit:DEBUG] hello-driver: heartbeat: 0 messages processed
[DriverKit:DEBUG] hello-driver: heartbeat: 0 messages processed
```

## Step 6: Stop

Press `Ctrl+C`:
```
[DriverKit:INFO] hello-driver: signal 2 received, shutting down...
[DriverKit:INFO] hello-driver: stopping after 0 messages
[DriverKit:INFO] DriverKit: exited (code=0)
```

## Step 7: Run as a systemd Service

Create `/etc/systemd/system/hello-driver.service`:

```ini
[Unit]
Description=Hello DriverKit Driver
After=portal.service
Requires=portal.service

[Service]
Type=simple
ExecStart=/usr/local/bin/hello_driver
Restart=on-failure
RestartSec=2
AmbientCapabilities=CAP_SYS_ADMIN

[Install]
WantedBy=multi-user.target
```

```bash
sudo cp hello_driver /usr/local/bin/
sudo systemctl daemon-reload
sudo systemctl enable --now hello-driver
sudo journalctl -u hello-driver -f
```

## What's Next

- [Tutorial: User-Space Filesystem](filesystem-driver.md) — Build a real filesystem driver
- [Tutorial: Block Encryption Driver](block-encryption.md) — Encrypt block I/O in user-space
- [DKService Reference](../driverkit/DKService.md) — All overridable methods
