# Getting Started with DriverKit

## Prerequisites

- diamOS™ with `portal.ko` loaded
- `libportal.so` and `libdriverkit.so` installed (both come with diamOS)
- `g++` with C++17 support
- Root access or `CAP_SYS_ADMIN`

## Your First Driver in 5 Minutes

### 1. Write the Driver

Create `my_driver.cpp`:

```cpp
#include <driverkit/DriverKit.h>
using namespace dk;

class MyDriver : public DKService {
public:
    bool start() override {
        DKLogInfo("Hello from my driver!");
        return true;
    }

    DKMessageResult handleMessage(const portal_message &msg) override {
        DKLogInfo("Got message type=0x%04x", msg.type);
        replyOK(msg);
        return DKMessageResult::Handled;
    }

    void stop() override {
        DKLogInfo("Goodbye!");
    }
};

DKDRIVER_REGISTER(MyDriver, "my-driver", PORTAL_CAP_CUSTOM);

int main(int argc, char *argv[]) {
    return dk::driverkit_main(argc, argv);
}
```

### 2. Compile

```bash
g++ -std=c++17 -o my_driver my_driver.cpp \
    -I/usr/include -ldriverkit -lportal -lpthread
```

### 3. Run

```bash
# Make sure portal.ko is loaded
sudo modprobe portal

# Run your driver
sudo ./my_driver
```

Output:
```
[DriverKit:INFO] DriverKit: starting driver 'my-driver' (caps=0x80000000)
[DriverKit:INFO] my-driver: opening portal (caps=0x80000000)...
[DriverKit:INFO] my-driver: connected as server #0
[DriverKit:INFO] my-driver: Hello from my driver!
[DriverKit:INFO] my-driver: driver started successfully
[DriverKit:INFO] my-driver: work loop running
```

Press Ctrl+C to stop:
```
[DriverKit:INFO] my-driver: signal 2 received, shutting down...
[DriverKit:INFO] my-driver: Goodbye!
[DriverKit:INFO] DriverKit: exited (code=0)
```

### 4. Debug Mode

```bash
sudo ./my_driver --debug
```

Enables `DKLogDebug()` messages for detailed tracing.

## What Happened

1. `DKDRIVER_REGISTER` registered your driver class with a name and capability mask
2. `driverkit_main()` created an instance of your class
3. `init()` was called (you can override it for early setup)
4. `_attach()` opened `/dev/portal` and registered with `PORTAL_CAP_CUSTOM`
5. `start()` was called — your driver is now live
6. `DKWorkLoop` started polling the portal for messages
7. When a message arrives, `handleMessage()` is called
8. On Ctrl+C (SIGINT/SIGTERM), `stop()` is called, then cleanup

## Lifecycle Diagram

```
driverkit_main()
  │
  ├── factory() → new MyDriver()
  │
  ├── init(properties)
  │     └── set up initial state, properties
  │
  ├── _attach(name, caps)
  │     ├── portal_open(caps, name)
  │     └── create DKWorkLoop
  │
  ├── start()
  │     └── your driver is live
  │
  ├── _runLoop()
  │     └── DKWorkLoop::run()
  │           ├── portal_recv() → handleMessage()
  │           ├── portal_recv_urgent() → handleUrgentMessage()
  │           ├── fire timers
  │           └── drain enqueued blocks
  │
  ├── [SIGINT/SIGTERM]
  │
  ├── stop()
  │     └── your cleanup
  │
  └── _detach()
        ├── workLoop->stop()
        └── portal_close()
```

## Command-Line Options

| Flag | Description |
|------|-------------|
| `--debug` / `-D` | Enable debug-level logging |
| `--driver=NAME` / `-d NAME` | Select which registered driver to start (if binary has multiple) |
| `--help` / `-h` | List registered drivers and exit |

## Next Steps

- [DKService Class Reference](DKService.md) — All overridable methods
- [DKWorkLoop Class Reference](DKWorkLoop.md) — Timers and async work
- [DKDictionary Class Reference](DKDictionary.md) — Property system
- [Tutorial: Filesystem Driver](../tutorials/filesystem-driver.md) — Build a real driver
