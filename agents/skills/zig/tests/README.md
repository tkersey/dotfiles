# Zig skill maintenance tests

Requirements: Python 3.11+, Git, and `uv`; Zig `0.17.1` for real compiler checks.
`toolchain.py` owns the bundled example version and canonical optimize tags
(`debug`, `safe`, `fast`, `small`). These checks validate this skill package—never
a consuming project.

From this skill directory:

```bash
uv run --no-project python3 -m unittest discover -s tests -p 'test_*.py'
uv run --no-project python3 tests/check_zig_examples.py --zig zig --optimize debug
uv run --no-project python3 tests/check_zig_examples.py --zig zig --optimize safe
```

`check_zig_examples.py` discovers every `references/*.zig` file (currently
`comptime_patterns.zig`, `fuzz_differential.zig`, `io_0_17_patterns.zig`,
`partial_type.zig`, and `zig_0_17_regressions.zig`) and every forced
diagnostic-specific negative fixture in `tests/compile_fail/`, using disposable
temp caches. Exit codes: `0` pass, `1` test or expected-diagnostic failure,
`2` missing/wrong-version compiler (`VERSION_MISMATCH` / `ZIG_EXAMPLES_UNAVAILABLE`).

For cross-endian compile-only checks (does not execute target machine code):

```bash
uv run --no-project python3 tests/check_zig_examples.py --optimize safe \
  --compile-only --target aarch64_be-linux-musl
```

The Python unittest suite covers `zig_cache_drain.py` safety invariants, contract
and link integrity (including zero orphaned references or `.zig` fixtures and
empty `NEG-000004` route aliases), documented CLI commands, and runner exit-code
classification. Stub-compiler tests prove control flow only, not Zig semantics.
