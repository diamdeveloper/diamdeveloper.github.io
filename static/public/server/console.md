# diamOS™ Console — administrator guide

The built-in web admin dashboard for diamOS™ Server 2027.

## Access

- URL: `https://<server>:9090`
- Sign in with **any local account** on the server (real PAM auth)
- First visit shows a certificate warning — the Console generates a
  self-signed cert at first boot (`/etc/diamdash/console.pem`).
  Trust it once per browser.
- Firewall: `ufw allow "diamOS Console"` opens 9090/tcp. The port is
  closed by default.

## Sections

| Section | What it does |
|---|---|
| Overview | Live CPU / memory / disk / network gauges, system info, load, uptime |
| Processes | Sortable/filterable process table, SIGTERM |
| Services | Start/stop/restart + enable/disable at boot | systemd units — start, stop, restart |
| Roles | One-click `diamos-role` apply/remove with live output |
| Storage | Mounts + ZFS pool health | Filesystems with usage bars |
| Network | Addresses, link rates, routes, DNS servers | Interfaces and addresses |
| Firewall | ufw status, numbered rules, add allow/deny/limit, delete by number |
| Users | Accounts + groups; add/lock/unlock/delete/password-reset | Local accounts — add, lock, unlock, delete |
| Logs | Journald w/ unit + priority filters | Journal viewer, per-unit filter |
| Containers | Docker container inventory |
| Updates | Channel + pending updates; check + apply buttons | updaterd via `updater` |
| Terminal | Full shell in the browser (your login shell over WebSocket) |
| Header | Reboot / shutdown buttons, sign out |

## Security notes

- Sessions are in-memory (restarting the Console logs everyone out),
  httponly + SameSite=Strict + Secure cookies, 8-hour expiry.
- Mutations need a session + an `X-diamdash` header (CSRF fence).
- The service runs privileged; keep 9090 on trusted networks.
- `diamos-server-setup` prints the Console URL at first boot, and the
  MOTD shows it on every login.
