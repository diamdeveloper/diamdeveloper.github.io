# Update channels

diamOS™ machines update on **product channels**. Your server only ever
sees updates built for servers; a desktop only sees desktop updates.
You never have to think about it — but here's how it works if you want
to.

## Which channel am I on?

```console
$ updater status
  product         server
  arch            arm64
  installed       2027.0
```

The channel comes from `/etc/diamos-product` — written when the image
was built, one word: `desktop`, `server`, `tablet`, `iot`.

## Checking for updates

```console
$ updater check
  product         server
  installed       2027.0
  offered         2027.1

  update available — run: sudo updater apply

$ updater release-notes      # what's in it
$ sudo updater apply         # download + install now (backs up first)
$ updater status             # verify after
```

Boot-staged updates also show in the login MOTD: `system update 2027.1
— reboot to apply`.

## If nothing is offered

`no updates published for server (arm64)` means the manifest has no
block for your product/arch — it's not an error. Your machine is up to
date for its channel.

## Overriding the channel

Repurposing a machine (desktop → server duties)? Either:

```bash
echo server | sudo tee /etc/diamos-product        # persistent
# or for one check:
UPDATERD_PRODUCT=server updater check             # one-shot
# or in /Library/Preferences/diamos/updaterd.conf:
product=server                                     # config-level
```

Resolution order: `UPDATERD_PRODUCT` env → `product=` in conf →
product file → `desktop` default.

## Rollback

```console
$ sudo updater rollback
```

Restores every file the last apply overwrote (a tar backup is taken
before every install). Files *added* by the update remain.

## Related

- [Update bundle format](format.md) — the manifest/bundle spec
- `man 1 updater` — full verb reference
