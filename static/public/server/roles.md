# diamOS™ Server — role catalog

`diamos-role list` / `diamos-role apply <role>` — or the Roles section
in the diamOS™ Console. Each role installs its package set, enables its
services, and opens the firewall. `apply --dry-run` previews any role.

## Storage
| Role | Provides |
|---|---|
| `file-server` | Samba (SMB) + NFS sharing; ready-made `[diamOS Public]` share at /srv/public |
| `iscsi-target` | targetcli-fb — block devices over IP (SAN) |
| `ftp` | vsftpd, chrooted local users |
| `glusterfs` | GlusterFS replicated volumes across nodes |
| `drbd` | drbd-utils — block-level two-node replication |

## Identity
| Role | Provides |
|---|---|
| `directory-controller` | Samba AD DC — be the Windows domain controller |
| `ldap` | OpenLDAP directory |
| `pki` | easy-rsa internal certificate authority |
| `radius` | FreeRADIUS — 802.1X/Wi-Fi enterprise auth (NPS counter) |
| `kerberos` | MIT KDC — standalone Kerberos realm (conflicts with the DC on :88) |

## Infrastructure
| Role | Provides |
|---|---|
| `hypervisor` | KVM + libvirt + virtinst + OVMF |
| `dns` | BIND9 authoritative/recursive |
| `dhcp` | ISC DHCP (prints required config) |
| `ha` | keepalived VRRP + haproxy |
| `print-server` | CUPS |
| `pxe-boot` | dnsmasq + tftpd network boot (WDS counter) |
| `update-cache` | apt-cacher-ng — fleet pulls packages through one cache |
| `unbound` | Validating recursive resolver |
| `powerdns` | API-driven authoritative DNS + sqlite backend |

## Network
| Role | Provides |
|---|---|
| `vpn-gateway` | WireGuard (port 51820) |
| `proxy` | Squid forward proxy |
| `openvpn` | OpenVPN + easy-rsa — the classic alternative |
| `ipsec` | strongSwan IKEv2 — Cisco/WatchGuard/iOS interop |

## Web / Data / Messaging
| Role | Provides |
|---|---|
| `lemp` | nginx + MariaDB + PHP-FPM |
| `database` | PostgreSQL + MariaDB + Redis |
| `mail` | Postfix + Dovecot + rspamd |
| `mq` | RabbitMQ |
| `container-registry` | Private OCI image registry on :5000 |
| `podman` | Daemonless OCI containers + buildah |

## Operations / Development
| Role | Provides |
|---|---|
| `monitoring` | prometheus-node-exporter + sysstat |
| `monitoring-server` | Prometheus + Alertmanager — scrape the fleet |
| `log-server` | Central journal sink (systemd-journal-remote) |
| `crashdump` | kdump — kernel crash capture for post-mortems |
| `backup-server` | BackupPC — pull backups from the whole fleet |
| `zabbix` | Zabbix via official repo — role prints the install steps |
| `icinga` | Icinga2 + Nagios plugins |
| `snmp` | SNMP agent for network monitors |
| `clamav` | ClamAV — scan file-server shares |
| `backup-node` | restic + diambackup daily timer |
| `dev` | gcc/g++/gdb, Go, Rust, Python headers |
| `git-server` | gitolite3 self-hosted git |

Roles that require site-specific config (realms, zones, subnets,
mail domains) install their packages and print the exact next step —
they never silently enable a broken service.

## Conflicts

Roles that need the same ports can't coexist — the engine knows:
`diamos-role apply` refuses a role when an installed role claims
conflicting ports (e.g. `dns` and `pxe-boot` both want 67/udp;
`directory-controller` provides its own DNS+LDAP so it conflicts
with `dns` and `ldap`). `info <role>` lists a role's conflicts.
