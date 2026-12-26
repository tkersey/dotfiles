# Zig pointer boundaries, layout/ABI, MMIO, and Illegal Behavior

Use for raw pointers, casts, sentinels, alignment, `extern`/`packed` layout,
logical `@bitCast`, `undefined`, `@setRuntimeSafety(false)`, MMIO, C/FFI
boundaries, and explicit hazard audits. Zig has no `unsafe` keyword: a hazardous
token locates a question, not a defect. Preserve valid implementations when their
invariant holds; establish missing invariants directly in code and tests.

## Pointer and layout vocabulary

| Type | Contract |
| --- | --- |
| `*T` / `[*]T` / `[]T` | Single-item / unbounded many-item / bounded slice; none encode ownership or aliasing. |
| `[*:s]T` / `[:s]T` | Sentinel-terminated pointer or slice; requires backing sentinel storage and stability. |
| `[*c]T` | C pointer coercion; validate nullability and bounds before exposing a Zig slice. |
| `*align(n) T` | Explicit alignment only; does not prove extent or valid destination bit patterns. |
| `*volatile T` | Side-effecting access (MMIO), **not** thread synchronization or memory barrier. |
| `allowzero` | Address zero is legitimately mapped under an explicit contract. |
| `struct` vs `extern` vs `packed` | Ordinary `struct` has compiler-chosen layout; `extern` matches target C ABI (not portable wire format); `packed` defines bit layout with bit-offset/alignment pointer limits. |

Prefer bounded slices for Zig buffers and explicit endian parsers for hostile
wire/disk bytes. Check `@sizeOf`, `@alignOf`, `@offsetOf`, `@bitOffsetOf`, and
`@bitSizeOf` against independent C/format constants rather than copying values
from the implementation under test.

## Zig 0.17 logical `@bitCast` and backing conversions

- **`@bitCast` is endian-independent logical bits, not a memory view:** array and
  vector elements contribute bits low-to-high (`[2]u8{ 0x12, 0x34 }` casts to
  `u16` `0x3412` on both little- and big-endian). Use `std.mem.readInt`/`writeInt`
  for explicit wire endianness. See [zig_0_17_regressions.zig](zig_0_17_regressions.zig)
  and [0.17 migration](zig_0_17_migration.md).
- **`extern` structs/unions are rejected by `@bitCast`:** do not blindly replace
  with `@ptrCast` or union punning without proving size, alignment, lifetime,
  aliasing, valid bit patterns, and padding policy. Never hash or serialize
  unspecified native struct padding as canonical identity.
- **Enum/packed conversions:** prefer `@backingInt` / `@fromBackingInt` (exact
  backing integer required). Validate untrusted enum tags before conversion;
  never treat a runtime safety trap as input parsing.

## Projection, alignment, bounds, and witnesses

- **Pointer projection (`@ptrCast`, `@alignCast`, `@ptrFromInt`, `@fieldParentPtr`,
  `std.mem.bytesAsSlice`/`bytesAsValue`):** establish extent, alignment, valid
  destination bits (e.g., valid enum tags), initialization, provenance, lifetime,
  mutability, and aliasing. `bytesAsSlice` preserves input alignment (`[]u8` ->
  `[]align(1) T`); checking length and alignment alone does not validate arbitrary
  `T` bit patterns.
- **`@alignCast` is runtime-safety-only:** for a public fallible API taking
  untrusted alignment, check `@intFromPtr(ptr) % @alignOf(T) == 0` and return an
  error *before* `@alignCast`—never advertise a recoverable error while trapping
  in `debug`/`safe` and causing UB in `fast`/`small`.
- **Qualifier casts (`@constCast`, `@volatileCast`, `@addrSpaceCast`):** do not
  make read-only storage writable or side-effecting accesses ordinary.
