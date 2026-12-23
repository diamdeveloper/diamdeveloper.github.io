# Logging

Header: `<driverkit/DKLog.h>`

## Log Levels

| Level | Macro | When to use |
|-------|-------|-------------|
| Debug | `DKLogDebug(fmt, ...)` | Verbose tracing — only shown with `--debug` |
| Info | `DKLogInfo(fmt, ...)` | Normal operational messages |
| Warning | `DKLogWarn(fmt, ...)` | Unexpected but recoverable conditions |
| Error | `DKLogError(fmt, ...)` | Failures that affect operation |
| Fatal | `dk::DKLog(DKLogLevel::Fatal, svc, fmt, ...)` | Unrecoverable — caller must exit (no convenience macro) |

## Output Format

```
[DriverKit:LEVEL] service-name: message
```

Example:
```
[DriverKit:INFO] my-fs-driver: started, handling /mnt/portal
[DriverKit:WARN] my-fs-driver: slow response from backend (1200ms)
[DriverKit:ERROR] my-fs-driver: read failed: I/O error
[DriverKit:DEBUG] my-fs-driver: lookup ino=42 name="test.txt"
```

All output goes to **stderr**.

## Usage Inside DKService

The macros automatically use `getName()` as the service name:

```cpp
class MyDriver : public DKService {
    DKMessageResult handleMessage(const portal_message &msg) override {
        DKLogDebug("message type=0x%04x len=%u", msg.type, msg.payload_len);

        if (msg.payload_len > 4000) {
            DKLogWarn("large payload: %u bytes", msg.payload_len);
        }

        if (processMessage(msg) < 0) {
            DKLogError("failed to process message %u", msg.msg_id);
            replyError(msg, "processing failed");
            return DKMessageResult::Handled;
        }

        DKLogInfo("processed message %u", msg.msg_id);
        replyOK(msg);
        return DKMessageResult::Handled;
    }
};
```

## Setting Log Level

### At Runtime

```bash
sudo ./my_driver --debug     # show Debug and above
sudo ./my_driver             # show Info and above (default)
```

### Programmatically

```cpp
#include <driverkit/DKLog.h>

dk::DKSetLogLevel(dk::DKLogLevel::Debug);    // verbose
dk::DKSetLogLevel(dk::DKLogLevel::Warning);  // quiet
```

## Standalone Logging

Outside of a `DKService` subclass, use `DKLog()` directly:

```cpp
dk::DKLog(dk::DKLogLevel::Info, "my-component", "value is %d", 42);
```
