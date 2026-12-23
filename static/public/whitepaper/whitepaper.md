# diamOS™ Bloom — Core Technologies Overview

**Version:** 2.0
**Codename:** Bloom
**Release:** 2026

---

## Contents

| | |
|---|---|
| **Introduction** | What diamOS™ is, and how the stack fits together |
| **System Startup** | Boot, the immutable core, the system layout |
| **Process Management** | SystemStarter, scheduling, app suspension, memory, prediction |
| **DriverKit** | System X™ — real drivers written in user space |
| **Applications** | /Applications, bundles, folders, the App Installer |
| **The Era Programming Language** | diamOS's own language — transpiled to C, native binaries, our daemons |
| **Search** | diamFS indexing, Lexi, smart folders |
| **The Desktop** | Files, Dashboard, window tinting |
| **Spaces** | Named focus contexts — wallpaper, desktops, apps, websites |
| **Software Updates** | updaterd — verified, deferred, recoverable |
| **Security** | Immutability, signed updates, local-first design |
| **Editions and Platforms** | One OS, four form factors, two architectures |
| **For More Information** | Where the deep documentation lives |

---

## Introduction

diamOS is a desktop operating system designed to behave like an appliance, not a platform you administer. Every layer of the system — from the way drivers are written, to the way the desktop finds your files, to the way updates land while you sleep — is engineered as one product rather than assembled from independent parts.

Bloom runs a modern 64-bit kernel and ships the full Ubuntu software ecosystem for compatibility, so the applications people already rely on run unmodified. What makes it diamOS is everything layered above that foundation: a hybrid-kernel driver stack called **System X**, a launchd-inspired service layer called **SystemStarter** with eleven self-tuning daemons, a per-user file index called **diamFS**, a macOS-style application layer, and an update system, **updaterd**, designed so that a bad update is boring rather than bricking.

This document walks the whole stack — from firmware to the apps on the dock — the way the system is actually built.

---

## System Startup

### Boot

When a diam Systems™ machine powers on, control passes from firmware to a branded GRUB boot loader, then to Plymouth, which carries the diamOS boot animation through to the login screen. Branding runs continuously from firmware to desktop — the machine never shows another operating system's identity.

### The system layout

diamOS organises the filesystem the way a user thinks about it, not the way a package manager does:

```
/                           (root)
├── System/                 (immutable core — OS files only)
│   └── Library/
│       ├── StartupItems/   (SystemStarter service plists)
│       └── Frameworks/     (system frameworks)
├── Library/                (system-wide shared resources)
│   ├── Preferences/
│   ├── Caches/
│   └── Logs/
├── Applications/           (every installed app, browsable)
├── etc/  usr/  var/        (platform plumbing, hidden from the UI)
```

**/System is immutable.** At install time the core is locked with `chattr -R +i` — no process, not even one running as root, can modify it outside the update tooling that unlocks and relocks it around changes. This is the same trust model as macOS System Integrity Protection: the OS itself is off-limits.

**/Applications is shared space.** Every visible installed app appears here as a browsable entry, world-writable so anyone can organise it (see *Applications*).

**The root view is curated.** Traditional system directories (`/etc`, `/usr`, `/var`, `/boot`) are hidden from the file manager via a `/.hidden` overlay — the single source of truth for what the root listing shows. The file manager imposes no filtering of its own, so what you see at `/` is exactly what the OS intends: `Applications`, `System`, `Library`, `Users`, and nothing else.

### Updates apply before the session starts

One part of startup is special: if an update is staged, `com.diamos.updaterd-apply.service` runs before the display manager — the new files land while nothing is using them, then the machine continues into the new version. The user experience is that the update simply happened. (See *Software Updates*.)

---

## Process Management

diamOS replaces the traditional web of init scripts, cron jobs and per-daemon conventions with **SystemStarter** — a service manager inspired by macOS launchd — plus a layer of daemons that continuously tune the machine the way a person with `top` open never could.

### SystemStarter

SystemStarter manages every diamOS daemon from declarative XML plists in `/System/Library/StartupItems`. Services declare `Requires` and `After` keys for ordering, and `KeepAlive` for supervision. systemd retains early boot and platform services; SystemStarter sits above it, product-side.

