# diamOS™ Server — storage guide

## Layout

The installer offers LVM (recommended), LUKS-encrypted LVM, ZFS
guided layouts, and manual partitioning. RAID and NVMe-oF are
supported by the same machinery.

## ZFS on the server

zfsutils-linux is preinstalled. The **zed** daemon runs by
default and reports pool faults to syslog — a degraded vdev
shows in your MOTD on next login and in journald immediately.

```
zpool status              # health detail
zpool list                # capacity
zpool scrub tank          # start a scrub
zpool create tank mirror sda sdb
zpool create tank2 raidz2 sdc sdd sde sdf
```

The Console Storage section shows pool health beside mounts.

## iSCSI — both directions

- **Initiator** (mount remote targets): `open-iscsi` is
  preinstalled — `iscsiadm -m discovery -t st -p <portal>` then
  `iscsiadm -m node -l`.
- **Target** (serve LUNs): `diamos-role apply iscsi-target` →
  targetcli-fb.

## SMART + firmware

smartd runs by default — disk health events land in the journal.
`smartctl -a /dev/sda` for the deep look. `fwupd` is installed for
firmware updates (`fwupdmgr refresh && fwupdmgr update`).

## Distributed storage

- `diamos-role apply glusterfs` — replicated volumes across nodes
- `diamos-role apply drbd` — block-level two-node replication,
  pairs with `ha` for failover

## Backups

See `backup.md` — encrypted snapshots via diambackup, with
`rclone` available for cloud remotes.
