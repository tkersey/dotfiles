# Zig semantic lenses, claim binding, and engineering contracts

Use these lenses selectively when a Zig design, review, or audit spans multiple
risks. They are non-exhaustive, can overlap, and are **not** compulsory stages,
mutation gates, or reporting schemas. Concise prose is the default; emit a
structured packet only when an explicit caller/consumer requires one.

## Construction as a first-class path

For new Zig code, start from desired behavior and laws: choose the simplest
representation (ordinary values, tagged union, checked witness, comptime plan,
generated type, or runtime interface) that makes invalid states unrepresentable
without unnecessary machinery. Do not invent a defect, counterexample, or audit
packet to justify work under an accepted design; a clean incumbent is a valid
review outcome.

## High-signal semantic lenses

| Lens | Key question | Owning reference |
| --- | --- | --- |
| **Claim binding** | Which authoritative bytes/facts does a receipt, hash, fingerprint, or proof value bind? Can facts be omitted, substituted, or caller-forged? | Below + [Testing & verifiers](testing_and_verifiers.md) |
| **Lifetime escape** | Which owner keeps escaping slices/views alive, and what invalidates them across return, resize, reset, move, or task cancellation? | [Ownership & errors](ownership_and_errors.md) |
| **Failure guarantees** | Does failure uphold the advertised strong, basic, partial-progress, or durable/recoverable guarantee (not merely free memory)? | [Ownership & errors](ownership_and_errors.md) |
| **Verifier completeness** | Are both safe parsing and the exact public semantic predicate enforced against well-encoded invalid inputs? | [Testing & verifiers](testing_and_verifiers.md) |
| **Low-level boundaries** | Do pointer casts, alignment, sentinels, logical `@bitCast`, `undefined`, MMIO, and FFI uphold their invariants across optimize modes? | [Boundaries & layout](boundaries_and_layout.md) |
| **Repository closure** | Do `build.zig`, CI, generators, and test harnesses actually cover added/renamed/retired artifacts in the real diff scope? | [Build & toolchain](build_toolchain.md) |
| **Evidence context** | Do relevant inputs and assumptions still match any reused validation? | [Testing & verifiers](testing_and_verifiers.md) |

Generic words (`proof`, `manifest`, `commit`, `rollback`, `performance`) or raw
tokens (`anytype`, pointers, allocations) locate questions—never automatic
defects.

## Claim binding (receipts, hashes, fingerprints, certificates)

In Zig systems producing proof-like artifacts (receipts, digests, certificates,
validated handles):
- **Single owner of authoritative bytes:** derive digests/proofs from the
  authoritative owner's canonical bytes—never accept a caller-authored hash or
  summary as authority, and never hash uninitialized or native struct padding.
- **Bind the full claim:** ensure the digest/witness binds every fact the public
  predicate promises (domain separator, version, scope/epoch, target identity,
  and payload)—not merely a filename, exit code, or partial metadata.
- **Test forgery directly:** verify the strongest public predicate rejects
  omission, substitution, equal-length foreign references, wrong domain/version,
  and reordering/duplication.

## Bounded work, assertions, and Tiger Style

Apply when reviewing systems limits, resource budgets, or explicit Tiger Style:
- **Bounded work:** every loop, retry, queue, recursion, allocation, or fan-out
  that can grow needs a clear input/structural bound, admission limit, or
  deadline/shutdown contract. Exhausting a runtime budget is an ordinary error,
  never `catch unreachable`. Prefer startup allocation or fixed pools on
  long-lived hot data planes; general CLIs may allocate when aggregate memory and
  ownership remain bounded.
- **Independent assertion pairs:** pair assertions that catch distinct failure
  modes (pre/post transition, producer/consumer, positive/negative space). Do not
  add redundant runtime checks for invariants already enforced by types.
- **Function & line size signals:** target <=70 physical lines for new/growing
  functions and <=100 code points per changed line unless repo style dictates
  otherwise—treat these as review signals, not refactoring quotas that fragment
  coherent logic.
- **Evidence before speculation:** ground claimed defects in a concrete failing
  case or defensible source-level argument (clearly labeled if unexecuted).
  When one unsafe/unauthorized action is blocked, continue independent authorized
  work and state the real limitation.
