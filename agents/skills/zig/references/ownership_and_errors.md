# Zig ownership, allocators, errors, and state transitions

Use for allocated or borrowed results, arenas, containers, ownership transfer,
fallible APIs, `errdefer`, rollback vs partial progress, and allocation-failure
testing. Make consequential ownership and failure guarantees explicit in APIs
and tests.

## Ownership at the boundary

Distinguish borrowed, owned, transferred, arena-owned, and caller-allocated data:

- A returned slice must expose its backing lifetime, duplicate into a durable
  owner, or carry/transfer the backing owner. Never return a view into a temporary
  arena, deinitialized parser, moved staging object, or reallocating container
  without an enforced lifetime contract.
- Owning wrappers must not be trivially copied into duplicate ownership. Preserve
  allocator provenance through transfer and deinitialization.
- For complex multi-owner APIs, map escaping fields to backing owner, storage
  domain, invalidators, and cleanup owner where needed to verify safety.

## Zig 0.17 allocators and containers

| Workload | Candidate and obligation |
| --- | --- |
| Library | Caller-provided `std.mem.Allocator`; no hidden process-global allocator. |
| Tests | `std.testing.allocator` + OOM injection (`checkAllAllocationFailures`). |
| Known maximum | Caller storage or `std.heap.FixedBufferAllocator`; bounded OOM is normal. |
| Stack-first with fallback | **`std.heap.BufferFirstAllocator.init(buffer, fallback)`** (0.17 replacement for removed `StackFallbackAllocator`). Neither allocator state nor stack-backed allocations may escape `buffer`'s lifetime; test the fallback boundary, not only the stack path. See [io_0_17_patterns.zig](io_0_17_patterns.zig). |
| Diagnostics | **`std.heap.SafeAllocator`** (0.17 replacement for deprecated `DebugAllocator`). Leak checks supplement, not replace, ownership/OOM tests; backing memory frees on deinit; thread-safe allocation does not synchronize user data; addresses are not durable identities. |
| Request/frame scratch | `ArenaAllocator` with an explicit reset/deinit boundary and no escaping borrows. |
| Hot/long-running paths | Explicit frees, bounded pools, preallocation; measure count and contention. |

Avoid `page_allocator` as a lazy library default.

Check container invalidation across append/insert reallocation, map rehash,
removal/swap, arena reset, moves/copies, and deinit:
- **0.17 `ArrayList.pointer_stability` (`SafetyLock`):** detects selected illegal
  mutations while locked, but does not extend borrow lifetimes, forbid all aliases,
  or synchronize threads. Verify which methods actually assert the lock.
- **0.17 ZON (`std.zon.parse.fromSlice` / `fromSliceNoAlloc`):** revisit result
  and diagnostics ownership at call sites rather than only renaming entry points;
  keep arena-backed parses and their views inside one owner.

## Error design and Zig 0.17 `errdefer`

| Category | Handling |
| --- | --- |
| Domain/protocol | Named/inferred precise error set so callers can discriminate. |
| Resource (OOM, capacity, depth/work budget) | Propagate cleanly; never hide exhaustible budgets behind `catch unreachable`. |
| Environment (I/O, permissions, network) | Preserve diagnostics; map errno/status once at the integration boundary. |
| Programmer bug | `std.debug.assert` / `unreachable` only when an invariant truly excludes it. |

Prefer named or inferred error sets inside libraries; widen to `anyerror` only at
genuine polymorphic/integration seams.

**Zig 0.17 breaking change — `errdefer |err|` removed:** keep resource cleanup in
plain `errdefer`, and observe/log errors at a `catch` boundary without double-logging
or changing the advertised failure guarantee. Protect each acquisition before the
next fallible step and disarm cleanup only after valid ownership transfer:

```zig
const a = try allocator.dupe(u8, input_a);
errdefer allocator.free(a);
const b = try allocator.dupe(u8, input_b);
errdefer allocator.free(b);
```

## Failure guarantees for state transitions

Memory cleanup (`errdefer`) alone is **not** state rollback—freeing allocations
does not restore counters, indexes, journals, outboxes, or published events.
First establish which guarantee the API actually promises:

| Guarantee | Required behavior on failure |
| --- | --- |
| Strong / transactional | All advertised observable state equals pre-state. |
| Basic | Invariants and ownership remain valid; state may have changed. |
| Partial progress | Completed work (e.g., streaming prefix) and retry/resume semantics are represented or documented. |
| Durable / recoverable | Commit status, recovery, replay, and idempotency are unambiguous. |

- **Strong guarantee topology:** prepare all fallible work first (allocate, dupe,
  validate, reserve capacity, build events/refs), commit a non-fallible state
  transition, then publish. Watch whether capacity reservation invalidates
  advertised borrows. If rollback is used instead, it must cover every promised
  owner without allocating or failing.
- **Post-commit publication failure:** never return an ordinary "nothing happened"
  error after state has committed; distinguish not-committed, committed, and
  committed-but-publication-incomplete so callers cannot trigger unsafe retries.
- **Do not invent transactional rollback** when an API legitimately advertises
  basic validity or partial progress (such as a streaming writer).
- Under **every** guarantee, failure must not leak, double-free, or leave
  ownership ambiguous.

## Verification

- Test zero/max inputs, repeated init/deinit, exact-once transfer/disposal, and
  container invalidation.
- Use `std.testing.checkAllAllocationFailures` for OOM paths, **plus** targeted
  non-allocation fail points for I/O, callback, and publication failures.
- For strong guarantees, assert full advertised pre-state == post-state at each
  fail point (including counters, indexes, events, and refs); for weaker guarantees,
  test continued validity, reported partial progress, or durable replay/idempotency.