- **Overflow-safe bounds:** prove `offset <= buf.len` before checking
  `len <= buf.len - offset`. Keep validated ranges tied to the exact backing
  buffer; a detached `(offset, len)` struct is not authority to slice another buffer.
- **Sentinels:** verify sentinel storage exists at the end index and cannot be
  overwritten while borrowed; avoid unbounded scans of untrusted foreign pointers.
- **Witnesses in a non-borrow-checked language:** a wrapper struct or type name
  proves only what its constructors and all mutation paths maintain. A public
  backing field (e.g., `bytes: []const u8`) lets callers construct invalid values
  and bypass validation. Do not invent decorative wrappers where the existing API
  already carries the invariant. See [ownership & errors](ownership_and_errors.md).

## Safety-disabled scopes and `undefined`

- Keep `@setRuntimeSafety(false)` minimal and prove every reachable caller
  satisfies all unchecked preconditions (bounds, shifts, overflow, optional
  unwraps, enum tags). Visibility (`fn` vs `pub fn`) alone proves nothing.
- `@import("builtin").mode.runtimeSafety()` reflects the module optimize mode
  (`debug`/`safe`/`fast`/`small`), not local `@setRuntimeSafety` overrides.
- `undefined` is valid for output/scratch buffers only if every field/byte is
  initialized before any observation—including error cleanup, logging, hashing,
  and equality. Track partial acquisition cleanly so cleanup never touches
  uninitialized owners.

## MMIO and C/FFI boundaries

- **MMIO:** `volatile` preserves side-effecting access, not synchronization or
  ordering. Avoid packed-field pointers where unaddressable; whole-register
  volatile access avoids compiler RMW, but device manuals still govern width,
  barriers, reserved bits, read side effects, and write-one-to-clear (W1C) bits.
  Use `allowzero` only when address zero is mapped.
- **C/FFI & assembly:** in 0.17 `@cImport` is removed—use the pinned `translate-c`
  package via `build.zig`. At every foreign boundary establish: defining symbol/header,
  calling convention, nullability & pointer/length pairing, allocator/free domain,
  borrowed/thread-local lifetime, status/errno translation, callback threading/reentrancy,
  and panic/unwind containment. Keep translated declarations behind one typed wrapper.

## Fast paths and explicit hazard audits

- **Fast paths & SIMD:** keep an independent correctness oracle (scalar reference,
  protocol vectors, mathematical constants) covering empty/short inputs, alignment,
  tails, and CPU features. `@prefetch` is a hint, not memory validation. Measure
  claimed gains (see [performance & profiling](performance_and_profiling.md)).
- **Explicit comprehensive hazard audits:** when a full inventory is requested,
  declare scope and gaps (source, generated, translated C, custom package paths).
  Prefer grouping related nested casts by invariant owner rather than per-token
  paperwork, and report stable location, operation, invariant owner, reachability,
  relevant modes/targets, evidence, and disposition (irreducible boundary /
  measured fast path / removable hazard—no quota of rejected alternatives).
  Candidate scan from the project root:

```bash
rg -n --hidden --glob '*.zig' \
  --glob '!**/.git/**' --glob '!**/.zig-cache/**' --glob '!**/zig-cache/**' \
  --glob '!**/zig-out/**' --glob '!**/zig-pkg/**' --glob '!**/vendor/**' \
  '@setRuntimeSafety|@ptrCast|@alignCast|@ptrFromInt|@intFromPtr|@bitCast|@constCast|@volatileCast|@addrSpaceCast|@fieldParentPtr|allowzero|volatile|extern |packed |asm\b|unreachable|undefined|\[\*c\]|\[\*\]|\[\*:|bytesAsSlice|bytesAsValue' .
```

Select discriminating optimize modes (`debug`/`safe`/`fast`/`small`) and
cross-endian `--compile-only` / native execution lanes matching the actual risk
rather than blindly running all four modes on every edit. See
[I/O & concurrency](io_and_concurrency.md) for atomics and reclamation.
