# diamOS™ Server — remote access & VPN

Three VPN technologies, three roles — pick per environment.

## WireGuard (recommended)

`diamos-role apply vpn-gateway` — `wireguard-tools` plus a
config skeleton. Modern, fast, tiny attack surface. Port
51820/udp.

```
wg genkey | tee privatekey | wg pubkey > publickey
# /etc/wireguard/wg0.conf — [Interface] + [Peer] blocks
wg-quick up wg0
```

## IKEv2 / IPsec

`diamos-role apply ipsec` — strongSwan + swanctl. The answer when
you must interop with Cisco, WatchGuard, or iOS/macOS built-in
clients. Ports 500+4500/udp.

Config in `/etc/swanctl/swanctl.conf`; `swanctl --list-all`
verifies tunnels.

## OpenVPN

`diamos-role apply openvpn` — the classic. Slower than
WireGuard, universal where it isn't. easy-rsa ships in the role
for your CA. Port 1194/udp.

## Beyond VPN

- `proxy` role — Squid forward proxy for outbound traffic
- `mosh` preinstalled — roaming SSH that survives network changes
- The web Console + terminal covers remote admin entirely over
  HTTPS — often the only port you need beyond SSH

## Hardening note

Every VPN role opens exactly its declared ports via ufw — see
`diamos-role info <role>` before applying. Nothing else changes.