- **Watchdog with exponential backoff** — a crashed service restarts automatically, with increasing delays so a crash loop can't thrash the machine
- **Written in Era** — SystemStarter and a growing set of daemons are implemented in diamOS's own language (see *The Era Programming Language*), compiling to small native binaries with no interpreter in the loop
- **D-Bus API** — `List`, `Status`, `Start`, `Stop`, `Restart` on `com.diamos.SystemStarter`; the `SystemStarter` CLI renders the same table
- **Independent fallback** — every daemon also carries a plain systemd unit, so it runs even if SystemStarter itself is down

### Scheduling — diamos-sched

diamOS keeps the desktop responsive by adjusting process priorities continuously rather than letting the user feel contention:

- **Foreground boost** — the focused window's process gets elevated priority
- **Auto-nicing** — background CPU hogs are deprioritised after sustained load
- **I/O throttling** — heavy writers get `ionice`d so disk activity can't stall the UI
- **OOM guard** — runaway processes are reaped before the kernel freezes
- **Realtime audio** — audio pipelines get scheduling priority, so no dropouts under load
- **Memory relief** — caches are dropped and swap is managed ahead of critical pressure

### App suspension — diamos-ghost

Apps you're not using shouldn't burn CPU. diamos-ghost watches window focus and usage: an app unfocused for 15 seconds and running under 0.5% CPU is frozen with `SIGSTOP`, and thawed instantly with `SIGCONT` when you return to it. Frozen apps consume zero CPU and zero power. An immunity list protects music players, downloads, and system processes — an app is only ever frozen when freezing is invisible to the user.

### Memory compression — diamos-mem

When memory fills, diamOS compresses it rather than swapping to disk. zram and zswap are configured with `zstd` (falling back to `lz4`), with VM tuning — swappiness, watermarks, compaction — adjusted to prefer compression over eviction. The result is that an 8 GB machine behaves like it has substantially more RAM, and swap thrashing effectively disappears. Compressed, active, inactive and wired figures are published on D-Bus at `com.diamos.Mem`.

### Instant wake — diamos-sleep

diamOS prefers `s2idle` (suspend-to-idle) so a laptop wakes in under half a second, switching to deep sleep automatically when the battery drops below 15%. On wake, display, network, audio, Bluetooth and USB are restored in parallel on a thread pool. Closing the lid and opening it behaves like it does on a phone — instant, and without the beachball.

### Thermal intelligence — diamos-thermal

Fans stay quiet until they're needed. diamos-thermal reads `/sys/class/thermal` and drives PWM fans through `/sys/class/hwmon` with proactive curves — the CPU is ramped *before* thermal limits rather than after — with Quiet, Balanced and Performance profiles switchable over D-Bus at `com.diamos.Thermal` (and from Settings). RAPL/TDP limits are applied per-profile.

### Prediction — diamos-reflex and diamos-prefetch

Two daemons learn how the machine is used and pre-warm what you'll want next:

- **diamos-reflex** builds a Markov model of app-switching patterns plus time-of-day habits. When it predicts an app, it pre-resolves its DNS, warms its config directories into the page cache, and pre-forks a shell if a terminal is coming. All learning is local — patterns live in `/Library/Caches/diamos/reflex/`; nothing leaves the machine.
- **diamos-prefetch** maps which files each app actually reads at launch (up to 200 files per app, 8 apps, 512 MB cap) and prefetches the predicted set at session start with `posix_fadvise`. Frequently used apps open near-instantly because their code is already in RAM.

### Filesystem compression — diamos-compress

Files untouched for 30+ days are transparently compressed with `zstd` in the background — only while the machine is idle — tracked in a SQLite database, and decompressed on access. Disk space is reclaimed without the user doing or noticing anything.

### GPU tuning — reaper-graphics

The GPU is detected at boot and tuned for its vendor and model: Mesa environment, compositor settings (triple-buffering, threaded GL), a persistent shader cache under `/var/cache/reaper-shaders`, and frame-timing monitoring that adjusts on jank. Animations stay smooth because the compositor is configured for the silicon it actually runs on.

---

## DriverKit — Drivers in User Space

System X is diamOS's answer to a question desktop operating systems never answered well: *why must drivers live in kernel space?* It lets third parties write real drivers — filesystems, network devices, block devices, input devices — as ordinary user-space programs, with an object-oriented C++ framework called DriverKit playing the role I/O Kit plays on macOS.

### The Portal

`portal.ko` exposes `/dev/portal` — a bidirectional IPC bridge between kernel and user space built for driver-class latency:

