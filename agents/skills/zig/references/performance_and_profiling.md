# Zig performance and profiling

Use for Zig-specific build time, binary size, LTO, allocation pressure, SIMD,
and profiling mechanics. For general profiling methodology, experiment design,
and benchmark discipline (baselines, noise, statistical discipline, DCE guards),
compose with `$tune`. Report `UNMEASURED` rather than implying unmeasured gains.

## Separate the four measured questions (Zig 0.17)

Zig 0.17 splits configuration from build execution. Measure separately:
1. **Cold compilation** (declared local + global cache state);
2. **Warm configure-cache hits** (no-change rebuilds);
3. **Persistent incremental rebuilds** (`-fincremental --watch`);
4. **Produced-program runtime & memory** (external input, warmup, repeated
   samples, checksum/correctness guard, production mode `fast`/`safe`/`small`).

A faster warm configure step is not faster semantic analysis, and a smaller
object is not lower runtime latency. Pin CPU/features when comparing across
machines.

**Zig 0.17 platform & backend boundaries:**
- The 0.17 incremental-compilation milestone primarily targets **`x86_64-linux`
  with its ELF linker** (`-fincremental --watch`). Do not promise equivalent
  gains on macOS/Apple Silicon or switch backends merely because one is new.
- **LLVM loop vectorization remains disabled** in 0.17 as a correctness
  workaround; do not force it back on for benchmarks. Explicit `@Vector` SIMD
  and auto-vectorization are distinct mechanisms.
- Experimental WASM debug-info progress is not a production profiling guarantee.

## LTO and binary size

LTO is a release hypothesis, not a default debug or correctness lane. Confirm
LLVM/LLD/target/object-format support and prefer the repository's build harness
(see [build & toolchain](build_toolchain.md) for `exe.lto = .thin`):

```bash
zig build-exe src/main.zig -O fast -fno-lto
zig build-exe src/main.zig -O fast -flto=thin
zig build-exe src/main.zig -O fast -flto=full
zig build-exe src/main.zig -O small -flto=thin
```

Compare `none` / `thin` / `full` under identical workload, target/CPU, mode, and
correctness guard, recording artifact size, strip/debug state, and compile/link
time. Never infer runtime speed from binary size alone.

## Allocator and CPU profiling

- **Allocator instrumentation (`zprof` / custom wrapper):** use the project's
  pinned allocator wrapper or verify `zprof` compatibility with Zig 0.17 before
  adding it (older `v4.0.0` recipes targeted 0.16). Measure allocation/free
  counts, allocated/freed bytes, live/peak requested bytes, leaks, and contention.
  Requested bytes != process RSS; allocator counters != wall-clock latency;
  `SafeAllocator` checks do not establish production throughput or race freedom.
- **CPU sampling:** build through the repository's release/profiling lane using
  0.17 lowercase modes (`fast`/`safe`), preserving DWARF/frame pointers separately
  from stripped shipping builds:
  - Linux: `perf record --call-graph dwarf -- ./zig-out/bin/app` -> `perf report`
  - macOS: Instruments Time Profiler on the optimized binary
  - Timeline/causality: Tracy only when cross-task timing genuinely requires it.
- If stacks are broken, check stripping, DWARF, frame pointers, backend, and
  linker support for the selected target (do not carry obsolete linker bans from
  older releases). `zig objdump` inspects object metadata and does not replace
  a disassembler or CPU profiler.

## Layout, specialization, and SIMD

- Inspect AoS vs SoA, hot/cold splitting, pointer chasing, false sharing,
  alignment, and comptime specialization cardinality alongside build time and
  binary size.
- Pair explicit `@Vector` SIMD with an independent scalar oracle, explicit CPU
  features, alignment, and tail handling. Remember 0.17 logical `@bitCast`
  semantics before treating vector bit-casting as host memory layout (see
  [boundaries & layout](boundaries_and_layout.md)).
