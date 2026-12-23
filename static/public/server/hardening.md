# diamOS™ Server — hardening checklist

What ships hardened, and what you should still do.

## Already done for you

- **ufw denies inbound** — only SSH is open at first boot
- **fail2ban** watches sshd out of the box
- **unattended-upgrades** applies security updates daily
- **Console is TLS-only** — self-signed cert generated at first
  boot with your host's IP in the SANs; plaintext HTTP is refused
- **Console sessions** — httponly + SameSite=Strict cookies,
  CSRF header on every mutation, actions audited to the journal
- **PAM authentication** — Console uses local accounts; lock a
  user (`diamos-role` → Users, or `usermod -L`) and their Console
  access dies too
- **aide + lynis are installed** — run `aideinit && aide --check`
  for file-integrity, `lynis audit system` for a full score

## Do this yourself

1. **Key-only SSH.** The first-boot wizard takes your public key.
   Then: `PasswordAuthentication no` in sshd_config.
2. **Open the Console deliberately.** `ufw allow "diamOS™ Console"`
   — better: `ufw allow from <your-subnet> to any port 9090`.
3. **Trust the cert once**, or replace
   `/etc/diamdash/console.pem` with a certbot cert (`certbot` is
   preinstalled; the `lemp`/`proxy` roles wire nginx for you).
4. **Back up before you need it.** `diambackup init && diambackup
   enable` — see `backup.md`.
5. **Enable the roles you need, nothing more.** Every role opens
   exactly the ports it declares — `diamos-role info <role>` shows
   them before you commit.
6. **Secure Boot caveat** — System X™ kernel modules are unsigned;
   enroll a MOK or disable Secure Boot, per
   `docs/internal/notes/pending-issues.md`.
7. **Updates.** `updater status` / the Console Updates section —
   diamOS updates are GPG-verified and rollback-capable.

## Audit trail

Every Console mutation (role apply, firewall change, service
control, user changes, power) writes to the journal under the
`diamdash` syslog tag:

```
journalctl -t diamdash
```

Watch it live: `journalctl -f -t diamdash`.

## Kernel hardening

`/etc/sysctl.d/60-diamos-hardening.conf` ships enabled:
IPv4 reverse-path filtering, SYN cookies, martian logging, ICMP
redirects ignored, core dumps contained.

## Admin conveniences (not security)

`ll`/`la` aliases + color `grep` for interactive shells;
`needrestart` set to "list services" instead of prompting —
a reboot-required flag in the MOTD is your reminder.