- **Zero-copy shared memory** — mmap'd ring buffers; no syscall per message
- **Multi-server** — up to 16 concurrent user-space servers
- **Capability routing** — the kernel dispatches each message to the server registered for its capability domain
- **Three priority levels** — Normal, High, Urgent, with a dedicated urgent ring
- **Broadcast and sync/async delivery** — poll, blocking-with-timeout, or one-to-many

### Kernel shims

Thin kernel modules convert subsystem events into Portal messages, so a user-space server *is* the driver:

| Shim | Purpose |
|---|---|
| `portal_vfs` | User-space filesystems via the `portalfs` mount type |
| `portal_net` | Virtual NICs backed by user-space servers |
| `portal_blk` | Virtual block devices |
| `portal_input` | Virtual HID devices |

### The DriverKit framework

A C++ framework over libportal provides `DKService` lifecycle, `DKWorkLoop` event dispatch, a `DKDictionary`/`DKObject` data model, and a `DKDRIVER_REGISTER` entry-point macro. A working filesystem driver is about 150 lines of C++; the tutorials go from hello-world to an encrypted block device in three steps.

---

## Applications

### /Applications — where apps live

On diamOS, every app lives in one place. `/Applications` is a real directory at the filesystem root containing every visible installed application — native packages, Flatpaks, elementary apps, diamOS apps — presented as browsable, double-clickable bundles in Files, exactly like macOS.

Each app is a **bundle directory**:

```
/Applications/Calculator.app/
├── Info.json      {"bundle_id", "display_name", "category", "exec", "source"}
└── icon.svg       (or icon.png)
```

Files shows each bundle as a single application entry — its icon and name in the ordinary file grid — not as a folder of text files. Double-clicking launches it.

### Keeping it in sync — diam-appsync

A small service maintains the mirror continuously. It enumerates the same application set the launcher menu uses — `Gio.AppInfo.get_all()` filtered by `should_show()` with Flatpak exports included — resolves each app's icon through the icon theme, and writes or refreshes its bundle. A manifest at `/Applications/.appsync` records what the sync manages: stale mirrors are removed, while anything a user places in the folder is left alone. The sync runs at boot and re-runs automatically whenever an app directory changes.

### Launching — diamapp

One launch path serves Files, the applications menu, and Lexi: `diamapp launch <bundle>` reads the bundle's `Info.json` and launches through `GDesktopAppInfo`, so full desktop-entry semantics — `Exec` field codes, `Terminal`, startup notification — apply to every bundle.

### Folders, macOS-style

A subdirectory of `/Applications` is a folder — in Files and in the apps menu. Each subfolder appears in the launcher as an expandable group, and its apps leave the flat grid entirely. Technical and utility apps — htop, IBus and Mozc configuration, GParted, ImageMagick, TeXInfo, the OS installer, and similar — are automatically demoted into `/Applications/Utilities`, so the everyday grid stays clean while everything remains searchable.

Users can create their own folders and drag apps between them; the sync records and respects those arrangements. And because `/Applications` is world-writable shared space, reorganising is safe by construction — bundles are views onto the real, root-owned app registrations, so nothing a user does in `/Applications` can uninstall or damage an app.

### The apps menu

The wingpanel launcher gains the folder groups above and deduplicates bundles against real app registrations by `bundle_id`, so no app ever appears twice. `diamos-webapps` additionally provides installable web apps (pywebview/WebKitGTK) that land in the same view.

### Installing software — App Installer

When a user downloads a `.deb` — Chrome, Discord, a vendor tool — and double-clicks it, **App Installer** opens. It is a small GTK4/Granite dialog, not a package manager: the app's real icon extracted from the package payload, its name and developer, and a clear trust warning — *"This app isn't from the AppCenter. Only install it if you trust the developer."* — in the spirit of Gatekeeper's informed-consent model.

Pressing **Install** runs the install through PackageKit with a progress bar fed by real transaction phases — dependency resolution, verification, authentication (via `pantheon-agent-polkit`), install — and finishes on a confirmation page. Cancelling mid-install unwinds cleanly. App Installer is the default handler for every `.deb` MIME type, so the download-to-installed path is: double-click, read, trust, done — no terminal involved.

### Messages

A native Messages app (GTK4/Granite) is planned: a pluggable backend interface with a local SQLite store, designed so multiple message transports can sit behind one conversation UI. It is deferred past the Bloom release while the desktop suite takes priority.

---

## The Era Programming Language

