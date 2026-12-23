# Developing for diamOS

diamOS Bloom is built on **elementary OS 8.1** — a GTK 3 + Vala desktop.
That means writing a diamOS app is the same job as writing an elementary
app: pick the toolkit, learn the framework docs once, and your app runs
on both.

## The stack

| Layer | Technology |
|-------|-----------|
| Language | Vala (compiles to C via the Vala compiler) |
| UI toolkit | GTK 3 + Granite widgets + libhandy |
| Build system | Meson + Ninja |
| Packaging | `.deb` via AppCenter, or Flatpak |
| Theming | elementary stylesheet + stylesheet-tint |

You don't need to learn anything diamOS-specific to ship a GUI app —
the platform APIs are upstream elementary/GTK. What *is* diamOS-specific:

- **The portal** — hardware services (filesystem, network, block, input)
  are reached through `/dev/portal` rings instead of raw syscalls. See
  [portal overview](portal/overview.md).
- **DriverKit** — C++17 driver framework with D-Bus services. See
  [DriverKit](driverkit/getting-started.md).
- **Era** — our own language for system daemons, compiled by `erac`.
  See [Era overview](era/overview.md).
- **diamFS** — the filesystem index daemon behind file search. See
  [diamFS API](diamfs/api.md).

## Learning resources (elementary)

These are the canonical docs — diamOS inherits the whole stack:

- **App development guide** —
  <https://docs.elementary.io/develop> — walkthroughs for Vala/GTK apps,
  AppCenter submission, translations, and Flatpak packaging. There's a
  machine-readable index at <https://docs.elementary.io/develop/llms.txt>.
- **Vala language & API docs** — <https://valadoc.org> — generated API
  reference for GTK, Granite, libhandy, and the whole Vala ecosystem.
- **Granite widgets** — the elementary widget library
  (`Granite.Header`, `Granite.Dialog`, `Granite.Welcome`, …) documented
  on docs.elementary.io and valadoc.org.
- **Code editor** — the in-tree `src/code` app is a working Vala/GTK4
  editor; `src/files`, `src/music`, `src/lexi` are complete Vala app
  examples with meson builds you can copy.

## Minimal app shape

```
myapp/
├── meson.build          # project + executable + gresources + desktop file
├── src/
│   └── Main.vala        # Gtk.Application entry point
├── data/
│   ├── com.diamos.myapp.desktop
│   └── com.diamos.myapp.gschema.xml   # settings schema
└── po/                  # translations (optional at first)
```

```vala
public class MyApp : Gtk.Application {
    public MyApp () {
        Object (application_id: "com.diamos.myapp");
    }
    protected override void activate () {
        var win = new Gtk.ApplicationWindow (this);
        win.title = "My App";
        win.default_width = 600;
        win.default_height = 400;
        win.show ();
    }
}

int main (string[] args) {
    return new MyApp ().run (args);
}
```

Build inside the diamOS tree like any other component (see `AGENTS.md`
for the component-build system), or standalone:

```bash
meson setup build --prefix=/usr
ninja -C build
sudo ninja -C build install
```

## Conventions to follow

- **Application ID**: `com.diamos.<name>` for first-party apps;
  reverse-DNS for third-party (`org.example.myapp`).
- **Window chrome**: use `Granite.HeaderBar` / `ApplicationWindow`
  header-bar layout — no legacy menu bars.
- **Settings**: GSettings with a compiled gschema under
  `glib-2.0/schemas/`.
- **Strings**: wrap user-visible text in `_()` and ship a `po/` dir —
  the build regenerates translations.
- **Icons**: symbolic icons via `icon-name` properties; full-color
  icons in the app's hicolor tree.

## Publishing

- **AppCenter** is the in-distro store; native `.deb`-style packages
  and curated Flatpaks both appear there, with "Built for diamOS"
  badges on reviewed native packages. See the
  [portal](portal/overview.md) docs if your app needs hardware access.
- **Flatpak** works for sandboxed distribution — Flathub remotes are
  pre-configured on Bloom.

## Where to start reading in this repo

| If you want… | Read |
|--------------|------|
| A complete small Vala app | `src/files/` (image tools), `src/lexi/` (popover UI) |
| A C++ driver | `src/driverkit/` + [DriverKit docs](driverkit/getting-started.md) |
| A system daemon | `src/diamos-thermal/daemon/era/` + [Era docs](era/overview.md) |
| A new init service | `overlay/System/Library/StartupItems/` + [SystemStarter](era/systemstarter.md) |
| The portal wire protocol | [portal docs](portal/overview.md) |
