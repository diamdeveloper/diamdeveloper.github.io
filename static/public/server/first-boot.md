# diamOS™ Server — your first 10 minutes

From install to administered.

## 1. Boot + login

Console shows `diamOS™ Server 2027 — Hybrid Nanokernel` with the
machine's IP and Console URL before login even starts. Log in
with the account you created during install.

The MOTD gives you: uptime/load/mem/disk, pending updates (including
a staged system update waiting on reboot), failed
units, degraded pools, and the Console URL — every login is a
health check.

## 2. The wizard

First interactive login offers `diamos-server-setup`:

- **hostname** — defaults to diamos-server
- **static IP** — optional netplan write (skip = DHCP)
- **timezone** — zoneinfo-validated
- **SSH key** — paste a pubkey, it's authorized for you
- **admin user** — optional second sudo account
- **domain join** — optional realm join into AD
- **roles** — checklist, applied immediately

Skip it and it never asks again (`--reset` re-arms).

## 3. Open the Console

```
sudo ufw allow "diamOS Console"      # or: from <subnet> to any port 9090
```

Browse `https://<server-ip>:9090` — trust the self-signed cert,
log in with your server account. Everything from there is
browser territory: stats, services, roles, firewall, storage,
users, logs, containers, updates, a real terminal.

## 4. Apply a role

```
diamos-role list                # 41 across 9 categories
diamos-role apply file-server   # installs, enables, opens firewall
diamos-role check file-server   # verify it's actually serving
```

## 5. Backups before anything matters

```
sudoedit /etc/diambackup.conf   # repo + paths
diambackup init && diambackup enable
```

Done. That server is administered.