diamOS ships its own programming language: **Era**. Era looks like a modern managed language — message-send syntax, automatic memory management, first-class lists and strings — but compiles to plain C and then to a native machine-code binary. There is no VM, no runtime dependency beyond libc, and no interpreter sitting between your code and the CPU.

The compiler, `erac`, is deliberately small: a lexer, a parser, a type checker, and a transpiler that emits C, backed by a compact runtime (`Backstage`) providing strings, lists, file and process helpers, JSON navigation, and a precise garbage collector. Because the output is ordinary C, Era programs link against the same system libraries as everything else — GTK, D-Bus, POSIX — through explicit `c { }` escape hatches when the language doesn't reach far enough.

Era is already the implementation language for diamOS's own daemons. SystemStarter, diamos-prefetch and diamos-sleep are written in Era and compile to small native binaries — no Python interpreter in the service layer. The toolchain itself lives under `/System/Library/Era` inside the immutable core, with `erac` linked onto the PATH, and **diamOS Code** — the included IDE — can scaffold, build and run Era projects from its new-project templates.

The language is young and evolving alongside the OS: features are added to `erac` as real components need them, which is exactly how a platform language should be grown — by porting real software to it.

---

## Search

### diamFS — the file index

diamOS keeps a per-user index of the filesystem so that searching never scans. `diamfsd` maintains a SQLite database at `~/.local/share/diamfs/diamfs.db`, kept current in real time through inotify watches. A dedicated API thread answers queries while indexing continues, so search stays instant even during the first scan.

Clients talk to the daemon over a compact binary protocol on `/tmp/diamfs-<uid>.sock` — by name, by type category (audio, video, photo, document, code), by metadata. `libdiamfs-client.so` is the public client library with headers in `/usr/include/diamfs/`; `diamfs-query` and `diamfs-ctl` are the command-line tools. The daemon runs as an unprivileged systemd user service — one index per user, hardened so a client disconnecting mid-response can't take it down.

### Files

Files integrates the index directly: the headerbar search queries diamFS rather than walking the filesystem, and saved queries become **smart folders** in the sidebar — browsable virtual directories served over `diamfs://` URIs, so a search result set behaves like an ordinary folder you can open, sort, and reopen later.

### Lexi — one search for everything

