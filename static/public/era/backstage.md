# Backstage API reference

Backstage is Era's standard library — enabled with `use Backstage.` and
called with message-send syntax:

```era
[Backstage name]                  // no args
[Backstage name: arg]             // one arg
[Backstage name: arg1, arg2]      // several
```

Calls are expressions and nest: `[Backstage sing: "%d", [Backstage
length: s]]`. The compiler type-checks every call.

## Output

| Call | Returns | Description |
|------|---------|-------------|
| `[Backstage sing: fmt, args...]` | void | printf-style line |
| `[Backstage log: fmt, args...]` | void | like `sing`, timestamped |

## Input & conversion

| Call | Returns | Description |
|------|---------|-------------|
| `[Backstage input: prompt]` | string | prompt + read a line |
| `[Backstage parseInt: s]` | int | string → int |
| `[Backstage parseDouble: s]` | double | string → double |

## Strings

| Call | Returns | Description |
|------|---------|-------------|
| `[Backstage length: s]` | int | character count |
| `[Backstage substring: s, start, end]` | string | `[start, end)` slice |
| `[Backstage toUpper: s]` / `toLower` | string | case |
| `[Backstage contains: s, needle]` | bool | substring test |
| `[Backstage split: s, delim, index]` | string | index-th piece |

## Math

| Call | Returns | Description |
|------|---------|-------------|
| `[Backstage sqrt: x]` | double | |
| `[Backstage pow: base, exp]` | double | |
| `[Backstage abs: n]` | int | |
| `[Backstage random: min, max]` | int | inclusive random int |

## Files, time & system

| Call | Returns | Description |
|------|---------|-------------|
| `[Backstage readFile: path]` | string | whole file |
| `[Backstage writeFile: path, text]` | void | overwrite |
| `[Backstage now]` | string | date+time |
| `[Backstage argc]` | int | argv count |
| `[Backstage argv: i]` | string | i-th argument |
| `[Backstage system: cmd]` | int | shell exit status |

## Memory / GC

Strings are garbage-collected; nothing to free manually.

| Call | Returns | Description |
|------|---------|-------------|
| `[Backstage gc_collect]` | void | force collection |
| `[Backstage gc_stats]` | void | allocator stats |

## Extending Backstage

A Backstage function touches three places: `erac/runtime/backstage.c`
(+`.h`), the name map in `erac/transpiler.py`, and the signature table
in `erac/type_checker.py`, plus a case in `tests/test_backstage.py`.
