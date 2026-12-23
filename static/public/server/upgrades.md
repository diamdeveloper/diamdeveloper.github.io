# diamOS™ Server — system updates & rollback

updaterd runs the server channel: deferred apply, GPG-verified
bundles, full rollback — and it only ever sees *server* updates. The
manifest carries a block per product (`/etc/diamos-product` = `server`
here); a desktop release is invisible to this machine, and this
machine can never install one.

## Day to day

```
updater status            # channel, installed, pending, rollback
updater check             # what the server channel offers
updater apply             # download + install now
updater defer             # stage for next boot instead
updater release-notes     # what changed, before you commit
updater history           # restore points
updater rollback [<ver>]  # restore one
```

The Console Updates section wraps the same commands — plus
check/apply buttons if you prefer the browser.

## How it lands

Updates download in the background and apply on your schedule —
the daily timer stages them, the boot-time service finishes
anything pending. Nothing interrupts a running workload: an
update that needs a reboot waits for *your* reboot, and the
MOTD tells you one is pending on your next login.

## When it goes wrong

Every update keeps a rollback point:

```
updater rollback --list        # snapshots you can return to
updater rollback <id>          # restore one
```

A bad update is a maintenance-window annoyance, not a 3am
rescue session.

## Security updates

`unattended-upgrades` handles the apt stream daily — diamOS™
system bundles and distro security fixes are independent lanes.
Both matter; both run without asking.

## Fleet note

The `update-cache` role (apt-cacher-ng) cuts external traffic to
one fetch per package across your whole fleet — point servers
at it via `Acquire::http::Proxy`.
