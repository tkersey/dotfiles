# Zig testing, fuzzing, verifiers, and evidence reuse

Select checks that resolve the actual uncertainty. Use the repository's build
harness when module imports, options, or dependencies matter; honor required
checks without running a redundant full-mode matrix on every edit.

## Validating a Zig project

Inspect existing steps with `zig build --help` first. For Zig 0.17 projects,
canonical lowercase optimize modes are `debug`, `safe`, `fast`, `small`:

```bash
zig build test
zig build test -Doptimize=safe
zig build test -Doptimize=fast
```

- Without a project harness, run a focused `zig test` or disposable harness that
  exercises the project's actual changed code. This skill's bundled example runner
  validates the skill itself, never a consuming project (skill maintenance checks
  live in [tests/README.md](../tests/README.md); optional model-eval discriminators
  in [tests/behavioral_probes.md](../tests/behavioral_probes.md)).
- **Tooling scope caveats:** `zig ast-check` checks syntax/ZIR only (supports both
  `.zig` and `.zon` in 0.17.1; run per-file with `xargs -0 -n 1` when scanning a
  list) and does **not** run full semantic analysis. `zig fmt --check` checks
  formatting only, and `zig fmt` can change bytes relevant to hash/artifact checks
  even when semantics are unchanged.

## Failure discovery and `*std.testing.Smith` fuzzing

- **Allocation & non-allocation failures:** use `std.testing.checkAllAllocationFailures`
  for OOM paths, plus explicit fail points for I/O, callback, cancellation, and
  publication errors (see [ownership & errors](ownership_and_errors.md)).
- **Zig 0.17 fuzzing (`*std.testing.Smith`):** see the runnable differential
  template in [fuzz_differential.zig](fuzz_differential.zig) (`std.testing.fuzz`,
  `smith.eosWeightedSimple`, `smith.value`). Keep crash corpora in `testdata/fuzz/`
  and commit minimized reproductions as deterministic regression tests. A normal
  `zig test` run of a fuzz test executes corpus seeds only—it is not a sustained
  fuzz campaign, and fuzzing alone never proves totality or semantic completeness.
- **Differential oracles:** two wrappers sharing one buggy implementation are not
  independent oracles. Use independent references, scalar baselines, or external
  protocol vectors.

## Verifier completeness (syntax vs semantic validity)

Safe parsing (no crash/OOM/UB on hostile bytes) is **not** verifier completeness.
For parsers, decoders, and verifiers:
- Separate syntax/framing totality from the promised public semantic predicate
  (e.g., `verify()`, `validate()`, `passed()`).
- Test **well-encoded but semantically invalid** inputs alongside malformed bytes:
  omitted or substituted bound facts, equal-length foreign references, wrong
  domain/version/epoch, duplicate or reordered entries, unknown sections,
  noncanonical encodings, out-of-range tags/opcodes, value/metadata disagreement,
  boundary limits, and wrong final state.
- Pair positive controls with negative mutations against the exact public API.

## Forced compile-fail analysis

Because Zig analyzes top-level generic declarations lazily, an uninstantiated
broken `pub fn` can pass `zig test` silently.
- Instantiate every public generic helper across materially different branches
  (empty/nonempty, floats, nested shapes, public vs private hooks).
- For negative compile-fail fixtures, force evaluation inside `comptime { ... }`
  and assert the **exact API-specific diagnostic**—a bare nonzero exit can mask
  a syntax error, missing import, or compiler crash.

## Evidence reuse and invalidation

Distinguish source-level arguments, compiler checks, native execution,
cross-compilation (`--test-no-exec` proves no target runtime behavior), sampled
fuzzing, and unavailable lanes:
- Reuse prior passing checks while relevant inputs and assumptions remain
  unchanged (e.g., a commit-message-only amendment does not invalidate code tests
  unless commit identity is an input to the checked artifact).
- Rerun affected checks whenever source, `build.zig`/`build.zig.zon`, dependencies,
  forks, target/CPU/optimize mode, compiler version, or relevant environment
  changes—or when relevance is unknown.
- Report unavailable compilers, emulators, or targets honestly rather than
  substituting green results from unrelated lanes.
