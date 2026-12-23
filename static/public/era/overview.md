# Era — language overview

era is diamOS's own programming language for system daemons and small
tools. It compiles to C (`erac` is a source-to-source compiler: Era in,
C out, then your system C compiler finishes the job) and ships with a
built-in standard library called **Backstage** plus automatic memory
management for strings.

Era powers the diamOS system daemons — thermal management, memory
pressure response, scheduling, sleep/wake, prefetching — all of which
run under **SystemStarter**, the launchd-inspired init layer described
in [SystemStarter](systemstarter.md).

## Hello world

```era
use Backstage.

era Hello {
    track void(main) -> int {
        [Backstage sing: "Hello, World!"].
        return 0.
    }
}
```

```bash
erac hello.era   # produces ./hello
./hello
```

## Language in one page

- **Statements end with `.`**, not semicolons. Blocks use braces.
- **Types**: `int`, `double`, `string`, `bool`, `void`, fixed arrays
  (`int a[3]`), and `struct`/`record` value types.
- **`era` blocks** group related code; a program is one or more `era`
  blocks. Execution starts at the `main` track.
- **`track`** declares a function: parameters first, name last —
  `track int a, int b(add) -> int` is `add(a, b) -> int`.
- **Message-send syntax** calls tracks and library functions:
  `[Backstage sing: "hi"]`, `p.show()`, `[p move: 1, 2]` are all
  equivalent spellings.
- **Control flow**: `if/else`, `for i in a..b` (end-exclusive),
  `while`, `break`, `continue`.
- **Structs** support fields, methods, and a `new` constructor track:
  `Point p = Point(10, 20)`.
- **Modules**: `use Name.` pulls in `Name.era` from the same directory;
  `use ..utils.` resolves relative to the importing file.
- **C interop**: `extern track` declares C functions, and `c { }`
  blocks embed raw C — this is how Era daemons call into GDBus, sysfs,
  and other C libraries.

## Backstage — the standard library

`use Backstage.` gives you printing, input, strings, math, file I/O,
argv access, shell commands, and GC controls. See
[Backstage API](backstage.md) for the full table.

## Memory

Strings are reference-counted and collected by a built-in garbage
collector — you never free anything. `[Backstage gc_collect]` forces a
collection and `[Backstage gc_stats]` prints allocator statistics.

## Where to go next

- [Era language reference](language.md) — full syntax: tracks,
  forward declarations, structs, modules, C interop
- [Backstage API](backstage.md) — every standard library function
- [SystemStarter](systemstarter.md) — running Era daemons as services
- [Developing diamOS apps](../developing-apps.md) — GTK/Vala apps

The complete language guide, compiler internals, and examples ship in
the source tree at `toolchain/era/docs/` (language-guide.md,
backstage-api.md, architecture.md) with runnable samples under
`toolchain/era/examples/`.
