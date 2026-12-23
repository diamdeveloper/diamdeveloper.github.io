# DKService — Base Driver Class

Header: `<driverkit/DKService.h>`

## Overview

`DKService` is the base class for all DriverKit drivers. It provides the lifecycle (init → start → message loop → stop → free), message handling, reply helpers, power management callbacks, and property access.

Every driver you write inherits from `DKService` and overrides the methods it needs.

## Class Definition

```cpp
namespace dk {

class DKService : public DKObject {
public:
    // Lifecycle
    virtual bool init(DKDictionary *properties);
    virtual bool start();
    virtual void stop();

    // Message handling
    virtual DKMessageResult handleMessage(const portal_message &msg);
    virtual DKMessageResult handleUrgentMessage(const portal_message &msg);

    // Power management
    virtual void powerStateWillChangeTo(DKPowerState newState);
    virtual void powerStateDidChangeTo(DKPowerState newState);

    // Reply helpers
    int replyOK(const portal_message &req,
                const void *data = nullptr, uint32_t len = 0);
    int replyError(const portal_message &req, const char *errmsg);
    int replyRaw(const portal_message &req, uint32_t type,
                 const void *data, uint32_t len);
    int sendCommand(uint32_t type, const void *data, uint32_t len);

    // Properties
    DKDictionary *getProperties();
    void setProperty(const std::string &key, const std::string &val);
    void setProperty(const std::string &key, int64_t val);
    void setProperty(const std::string &key, bool val);
    std::string getStringProperty(const std::string &key,
                                  const std::string &def = "") const;
    int64_t getNumberProperty(const std::string &key, int64_t def = 0) const;

    // Accessors
    const char    *getName() const;
    uint32_t       getCapabilities() const;
    uint32_t       getServerID() const;
    DKWorkLoop    *getWorkLoop();
    portal_ctx_t  *getPortalContext();
    bool           isRunning() const;
};

}
```

## Lifecycle Methods

### init(DKDictionary *properties)

Called first, before the portal is connected. Use for:
- Setting up initial properties
- Parsing configuration
- Validating preconditions

Return `true` to continue, `false` to abort.

```cpp
bool init(DKDictionary *props) override {
    if (!DKService::init(props)) return false;   // always call super
    setProperty("vendor", "diamSystems");
    return true;
}
```

### start()

Called after the portal is connected and the work loop is created. The driver is now live. Use for:
- Allocating resources
- Opening files/devices
- Setting up timers
- Starting background threads

```cpp
bool start() override {
    m_fd = open("/dev/sda", O_RDWR);
    if (m_fd < 0) return false;

    getWorkLoop()->addTimer(1000, [this]() { checkHealth(); });
    return true;
}
```

### stop()

Called during shutdown (SIGINT/SIGTERM). Use for:
- Releasing resources
- Flushing buffers
- Closing files

```cpp
void stop() override {
    close(m_fd);
    DKLogInfo("stopped");
}
```

## Message Handling

### handleMessage(const portal_message &msg)

Called for every normal-priority message from the kernel. Return:
- `DKMessageResult::Handled` — message was processed
- `DKMessageResult::NotHandled` — message not recognized (framework logs a warning)
- `DKMessageResult::Deferred` — reply will be sent later (async)

```cpp
DKMessageResult handleMessage(const portal_message &msg) override {
    switch (msg.type) {
    case PORTAL_REQ_FS_READ:
        handleRead(msg);
        return DKMessageResult::Handled;
    default:
        return DKMessageResult::NotHandled;
    }
}
```

### handleUrgentMessage(const portal_message &msg)

Called for urgent-priority messages. Default implementation forwards to `handleMessage()`. Override for time-critical handling:

```cpp
DKMessageResult handleUrgentMessage(const portal_message &msg) override {
    if (msg.type == PORTAL_REQ_PWR_STATE) {
        emergencyFlush();
        replyOK(msg);
        return DKMessageResult::Handled;
    }
    return handleMessage(msg);
}
```

## Reply Helpers

### replyOK

```cpp
int replyOK(const portal_message &req,
            const void *data = nullptr, uint32_t len = 0);
```

Send a `PORTAL_RESP_OK` response to the given request. Optionally include response data.

### replyError

```cpp
int replyError(const portal_message &req, const char *errmsg);
```

Send a `PORTAL_RESP_ERROR` response with an error message string.

### replyRaw

```cpp
int replyRaw(const portal_message &req, uint32_t type,
             const void *data, uint32_t len);
```

Send a response with a custom type code. Used when the response format is more complex.

### sendCommand

```cpp
int sendCommand(uint32_t type, const void *data, uint32_t len);
```

Send a message to the kernel that is **not** a response to a request. Used for unsolicited notifications.

## Power Management

### powerStateWillChangeTo(DKPowerState newState)

Called before the system transitions to a new power state. Use for pre-sleep flushes:

```cpp
void powerStateWillChangeTo(DKPowerState state) override {
    if (state == DKPowerState::Standby) {
        flushAllBuffers();
    }
}
```

### powerStateDidChangeTo(DKPowerState newState)

Called after the transition completes. Use for post-wake reinitialization:

```cpp
void powerStateDidChangeTo(DKPowerState state) override {
    if (state == DKPowerState::On) {
        reinitHardware();
    }
}
```

### DKPowerState

```cpp
enum class DKPowerState : uint32_t {
    Off     = 0,
    Standby = 1,
    On      = 2,
};
```

## Accessors

| Method | Returns |
|--------|---------|
| `getName()` | Driver name (from registration) |
| `getCapabilities()` | PORTAL_CAP_* bitmask |
| `getServerID()` | Portal slot ID (0–15) |
| `getWorkLoop()` | The DKWorkLoop instance |
| `getPortalContext()` | Raw `portal_ctx_t*` for direct libportal calls |
| `isRunning()` | `true` while the work loop is active |