Lexi is the system-wide launcher: a wingpanel indicator, opened with a keystroke, returning categorised results in a Spotlight-style popover. Apps, files (served from the diamFS index over the same socket protocol, with a transparent fallback when the daemon isn't running), inline calculation, weather, flight status by IATA code, currency conversion, unit conversion, Wikipedia knowledge cards — a recognised entity gets its article summary and image alongside the regular results — media cards for films, TV and music with infobox facts and related works (sequels, series siblings) pulled from Wikidata, stock quotes, date math, percent maths, biography facts read from article infoboxes, dev tools, and web search. One field, everything answerable.

---

## The Desktop

### Files

Files is the elementary file manager extended for diamOS — diamFS search and smart folders, `.app` bundle presentation, `/Applications` as a first-class location in the sidebar, and the `.deb` → App Installer handoff. The root directory shows the curated system layout via `/.hidden` with no artificial filtering of its own.

### Dashboard

Dashboard is a fullscreen widget layer in the spirit of macOS's widget experience: an undecorated overlay that slides a canvas in from the right edge over a translucent backdrop and closes on Esc or a click away. Built on GTK4 and Granite 7, it ships Clock, Calendar, Calculator and Sticky Notes widgets as rounded cards on a persistent board, reached from a wingpanel indicator.

### Window tinting

Settings → Appearance extends the accent system to the whole window. A row of **Titlebar Colour** swatches — Default, Bubblegum, Mint, Lavender, Peach, Sky, Slate, Graphite — recolours every headerbar; the **Tint Window Backgrounds** switch washes the same colour through all window backgrounds, in both light and dark.

The mechanism is layered so no upstream package is ever modified. At build time, tinted variants of the elementary stylesheet are compiled for every swatch, scheme and GTK version. At runtime, the settings daemon composes the chosen tint with the user's accent into a shadow theme under `~/.local/share/themes/` — keeping the *stock* theme name so Flatpak apps keep resolving — writes a marker-guarded CSS override for the titlebar itself with a properly dimmed unfocused state, and performs a sub-second theme flip so the change applies live. Choosing *Mint* retints every window on the desktop as it happens.

### First boot and onboarding

`initial-setup` handles account creation, language and network before the first login; `onboarding` follows with a short welcome tour greeting the user to the system. No cloud account is required, offered, or implied.

---

## Spaces

diamOS ships **Spaces** — named focus contexts that sit one level above virtual desktops. A Space is a complete environment: its own wallpaper, its own set of virtual desktops, its own collection of applications. Where most operating systems offer workspaces that differ only in window placement, a diamOS Space changes the *context* of the machine.

A user might keep a **Home** space with the default wallpaper and everything available, a **Study** space that opens Documents and notes on entry while blocking social apps and websites, and a **Wind down** space with a dimmed evening wallpaper and entertainment apps ready. Spaces are created, renamed, and deleted directly in the multitasking overview — the same gesture surface that manages desktops — and managed in detail from Settings → Spaces, which offers templates (Blank, Study, Wind down) so a new context is seconds away.

Spaces are enforced, not cosmetic:

- **Workspace ownership** — every virtual desktop belongs to exactly one Space, tracked through compositor window properties, so switching Spaces switches the entire desktop layout.
- **Wallpaper** — each Space carries a light and dark wallpaper applied on entry through the desktop's background settings.
- **Auto-launch** — a Space can open a chosen set of applications when entered.
- **App blocking** — blocked applications are filtered out of every launcher surface diamOS controls: the dock, the applications menu, and Lexi refuse to start them while their Space is active.
- **Website blocking** — `spaces-web`, a companion Firefox extension shipped on the image, receives per-Space blocklists over native messaging and enforces them with `declarativeNetRequest`. Blocked navigations land on a styled page naming the Space; subresources are hard-blocked.

The architecture follows the System X pattern: `spacesd`, a session daemon speaking `com.diamos.Spaces` over D-Bus, owns the state (`~/.local/share/diamos/spaces/spaces.json`) and emits `SpaceChanged`/`SpaceUpdated` signals. The vendored compositor (Gala) maps desktops to Spaces and routes activation through the daemon; the dock and launchers query it before spawning anything. Because the compositor is ours, Spaces is a platform feature — not an app that merely asks nicely.

---

## Software Updates — updaterd

diamOS updates the way ChromeOS does: **never overwrite a running system.**

### The flow

```
systemd timer ──→ check manifest ──→ download bundle + signature
                              ──→ verify SHA-256 + GPG
                              ──→ mark pending

next boot ──→ updaterd-apply (before the display manager)
        ──→ back up every file the overlay will overwrite
        ──→ deploy the overlay
        ──→ success: version bump, pending cleared
        ──→ failure: state recorded, backup retained
```

Updates download silently in the background, then apply pre-session at the next boot — the machine simply comes up newer. A manual "install now" path runs the same logic immediately.

### The bundle

An update is deliberately simple — a ZIP anyone can build in one command:

```
update-2.0.1.zip
├── overlay/             ← deployed file-for-file over /
├── update.sh            ← hooks → deploy → daemon-reload
└── description.txt      ← release notes
```

Bundles are served from a static CDN — no update server infrastructure. The manifest carries version, `min_required_version`, release date, release notes, checksum, size, and signature URL.

### Safety properties

| Property | Mechanism |
|---|---|
| **Integrity** | SHA-256 verified before staging |
| **Authenticity** | Detached ed25519 GPG signature against a keyring baked into the image — verification fails closed |
| **Ordering** | `min_required_version` gates updates that need an intermediate release |
| **Recoverability** | File-level backup of every overwritten file; `updaterd rollback` restores it; Btrfs installs get a subvolume snapshot as well |
| **Privilege separation** | Check and download run unprivileged; only apply needs root |

Release notes surface in Settings → System, where users can also check for updates, watch progress, and roll back. Full format reference: `docs/public/updates/format.md`.

---

## Security

**Immutable core.** `/System` is locked with `chattr -R +i` at install; update tooling unlocks and relocks around changes. OS files cannot be modified by any running process, including root.

**Signed updates.** Every bundle carries a detached ed25519 signature verified against a keyring baked into the image; the private key never leaves the release machine. A bad signature means the bundle is deleted, not applied — a compromised CDN cannot push malicious updates.

**Informed installation.** App Installer presents the developer and a trust warning before any third-party package installs, and authentication goes through polkit rather than ambient root.

**Safe suspension.** diamos-ghost never freezes audio, networking, display, or active operations — an app is suspended only when suspension is invisible.

**Local-first.** All learning — app predictions, file index, prefetch maps — stays on the device in `/Library/Caches` and per-user stores. There are no accounts, no analytics, and nothing to opt out of.

---

## Editions and Platforms

One build pipeline produces four editions — each inherits the base and adjusts package and component sets:

| Edition | Target | Highlights |
|---|---|---|
| **desktop** | PCs, laptops | The full experience: Pantheon, all daemons, Firefox |
| **tablet** | Tablets, 2-in-1s | Touch-optimised; drops components that don't suit touch |
| **server** | Headless systems | Subiquity installer, diamOS Console web admin, `diamos-role` server roles, SMB/NFS + Docker + System X out of the box |
| **iot** | Embedded devices | Minimal footprint, mosquitto MQTT |

**diamOS Server 2027** is a product in its own right, not a trimmed
desktop: it builds from the Ubuntu live-server layered image, merges
the two payload layers into the diamOS rootfs (leaving the installer
layers stock), and ships a branded Subiquity that installs the system
straight to bare-metal SSDs. The daemon set carries over minus
sleep/suspend management; SSH is on and UFW is locked to SSH-only
inbound before first boot.

It is built to stand against Windows Server class products:

- **diamOS Console** — a browser admin surface (`diamdash`) on port
  9090 over self-signed TLS generated at first boot: live system
  gauges, processes, systemd services, storage, network, local user
  administration, journal, containers, updater status, a full web
  terminal over WebSocket, and reboot/shutdown. Authentication is real
  PAM against local accounts — Server Manager in a browser, without an
  RDP client.
- **diamos-role** — the "Add Roles and Features" answer. Declarative
  role definitions apply package bundles, enable services, and open
  firewall rules in one command or one Console click: `file-server`
  (SMB + NFS), `directory-controller` (Samba AD DC — diamOS can *be*
  the Windows domain controller), `hypervisor` (KVM/libvirt), `lemp`,
  `database`, `mail`, `dns`, `dhcp`, `monitoring`, `backup-node`,
  `ha` (keepalived + haproxy), `vpn-gateway`, `pki`, `dev`, and
  `print-server`.
- **Windows interop** — sssd, realmd, adcli and krb5 ship on the
  image, so a diamOS Server joins an existing Active Directory domain
  out of the box; the directory-controller role provisions a new one.
- **Server payload** — Samba/Winbind and NFS serving preinstalled,
  WireGuard, certbot with the nginx plugin (Let's Encrypt out of the
  box), restic, prometheus-node-exporter, ZFS tooling, SMART and
  sensor monitoring, chrony, fwupd firmware updates, and the aide +
  lynis audit pair — alongside Docker Engine and Compose.
- **System X on headless** — the portal kernel layer and DriverKit
  framework are delivered through DKMS: module source registers at
  image build and compiles against whichever kernel the installer
  selects (GA or HWE), rebuilding on every future kernel update.
- **Operations** — `diambackup` schedules encrypted restic snapshots;
  updaterd provides GPG-verified updates with rollback; a dynamic
  MOTD shows health, pending updates, and the Console URL on every
  login; a first-boot wizard offers hostname and role selection; and
  unattended security updates plus needrestart close the loop.

Both **amd64 and arm64** are first-class — the same pipeline produces `diamos-bloom-2.0-<arch>.iso` for each. diamOS is designed for diam Systems hardware, and it runs on the PCs people already own — free for personal and non-commercial use, with flat commercial licensing for the server edition.

---

## For More Information

- **System X / Portal** — `docs/public/portal/`: wire protocol, capabilities, priorities, the `portal.h` and libportal API references
- **Kernel shims** — `docs/public/shims/`: vfs, net, blk, input
- **DriverKit** — `docs/public/driverkit/` plus `docs/public/tutorials/` (hello-world → filesystem → encrypted block device)
- **Update bundles** — `docs/public/updates/format.md`: `updates.json` schema, layout, signatures
- **diamOS Server** — `docs/public/server/`: Console administrator guide + role catalog
- **diamFS** — `docs/internal/architecture/diamfs.md`
- **Spaces** — `docs/internal/architecture/spaces.md`: daemon API, enforcement model, phasing
- **The applications layer** — `docs/internal/architecture/applications.md`
- **Architecture internals** — `docs/internal/architecture/`: overview, security model

---

**diamOS Bloom — Core Technologies Overview**
Document version 2.2 · December 2026 · diam Systems
