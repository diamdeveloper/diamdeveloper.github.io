# Priority & QoS

## Priority Levels

Every portal message has a priority field:

| Level | Value | Ring | Use Case |
|-------|-------|------|----------|
| `PORTAL_PRIO_NORMAL` | 0 | k2u_ring (16 slots) | Regular operations: reads, writes, lookups |
| `PORTAL_PRIO_HIGH` | 1 | k2u_ring (16 slots) | Important but not time-critical: flush, sync |
| `PORTAL_PRIO_URGENT` | 2 | k2u_urgent (4 slots) | Critical: power failure, hardware error, security event |

## How It Works

### Kernel Side

When the kernel posts an upcall, it specifies the priority:

```c
// Normal operation
portal_post_upcall(PORTAL_REQ_FS_READ, PORTAL_PRIO_NORMAL, data, len);

// Critical: power failure imminent
portal_post_upcall(PORTAL_REQ_PWR_STATE, PORTAL_PRIO_URGENT, data, len);
```

- `NORMAL` and `HIGH` messages go to the **normal ring** (16 slots)
- `URGENT` messages go to the **urgent ring** (4 slots) and have `PORTAL_MSG_FLAG_URGENT` set

### User-Space Side

`portal_recv()` always drains the **urgent ring first**:

```
1. Check k2u_urgent → if message available, return it
2. Check k2u_ring   → if message available, return it  
3. Both empty       → block (if timeout > 0) via PORTAL_IOC_WAIT
4. Woken up         → repeat from step 1
```

The `PORTAL_IOC_WAIT` ioctl reports whether the wake was due to an urgent message:

```c
struct portal_wait_args wa;
wa.timeout_ms = 1000;
ioctl(fd, PORTAL_IOC_WAIT, &wa);
if (wa.woke_urgent)
    // process urgent first!
```

### DriverKit

In DriverKit, urgent and normal messages are dispatched to different callbacks:

```cpp
class MyDriver : public DKService {
    DKMessageResult handleMessage(const portal_message &msg) override {
        // Normal priority messages
    }

    DKMessageResult handleUrgentMessage(const portal_message &msg) override {
        // Urgent messages — process immediately
        // Default implementation forwards to handleMessage()
    }
};
```

## Urgent Ring

The urgent ring is intentionally small (4 slots) because:

1. Urgent messages should be rare (error conditions, power events)
2. They should be processed immediately, not queued
3. A small ring minimizes memory overhead per server
4. If the urgent ring is full, the sender gets `-ENOSPC` — this is a signal that the server is overloaded

## Recommended Priority Usage

| Scenario | Priority |
|----------|----------|
| File read/write | NORMAL |
| Directory listing | NORMAL |
| Packet TX/RX | NORMAL |
| Block read/write | NORMAL |
| Filesystem sync | HIGH |
| Block flush | HIGH |
| Network link change | HIGH |
| Power state change | URGENT |
| Hardware error / fault | URGENT |
| Security alert | URGENT |
| Emergency flush (power loss) | URGENT |
