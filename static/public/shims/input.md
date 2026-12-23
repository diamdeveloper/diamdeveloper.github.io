# portal_input — Input Device Shim

## Overview

`portal_input.ko` registers a virtual input device that supports keyboard, mouse, and touchscreen events. Physical input events can be forwarded to a user-space `PORTAL_CAP_INPUT` server for processing, and the server can inject synthesized events back into the kernel input subsystem.

## Usage

```bash
# Load the shim
modprobe portal_input

# Start your input server
sudo ./my-input-driver &

# The virtual device appears in /dev/input/
ls /dev/input/event*

# Test with evtest
evtest /dev/input/eventN   # find the "Portal Virtual Input" device
```

## Device Properties

- **Name**: "Portal Virtual Input"
- **Bus**: `BUS_VIRTUAL`
- **Vendor**: 0x4449 ("DI" for diam)
- **Product**: 0x414D ("AM")
- **Version**: 0x0200

### Supported Event Types

| Type | Events |
|------|--------|
| `EV_KEY` | `KEY_ESC`, `KEY_ENTER`, `KEY_SPACE`, `BTN_LEFT`, `BTN_RIGHT`, `BTN_MIDDLE`, `BTN_TOUCH` |
| `EV_REL` | `REL_X`, `REL_Y`, `REL_WHEEL` |
| `EV_ABS` | `ABS_X` (0–32767), `ABS_Y` (0–32767), `ABS_PRESSURE` (0–255) |
| `EV_MSC` | Miscellaneous events |
| `EV_SW` | Switch events |

## Data Flow

### Physical → Server (Event Forwarding)

When an event is generated on the virtual device:

```
Event on Portal Virtual Input
  → portal_input_event() callback
    → portal_post_upcall(PORTAL_REQ_INPUT_EVENT, ...)
      → user-space server receives event
```

### Server → Kernel (Event Injection)

The server can inject events:

```
Server sends PORTAL_INPUT_OP_INJECT response
  → portal_input inject worker reads it
    → input_event(idev, type, code, value)
    → input_sync(idev)
      → event appears in /dev/input/eventN
```

## Request Format

```c
struct portal_input_req {
    uint32_t op;           // PORTAL_INPUT_OP_*
    uint16_t ev_type;      // EV_KEY, EV_REL, EV_ABS, etc.
    uint16_t ev_code;      // KEY_A, REL_X, ABS_X, etc.
    int32_t  ev_value;     // key state, axis value, etc.
    uint32_t device_id;    // which virtual device (reserved)
};
```

## Operations

| Op | Direction | Description |
|----|-----------|-------------|
| `PORTAL_INPUT_OP_EVENT` (1) | kernel → user | Forward physical event for processing |
| `PORTAL_INPUT_OP_INJECT` (2) | user → kernel | Inject synthesized event |
| `PORTAL_INPUT_OP_CREATE` (3) | user → kernel | Create new virtual device (reserved) |
| `PORTAL_INPUT_OP_DESTROY` (4) | user → kernel | Destroy virtual device (reserved) |

## Use Cases

- **Key remapper**: Intercept keys, remap them, inject modified events
- **Macro engine**: Record and replay input sequences
- **Accessibility**: Custom gesture recognition, switch access
- **Game controller**: Translate exotic HID devices into standard events
- **Virtual keyboard**: Software keyboard that injects key events
- **Touch gesture processor**: Convert raw touch coordinates into gestures

## Example: Key Remapper

```cpp
class KeyRemapper : public DKService {
    DKMessageResult handleMessage(const portal_message &msg) override {
        auto *req = (portal_input_req *)msg.payload;

        if (req->op == PORTAL_INPUT_OP_EVENT &&
            req->ev_type == EV_KEY) {
            // Swap Caps Lock and Escape
            portal_input_req inject = *req;
            inject.op = PORTAL_INPUT_OP_INJECT;

            if (req->ev_code == KEY_CAPSLOCK)
                inject.ev_code = KEY_ESC;
            else if (req->ev_code == KEY_ESC)
                inject.ev_code = KEY_CAPSLOCK;

            replyRaw(msg, PORTAL_RESP_OK, &inject, sizeof(inject));
            return DKMessageResult::Handled;
        }

        return DKMessageResult::NotHandled;
    }
};

DKDRIVER_REGISTER(KeyRemapper, "key-remap", PORTAL_CAP_INPUT);
```

## Limitations

- **Single virtual device**: Only one virtual device per shim instance.
- **Limited key declarations**: Only a subset of keys/buttons are declared. Extend the `set_bit()` calls in `portal_input_init()` for full keyboard support.
- **No grab**: The shim doesn't grab physical devices — it only receives events directed at the virtual device.
