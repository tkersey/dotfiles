# Zig 0.17 migration map

Use for an actual 0.17 upgrade or a version-sensitive decision. This is not an
instruction to upgrade a pinned project. Release facts are anchored in the
[0.17.1 release notes](https://ziglang.org/download/0.17.1/release-notes.html)
and [0.17.1 language reference](https://ziglang.org/documentation/0.17.1/).
Verify later patches and development builds separately.

## Prioritize meaning before spelling

| Surface | 0.17.1 migration decision | Relevant verification |
| --- | --- | --- |
| Struct/union reflection | Parallel `field_names`, `field_types`, `field_attrs`; constructor attributes are `std.lang.Type.Struct.FieldAttributes` / `Union.FieldAttributes`; attribute field is `attrs.@"comptime"`. | Empty/mixed shapes, field order, comptime-field policy, generated defaults. |
| `@hasDecl` | **Public declarations only**, including within the defining file. A private customization hook can silently stop matching. | Positive public-hook and negative private-hook controls. |
| `@bitCast` | Logical, endian-independent bits; array/vector casts may silently change. `extern` struct/union casts are rejected. | Independent constants, explicit wire-endian tests, target execution. |
| Enum/bitpack conversion | Prefer `@backingInt` / `@fromBackingInt`; input must have the exact backing integer type. Old `@intFromEnum` / `@enumFromInt` are deprecated. | Validate untrusted tags before conversion; never rely on safety traps as parsing. |
| Optimize mode | `std.lang.Optimize`, lowercase tags `debug`, `safe`, `fast`, `small`; use current spellings in CLI/build options too. | Exercise actual selected modes; do not assume old enum-name aliases. |
| Safety query | `@import("builtin").mode.runtimeSafety()` reflects this module's mode only, not local `@setRuntimeSafety` overrides. | Inspect local overrides directly. |
| Target constants | Use `builtin.target.cpu/os/abi/ofmt` rather than deprecated redundant constants. | Explicit target/CPU and ABI checks. |
| Allocators & containers | `std.heap.SafeAllocator` replaces deprecated `DebugAllocator`; **`std.heap.BufferFirstAllocator`** replaces removed `StackFallbackAllocator` (`.init(buffer, fallback)`). `ArrayList.pointer_stability` adds `SafetyLock` checks. | Leaks, OOM injection, fallback boundary, lifetime escape, synchronization. |
| Concurrency & I/O | Synchronization primitives live under `std.Io` (`Mutex`, `Condition`, `RwLock`, `Semaphore`, `Event`, `Group`), not `std.Thread.Mutex/Condition/ResetEvent`. | Cancellation, lock acquisition (`lock(io)` vs `lockUncancelable(io)`), task completion. |
| ZON | `std.zon.parse.fromSlice` / `fromSliceNoAlloc` option-struct / arena-based APIs. | Result lifetime, diagnostics ownership, partial-update guarantees. |
| Build graph & packages | Configurer/maker separation; declare configuration dependencies; use `findProgramLazy`; CLI package override is **`--pkg-dir`** (`ZIG_LOCAL_PKG_DIR`). | Edit file contents, directory entries, and options; confirm cache invalidation. |
| C interop | `@cImport` removed; `Step.TranslateC` deprecated in favor of official `translate-c` package. | Pin translator as a dependency; match target/includes/flags and verify C ABI. |

Candidate search with `rg` (review hits in context; also check build/CI scripts for
`ZIG_LOCAL_PKG_DIR`, `--pkg-dir`, `--cache-poison`, and `--build-runner`):

```bash
rg -n --glob '*.zig' --glob '*.zon' \
  --glob '!**/.zig-cache/**' --glob '!**/zig-cache/**' \
  --glob '!**/zig-out/**' --glob '!**/zig-pkg/**' --glob '!**/vendor/**' \
  '@Type\(|@cImport|@intFromEnum|@enumFromInt|@bitCast|@hasDecl|errdefer\s*\||\.is_comptime\b|std\.builtin|DebugAllocator|StackFallbackAllocator|Thread\.(Mutex|Condition|ResetEvent)|addTranslateC|Release(Safe|Fast|Small)|void\{\}|\*\*' .
```

## Mechanical edits are not semantic validation

Run the selected compiler's `zig fmt` on authorized files, inspect its diff, then
compile. It handles selected syntax migrations but does not establish wire-format,
ownership, dependency-tracking, or hook-selection correctness.

- **Array repetition `**` removed:** replace single-element repeats with typed
  `@splat`; construct multi-element patterns explicitly. A leftover `"ab" ** 2`
  fails with `binary operator '*' has whitespace on one side, but not the other`
  (observed on 0.17.1), which does not name the removal.
- **`void{}` -> `{}`** and **`errdefer |err|` removed:** keep cleanup in `errdefer`
  and observe/log errors at an appropriate `catch` boundary without double-logging
  or weakening the advertised failure guarantee.
- **`i0` removed** and **`internal`/`link_once` linkages** changed; preserve
  uninhabited-type semantics rather than assigning an inhabited backing integer.
- **`@divCeil`** still requires a nonzero denominator and representable result;
  it is not a checked-input validator.
- **`std.mem.eql` on float slices** no longer short-circuits identical addresses
  for NaN; make NaN and signed-zero equality/hashing policies explicit.
- **Other task-dependent API churn:** `Allocator.print`, `bit_set` names,
  `HostName.fromUri`, `Run` argument option structs, `addPassthruArgs`,
  `b.pathList` for `Step.Fmt`, explicit option-path kinds, `b.build_root` -> `b.root`.
  Verify exact signatures in the installed stdlib rather than guessing from 0.16 code.

## Performance and tooling boundaries

Separate cold compilation, warm configure-cache hits, persistent `--watch`
incremental rebuilds, and program runtime; see [build & toolchain](build_toolchain.md)
and [performance & profiling](performance_and_profiling.md).

- The 0.17 incremental-compilation milestone primarily targets `x86_64-linux`
  with `-fincremental --watch`; do not assume equivalent support on macOS/Apple Silicon.
- The new ELF linker is not a universal default; self-hosted WASM progress does
  not imply complete debug-info support.
- LLVM loop vectorization remains disabled for a correctness workaround; do not
  force it back on merely for benchmark numbers.
- The configurer/maker split affected ZLS integration; verify the installed ZLS
  build's 0.17 compatibility rather than diagnosing editor failures as compiler bugs
  or restoring removed custom build-runner overrides.

## Runnable regression tripwires

[zig_0_17_regressions.zig](zig_0_17_regressions.zig) exercises public-only `@hasDecl`,
logical `@bitCast` vs explicit endian reads (runtime and `comptime`), `@backingInt`/
`@fromBackingInt`, `@splat`, `@divCeil`, and NaN `std.mem.eql`.
[io_0_17_patterns.zig](io_0_17_patterns.zig) exercises `BufferFirstAllocator`,
`std.Io.Writer.fixed` / `Reader.fixed`, `std.Io.Mutex`, and `std.Io.Group`.
For cross-endian compile-time checks, run `--compile-only --target aarch64_be-linux-musl`
(compile-only does not prove target runtime codegen).
