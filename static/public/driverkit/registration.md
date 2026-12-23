# Driver Registration

Header: `<driverkit/DKService.h>`

## DKDRIVER_REGISTER Macro

Every driver must be registered with the framework using this macro:

```cpp
DKDRIVER_REGISTER(ClassName, "driver-name", PORTAL_CAP_*);
```

**Parameters:**
- `ClassName` — Your `DKService` subclass
- `"driver-name"` — Human-readable name (used in logs, portal server listing, CLI)
- `PORTAL_CAP_*` — Capability bitmask (which portal domains this driver handles)

**Example:**

```cpp
class MyFSDriver : public DKService { /* ... */ };
DKDRIVER_REGISTER(MyFSDriver, "my-fs", PORTAL_CAP_FS);

class MyNetDriver : public DKService { /* ... */ };
DKDRIVER_REGISTER(MyNetDriver, "my-net", PORTAL_CAP_NET);
```

## How It Works

The macro creates a static `DKDriverRegistration` object that adds itself to a global registry at program startup (before `main()`):

```cpp
// Expands to:
static dk::DKDriverRegistration _dk_reg_MyFSDriver(
    "my-fs", PORTAL_CAP_FS,
    []() -> dk::DKService * { return new MyFSDriver(); }
);
```

The factory lambda creates a new instance of your class when `driverkit_main()` starts.

## driverkit_main()

The entry point for all DriverKit programs:

```cpp
int main(int argc, char *argv[]) {
    return dk::driverkit_main(argc, argv);
}
```

`driverkit_main()` does:

1. Finds all registered drivers
2. Selects one (first registered, or `--driver=name`)
3. Creates an instance via the factory
4. Calls `init()` → `_attach()` → `start()` → `_runLoop()`
5. On signal: calls `stop()` → `_detach()` → `release()`
6. Returns exit code

## Multiple Drivers in One Binary

You can register multiple drivers and select at runtime:

```cpp
class FSDriver : public DKService { /* ... */ };
DKDRIVER_REGISTER(FSDriver, "fs-driver", PORTAL_CAP_FS);

class NetDriver : public DKService { /* ... */ };
DKDRIVER_REGISTER(NetDriver, "net-driver", PORTAL_CAP_NET);

int main(int argc, char *argv[]) {
    return dk::driverkit_main(argc, argv);
}
```

```bash
sudo ./multi_driver --driver=fs-driver
sudo ./multi_driver --driver=net-driver
sudo ./multi_driver --help
# Registered drivers:
#   fs-driver                caps=0x00000001
#   net-driver               caps=0x00000002
```

If no `--driver` flag is given, the first registered driver is used.

## Multi-Capability Drivers

A single driver can handle multiple domains:

```cpp
class StorageDriver : public DKService {
    DKMessageResult handleMessage(const portal_message &msg) override {
        uint32_t cap = portal_req_to_cap(msg.type);

        if (cap == PORTAL_CAP_FS)
            return handleFSOp(msg);
        else if (cap == PORTAL_CAP_BLOCK)
            return handleBlockOp(msg);

        return DKMessageResult::NotHandled;
    }
};

DKDRIVER_REGISTER(StorageDriver, "storage",
                  PORTAL_CAP_FS | PORTAL_CAP_BLOCK);
```
