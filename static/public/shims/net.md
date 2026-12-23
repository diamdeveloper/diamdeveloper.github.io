# portal_net — Network Shim

## Overview

`portal_net.ko` registers a virtual network interface called **portal0**. Transmitted packets are forwarded to a user-space `PORTAL_CAP_NET` server. The server can also inject received packets back into the kernel network stack.

## Usage

```bash
# Load the shim
modprobe portal_net

# Start your network server
sudo ./my-net-driver &

# Configure the interface
ip link set portal0 up
ip addr add 10.0.0.1/24 dev portal0

# Traffic on portal0 is now handled by your server
ping 10.0.0.2   # TX goes through your server
```

## Data Flow

### TX (Application → Server)

```
Application sends packet
  → kernel routing → portal0 ndo_start_xmit()
    → portal_post_upcall(PORTAL_REQ_NET_TX, ...)
      → user-space server receives packet
```

### RX (Server → Application)

```
User-space server has a packet to deliver
  → portal_send(PORTAL_NET_OP_RX, ...)
    → portal_net RX worker reads it
      → netdev_alloc_skb() → eth_type_trans() → netif_rx()
        → kernel routing → application receives packet
```

## Request Format

```c
struct portal_net_req {
    uint32_t op;           // PORTAL_NET_OP_TX (1) or PORTAL_NET_OP_RX (2)
    uint32_t pkt_len;      // packet length in bytes
    uint32_t ifindex;      // interface index
    uint16_t protocol;     // ETH_P_* (host byte order)
    uint16_t _pad;
    // followed by: raw packet data (Ethernet frame)
};
```

## Operations

| Op | Direction | Description |
|----|-----------|-------------|
| `PORTAL_NET_OP_TX` (1) | kernel → user | Outgoing packet from application |
| `PORTAL_NET_OP_RX` (2) | user → kernel | Incoming packet to inject |
| `PORTAL_NET_OP_LINK_UP` (3) | user → kernel | Notify link up |
| `PORTAL_NET_OP_LINK_DOWN` (4) | user → kernel | Notify link down |

## Interface Properties

- **Type**: Ethernet (`ether_setup`)
- **MAC**: Randomly generated on load
- **MTU**: 1500 (standard Ethernet)
- **Flags**: `IFF_NOARP` (no ARP — user-space handles it)
- **Checksum**: `NETIF_F_HW_CSUM` (offloaded to server)

## Use Cases

- **VPN tunnel**: Server encrypts TX packets, decrypts RX packets
- **Packet filter / firewall**: Server inspects and filters traffic
- **Network simulator**: Server delays, drops, or reorders packets
- **Protocol analyzer**: Server logs all traffic for debugging
- **Custom network stack**: Implement your own TCP/IP or mesh protocol

## Example: Packet Logger

```cpp
class PacketLogger : public DKService {
    DKMessageResult handleMessage(const portal_message &msg) override {
        auto *hdr = (portal_net_req *)msg.payload;

        if (hdr->op == PORTAL_NET_OP_TX) {
            DKLogInfo("TX %u bytes, proto=0x%04x",
                      hdr->pkt_len, hdr->protocol);
            // Forward the packet (echo it back as RX for loopback)
            // Or drop it, modify it, etc.
        }

        return DKMessageResult::Handled;
    }
};

DKDRIVER_REGISTER(PacketLogger, "pkt-logger", PORTAL_CAP_NET);
```

## Limitations

- **Max packet size**: ~4 KB (`PORTAL_MAX_PAYLOAD` minus header). Jumbo frames not supported.
- **Single interface**: Only one `portal0` device is created. Multiple virtual NICs would need shim changes.
- **No TSO/GSO**: Segmentation offload not implemented.
