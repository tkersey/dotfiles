# Zig 0.17 explicit I/O, concurrency, atomics, and cancellation

Use for `std.Io`, `std.process.Init`, fixed/buffered readers and writers,
`std.Io.{Mutex,Condition,RwLock,Semaphore,Event,Group}`, threads, atomics,
reclamation, progress guarantees, and cancellation.

## Zig 0.17.1 explicit capability surface

Zig 0.17 carries explicit capabilities rather than ambient global I/O or
`std.Thread.Mutex`. Verify exact signatures in the installed stdlib; key 0.17.1
surfaces (exercised in [io_0_17_patterns.zig](io_0_17_patterns.zig)):

- **Process entry (`std.process.Init`):** fields include `minimal`,
  `arena: *std.heap.ArenaAllocator` (threadsafe, freed on exit), `gpa: Allocator`
  (threadsafe, leak-checked in `debug`), `io: std.Io`, `environ_map: *Environ.Map`
  (not threadsafe), and `preopens`. Interpret args/env at `main` and pass explicit
  capabilities (`Allocator`, `std.Io`, parsed config, `Dir`, clock/RNG) to library
  code. Never construct a hidden `std.Io.Threaded` inside a library solely to avoid
  accepting `io: std.Io`.
- **Fixed writers & readers (no hidden allocator):**
  - `var writer: std.Io.Writer = .fixed(&buf);` -> `try writer.print(...)`,
    read output via `writer.buffered()` (or `buf[0..writer.end]`).
  - `var reader: std.Io.Reader = .fixed(input);` -> `take`, `takeArray`,
    `readSliceAll`, `takeDelimiter`, `takeDelimiterExclusive`, `takeByte`.
- **Synchronization lives on `std.Io`, not `std.Thread`:**
  - `std.Io.Mutex` (`var m: std.Io.Mutex = .init;`): `try m.lock(io)` returns
    `Cancelable!void`; use `m.lockUncancelable(io)` when cancellation cannot be
    handled cleanly; `m.tryLock()` is non-blocking; release with `m.unlock(io)`.
  - Sibling primitives: `std.Io.Condition`, `std.Io.RwLock`, `std.Io.Semaphore`,
    `std.Io.Event`.
- **Structured task groups (`std.Io.Group`):**
  - `var group: std.Io.Group = .init;`
  - `defer group.cancel(io);` (idempotent when empty; releases resources and waits
    for tasks to finish before returning).
  - `group.async(io, fn, args)` (may run lazily/concurrently; return type coerces
    to `Cancelable!void`) vs `try group.concurrent(io, fn, args)` (requires real
    concurrency, returns `ConcurrentError!void`).
  - `try group.await(io)` awaits completion and propagates cancellation.
- **Tests (`std.testing.io`):** backed by `std.testing.io_instance: Io.Threaded`—it
  is **not** automatically an in-memory or hermetic sandbox. Keep filesystem,
  network, environment, and time dependencies explicit; use fixed readers/writers
  and injected clocks/seeded non-crypto RNGs for deterministic unit tests (never
  replace required cryptographic entropy with a deterministic production RNG).

## Choosing a concurrency mechanism

Choose the simplest mechanism that satisfies the actual progress, contention, and
lifetime contract:

| Need | Candidate & key obligation |
| --- | --- |
| Exclusive mutation | Single owner or `std.Io.Mutex`; verify lock order, reentrancy, and whether blocking/cancelable work runs under the lock. |
| Read-heavy state | Immutable snapshots, sharding, or `std.Io.RwLock`. |
| Independent counter | `std.atomic.Value(T)` with `.monotonic` when publishing no other memory. |
| One-time publication | Release/acquire atomic state or mutex with explicit lifetime proof. |
| Related I/O tasks | `std.Io.Group` (`defer group.cancel(io)` + `try group.await(io)`). |
| Required nonblocking progress | Algorithm + safe reclamation meeting that guarantee; a mutex is not a semantics-neutral fallback. |
| Hardware registers | `volatile` MMIO per device manual, never assumed concurrent-memory sync (see [boundaries & layout](boundaries_and_layout.md)). |

## Memory ordering, reclamation, and progress

In Zig 0.17, atomic ordering metadata is `std.lang.AtomicOrder`:
- `.monotonic` suffices only when no other memory depends on the load/store.
- `.release` / `.acquire` publish initialized state **only** when the reader
  synchronizes on that exact atomic publication; order names alone prove nothing.
- `.seq_cst` strengthens total order where needed, but never solves lifetime or
  reclamation.
- For `cmpxchgWeak`/`cmpxchgStrong`, keep success and failure orderings distinct
  (failure performs no write; weak permits spurious failure and needs a retry loop).

**Lifetime & reclamation:** publishing a pointer does not keep its target alive.
Establish safe reclamation (epoch/hazard/refcount/quiescent-state/ownership
transfer) before readers can observe or retain the pointer, accounting for ABA,
wraparound, allocator domains, and shutdown races. `ArrayList.pointer_stability`
and thread-safe allocators are **not** reclamation schemes.

**Progress:** a mutex-free retry loop is not automatically lock-free (allocation,
callbacks, or reclamation can block). Do not silently weaken a required
nonblocking progress contract.

## Cancellation and failure guarantees

- Establish full task completion (`group.await(io)` or `group.cancel(io)`) on
  both success and error/early-return paths **before** destroying borrowed inputs,
  group storage, or shared state.
- Freeing resources on cancellation does **not** undo already-written bytes or
  external side effects; preserve the API's advertised rollback, partial-progress,
  or idempotency contract (see [ownership & errors](ownership_and_errors.md)).
- Stress tests sample interleavings and find bugs; they never prove linearizability
  or nonblocking progress. Report algorithmic proofs separately from observed runs.
