# DKWorkLoop — Event Dispatch Loop

Header: `<driverkit/DKWorkLoop.h>`

## Overview

`DKWorkLoop` is a threaded event dispatch loop that polls the portal for messages and dispatches them to the owning `DKService`. It also supports periodic timers and enqueued work blocks.

Similar to Apple IOKit's `IOWorkLoop`.

## Class Definition

```cpp
namespace dk {

class DKWorkLoop : public DKObject {
public:
    bool start(DKService *owner, portal_ctx_t *portal);
    void stop();
    bool isRunning() const;

    void addTimer(uint64_t interval_ms, DKTimerCallback cb);
    void enqueue(std::function<void()> block);
};

}
```

## How It Works

The work loop runs on a dedicated thread and executes this cycle:

```
while (running) {
    1. Drain enqueued blocks
    2. Fire expired timers
    3. portal_recv(ctx, &msg, 100ms)
    4. If message received:
       - If PORTAL_MSG_FLAG_URGENT → owner->handleUrgentMessage(msg)
       - Else → owner->handleMessage(msg)
    5. Loop
}
```

The 100ms poll timeout ensures timers and enqueued blocks are checked regularly even when no portal messages arrive.

## Methods

### start(DKService *owner, portal_ctx_t *portal)

Start the work loop thread. Called automatically by `driverkit_main()` — you don't need to call this directly.

### stop()

Signal the work loop to exit and join the thread. Called automatically on SIGINT/SIGTERM.

### isRunning()

Returns `true` if the work loop thread is active.

### addTimer(interval_ms, callback)

Add a periodic timer that fires every `interval_ms` milliseconds. The callback runs on the work loop thread (safe to call `replyOK()`, etc.):

```cpp
bool start() override {
    // Heartbeat every 5 seconds
    getWorkLoop()->addTimer(5000, [this]() {
        DKLogDebug("heartbeat: %u messages processed", m_count);
    });

    // Health check every 30 seconds
    getWorkLoop()->addTimer(30000, [this]() {
        if (!checkHardware()) {
            DKLogError("hardware fault detected!");
        }
    });

    return true;
}
```

### enqueue(block)

Post a callable to be executed on the work loop thread. Thread-safe — can be called from any thread:

```cpp
// From a background thread:
getWorkLoop()->enqueue([this]() {
    // This runs on the work loop thread
    setProperty("status", "ready");
    DKLogInfo("background work complete");
});
```

This is the DriverKit equivalent of `dispatch_async` or `IOWorkLoop::runAction`.

## Thread Safety

- `addTimer()` should be called from `start()` (before the loop runs) or from the work loop thread itself.
- `enqueue()` is thread-safe and can be called from anywhere.
- `handleMessage()` and `handleUrgentMessage()` always run on the work loop thread — no locking needed for driver state accessed only from these callbacks.

## Example: Async Processing

```cpp
class AsyncDriver : public DKService {
    std::thread m_worker;

public:
    DKMessageResult handleMessage(const portal_message &msg) override {
        if (msg.type == PORTAL_REQ_CUSTOM_CMD) {
            // Start heavy work on a background thread
            auto msg_copy = msg;  // copy for lambda capture
            m_worker = std::thread([this, msg_copy]() {
                auto result = heavyComputation(msg_copy.payload,
                                               msg_copy.payload_len);
                // Post reply back on the work loop thread
                getWorkLoop()->enqueue([this, msg_copy, result]() {
                    replyOK(msg_copy, result.data(), result.size());
                });
            });
            return DKMessageResult::Deferred;
        }
        return DKMessageResult::NotHandled;
    }

    void stop() override {
        if (m_worker.joinable()) m_worker.join();
    }
};
```
