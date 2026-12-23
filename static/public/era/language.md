# Era language reference

A condensed reference for the Era language. The authoritative,
example-checked guide lives in `toolchain/era/docs/language-guide.md`;
this page covers everything needed to write daemons and tools.

## Program structure

```era
use Backstage.

era MyDaemon {
    // global state shared by this era's tracks
    string state = "init".

    track void(main) -> int {
        [Backstage sing: "running"].
        return 0.
    }
}
```

- Statements end with `.` — including `return 0.`
- Comments: `// line` and `/* block */`
- One or more `era` blocks per file; `main` is the entry point

## Types

| Type | Notes |
|------|-------|
| `int` | 64-bit integer |
| `double` | floating point |
| `string` | text; `+` concatenates, `==`/`!=` compare |
| `bool` | `true` / `false` |
| `void` | return/parameter lists only |
| `T name[n]` | fixed-size array |
| `struct` / `record` | user-defined value types |
| `list[T]` | growable list (see `toolchain/era/docs/`) |

No cast syntax; `int`/`double` mix in arithmetic like C.

## Tracks (functions)

Parameters first, name in parentheses last:

```era
track int a, int b(add) -> int { return a + b. }
track void(main) -> int { ... }
track string name(greet) -> void { ... }
```

Call spellings are equivalent: `add(2, 3)`, `[add 4, 5]`,
`greet("Al")`, `[greet: "Al"]`, `hello()`, `[hello]`.

Global variables declared directly inside an `era` are shared by all
its tracks. Tracks can be recursive and see each other regardless of
order.

### Forward declarations

```era
@declarations {
    - track void(main) -> int.
}

era Forward {
    + track void(main) -> int {
        return 0.
    }
}
```

## Control flow

```era
if n > 3 {
    ...
} else {
    ...          // else-if unsupported — nest ifs
}

for i in 0..4 {   // i = 0..3, end exclusive
    if i == 1 { continue. }
    ...
}

while true {
    if done { break. }
    ...
}
```

`try/catch/finally` parses but errors can't be raised yet.

## Structs, records, methods

```era
struct Point {
    int x.
    int y.

    track int nx, int ny(new) -> Point {   // constructor
        Point p.
        p.x = nx.
        p.y = ny.
        return p.
    }

    track int dx, int dy(move) -> void {
        this.x = this.x + dx.
        this.y = this.y + dy.
    }
}

Point p = Point(10, 20).
p.move(5, 5).          // or [p move: 5, 5]
```

- `new` inside a struct is its constructor
- `this` refers to the instance inside methods
- One level of member access only: `p.x` and `this.x` work;
  `a.b.c` does not (known limitation)

## Modules

Each file holds `era` blocks; call across files as `Era.track(...)`:

```era
// main.era
use Backstage.
use Math.            // Math.era next to this file
use ..utils.         // ../utils.era relative to this file
use ..lib.text.      // ../lib/text.era
```

Compile only the entry file: `erac main.era`. File-name resolution
tries `Name.era`, `name.era`, `Name.era` capitalized variants.

## Talking to C

Two mechanisms:

**`extern track`** — declare a C function that exists at link time:

```era
extern track double x(sqrt) -> double.
```

**`c { }` blocks** — raw C at era level (globals, helpers) or inside a
track (statements). This is how Era daemons embed GDBus servers:

```era
extern track void(my_dbus_serve) -> void.

c {
    #include <gio/gio.h>
    void my_dbus_serve(void) { /* GDBus main loop */ }
}

track void(main) -> int {
    my_dbus_serve().
    return 0.
}
```

C functions are reached from Era tracks directly by name. For the
reverse direction (C calling into Era), declare an `extern track` in
Era and provide the C-callable symbol — see
`src/diamos-thermal/daemon/era/main.era` for a complete GDBus-shim
example.

## Arrays

```era
int scores[3] = [90, 80, 70].
scores[1] = 85.
```

Index with `[]`; bounds are the declared size.

## Format strings

`sing`/`log` accept `%d` (int), `%s` (string), `%f` (double), `%b`
(bool), `%%`. Escapes: `\n`, `\t`, `\"`, `\\`. `%c`/`%x` unsupported.

## Compiling

```bash
erac file.era [-o name] [--gtk] [--libs "..."]
```

`erac` runs lexer → parser → module resolution → type checker → C
transpiler → system C compiler with the Era runtime
(`backstage.c` + `gc.c`) linked in.
