---
name: zig
description: >-
  Write, debug, review, migrate, and optimize Zig code and build.zig projects.
  Use when a task needs Zig-specific language or toolchain knowledge: .zig,
  build.zig, build.zig.zon, zig build/test failures, version upgrades,
  allocators, ownership and error cleanup, comptime, C interop, cross-compilation,
  performance, fuzzing, linting, or Zig caches. Mechanical edits with no
  Zig-specific decision do not require a separate language pass.
metadata:
  version: "3.3.0"
  activation_cost: low
  default_depth: adaptive
---
# Zig

Complete the requested Zig work against the repository's actual toolchain and
contracts. Choose representations that preserve required laws, ownership, failure
guarantees, and performance without unnecessary machinery. Construction does not
require an existing defect; correct existing code is a valid review outcome.

## Working contract

For version-sensitive work, resolve the requested target and repository pin,
then compare with `zig version`. A minimum version is not an exact pin, and a
development build is not a release. Use `0.17.1` for otherwise unpinned work;
verify the official release index when asked for latest. Match help, documentation,
and stdlib to the selected compiler. Do not silently upgrade a pinned project or
claim validation by a compiler that was not used.

Read only the references needed for the task. Their lenses and examples support
judgment; they do not impose a fixed sequence, a closed set of designs, or
mandatory audit packets/templates. User requirements, repository contracts,
safety obligations, and authorized effects remain binding. Establish consequential
invariants using the relevant code, types, contracts, and evidence; an empty form
is neither a safety defect nor permission to waive a real obligation.

## Reference map

| Task or uncertainty | Reference |
| --- | --- |
| Version selection, 0.16-to-0.17 migration, silent semantic changes | [0.17 migration map](references/zig_0_17_migration.md) |
| Build graph, packages, `--pkg-dir`, `translate-c`, targets, LTO, repo closure | [Build & toolchain](references/build_toolchain.md) |
| Constructive API design, comptime, SoA reflection, generated types, staging | [Comptime](references/comptime.md) |
| Allocators, borrowing, lifetime escape, errors, rollback vs partial progress | [Ownership & errors](references/ownership_and_errors.md) |
| Pointers, sentinels, alignment, logical `@bitCast`, Illegal Behavior, MMIO, C ABI | [Boundaries & layout](references/boundaries_and_layout.md) |
| `std.Io`, `std.process.Init`, writers/readers, `Io.Mutex`/`Group`, atomics, cancellation | [I/O & concurrency](references/io_and_concurrency.md) |
| Tests, OOM/fail-points, `*std.testing.Smith` fuzzing, verifiers, compile-fail, check reuse | [Testing & verifiers](references/testing_and_verifiers.md) |
| Overlapping semantic risks, claim binding, bounded work, assertion pairs, Tiger Style | [Semantic lenses](references/semantic_lenses.md) |
| Build vs runtime measurement, `-fincremental`, LTO, SIMD, `zprof`, DWARF profiling | [Performance & profiling](references/performance_and_profiling.md) |
| Cache inventory/drain, CI cache policy, sandbox permissions, `zig fmt`, `ast-check`, `zlinter` | [Cache & linting](references/cache_and_linting.md) |

The optional `zig_semantic_failure_auditor` provides read-only independent
challenge for a concrete uncertainty. It is not a required stage; the receiving
workflow retains selection, implementation, and closure authority.

## Verification and completion

Use the project's checks for the changed project. Select additional evidence to
resolve specific uncertainty, including contracts that still compile but change
meaning during migration. The bundled example runner validates this skill's own
examples, not a consuming project. Distinguish source arguments, compiler checks,
native execution, cross-compilation, sampled fuzzing, and measured performance.
Reuse checks while relevant inputs and assumptions remain established; rerun
affected checks after relevant changes or when applicability is unknown.

For implementation requests, finish the authorized change, relevant verification,
and delivery; fix introduced failures and rerun affected checks without stopping
for approval at each disposable local test. Preserve user edits and review-only
scope. When a real safety, authority, or dependency boundary blocks one action,
continue independent authorized work and state the actual limitation.

Return the result, consequential decisions, commands/outcomes, and residual risks
in the receiving workflow's format. Do not claim unrun checks, performance gains,
or model-efficacy improvements.
