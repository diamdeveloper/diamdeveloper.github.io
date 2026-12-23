# SystemStarter — service management for Era daemons

SystemStarter is diamOS's init layer: a launchd-inspired service
manager written in Era that runs **on top of** systemd. It reads
property-list service definitions, forks and monitors daemons,
restarts crashes with backoff, puts idle services to sleep, and wakes
them on filesystem events or control commands.

```
System/Library/StartupItems/*.plist  →  SystemStarter daemon
                                        ├── fork/exec + monitor
                                        ├── restart w/ backoff
                                        ├── OnDemand sleep/wake
                                        └── ctl socket + status file
```

## Commands

```
SystemStarter daemon              # load plists, start RunAtLoad services
SystemStarter list                # print the service table
SystemStarter status              # live state of every service
SystemStarter start|stop|restart|sleep <label>
```

Control verbs go through a datagram socket at
`/run/diamos/systemstarter.ctl` (override with `DIAMOS_RUN_DIR`).
Per-service stdout/stderr append to `/Library/Logs/diamos/<label>.log`.

## Writing a service

Drop a plist into `/System/Library/StartupItems/` (on disk:
`/usr/lib/diamos/StartupItems` equivalents ship via the overlay —
see `overlay/System/Library/StartupItems/`):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.diamos.mydaemon</string>
    <key>Description</key>
    <string>What it does</string>
    <key>Program</key>
    <string>/usr/lib/diamos/mydaemon</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
</dict>
</plist>
```

`Program` is the executable; `ProgramArguments` (array) overrides it
when you need argv. `Disabled` = `1` skips the service entirely.

## Lifecycle keys

| Key | Type | Meaning |
|-----|------|---------|
| `RunAtLoad` | bool | start at daemon boot |
| `KeepAlive` | bool | restart whenever the process exits |
| `RestartOnFailure` | bool | restart only on non-zero exit |
| `RestartPreventExitStatus` | int | exit code that must NOT trigger restart |
| `OnDemand` | bool | start on demand, sleep when idle |
| `IdleTimeout` | int | seconds under ~1% CPU before an OnDemand service sleeps |
| `WatchPaths` | [string] | paths whose change wakes an OnDemand service |
| `StartInterval` | int | seconds between timer runs |
| `StartDelay` | int | seconds after boot before first timer eligibility |
| `After` | [string] | labels that must start first (topological order) |
| `Disabled` | bool | never load |

## Process environment

| Key | Type | Meaning |
|-----|------|---------|
| `Nice` | int | scheduling priority |
| `EnvironmentVariables` | [string] | `KEY=VALUE` entries |
| `WorkingDirectory` | string | chdir before exec |
| `ExecStartPre` | [string] | `/bin/sh -c` lines run before each start; non-zero aborts |
| `ExecStopPost` | [string] | `/bin/sh -c` lines run after stop |
| `ConditionPathExists` | [string] | skip service if any path is missing |
| `ConditionKernelCommandLine` | [string] | skip unless kernel cmdline contains the string |

## Sandboxing keys (mapped onto namespaces/Landlock-style restrictions)

`ProtectSystem` (`strict`/`full`/`no`), `ProtectHome`
(`yes`/`read-only`/`no`), `ReadWritePaths`, `ReadOnlyPaths`,
`PrivateTmp`, `PrivateDevices`, `PrivateNetwork`,
`NoNewPrivileges`, `MemoryDenyWriteExecute`,
`ProtectKernelTunables`, `ProtectKernelModules`,
`ProtectControlGroups`, `RestrictRealtime`,
`CapabilityBoundingSet`, `AmbientCapabilities`,
`CPUSchedulingPolicy`/`Priority`, `IOSchedulingClass`/`Priority`.

Note: all services currently run as **root** — a `UserName` key is
accepted in plist files for forward compatibility but is not yet
honored by the spawner.

## Writing the daemon itself

Services are usually Era programs — see [Era overview](overview.md).
A daemon plist points `Program` at the compiled binary; the daemon
owns its own main loop, D-Bus name, and shutdown behavior. Real
examples: `src/diamos-thermal/daemon/era/` (hwmon + PWM fan curves +
GDBus service) and `overlay/System/Library/StartupItems/` (the plist
side).

## Status & debugging

- `SystemStarter list` — every loaded service, its program, order
- `SystemStarter status` — live state (running/sleeping/crashed,
  pid, last exit)
- `systemctl status com.diamos.SystemStarter` — the systemd unit that
  keeps the manager itself alive
- Logs: `/Library/Logs/diamos/<label>.log`
