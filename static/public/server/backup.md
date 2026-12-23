# diamOS™ Server — backups with diambackup

`diambackup` wraps restic: encrypted, deduplicated, incremental
snapshots on a daily systemd timer. The `backup-node` role installs
it — or it's already on the image, just unconfigured.

## Configure

`/etc/diambackup.conf`:

```
REPO=/var/backups/diamos             # or s3:…, sftp:…, rest:…
PATHS="/etc /home /srv /root"
KEEP=14                                # snapshots to retain
EXCLUDE="*.cache node_modules"         # optional, space-separated
```

`/etc/diambackup.pass` holds the repository password — mode 600,
back this file up separately; lose it and the snapshots are
unrecoverable. That is the point: nobody without the password can
read your backups, including whoever holds the storage.

## Use

```
diambackup init              # create the repository (once)
diambackup run               # snapshot now + prune to KEEP
diambackup snapshots         # list snapshot IDs + dates
diambackup restore <id> [target]   # restore to / or a path
diambackup check             # verify repository integrity
diambackup prune             # drop expired snapshots now
diambackup unlock            # break a stale repo lock
diambackup stats             # repo size + dedup
diambackup mount /mnt        # browse snapshots read-only (fuse3)
diambackup enable            # arm the daily timer
diambackup status            # repo, timer, last run
```

Layered retention — `KEEP` is `--keep-last`; add the others for
grandfather-father-son-style rotation:

```
KEEP=14
KEEP_DAILY=14 KEEP_WEEKLY=8 KEEP_MONTHLY=12
```

The daily timer (`diambackup.timer`) runs at low CPU/IO priority —
backups don't starve the workload. It stays disabled until you say
`diambackup enable`: a timer without a configured repository would
just fail every night.

## Remote repositories

restic speaks S3, SFTP, REST, B2, Azure. Example:

```
REPO=sftp:backup@nas:/srv/restic/diamos
```

`diambackup.conf` is sourced as shell, so remote credentials are
just exports in the same file (keep it mode 600 alongside the
password file):

```
REPO=s3:s3.amazonaws.com/bucket/diamos
export AWS_ACCESS_KEY_ID=…
export AWS_SECRET_ACCESS_KEY=…
```

The timer unit runs the same CLI, so everything in the conf applies
to scheduled runs identically.
