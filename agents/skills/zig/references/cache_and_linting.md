# Zig cache hygiene, sandbox errors, formatting, and linting

## Cache directories and Zig 0.17 package safety

Inventory before deletion. Preserve user data, local dependency edits/forks,
and intended build outputs:

| Location | Treatment |
| --- | --- |
| `.zig-cache`, legacy `zig-cache` | Normally rebuildable local cache; still verify no tracked files, symlinks, or nested `.git` repos/worktrees live inside. |
| `zig-out` | Generated install prefix; delete only when opted in (`--include-zig-out`). |
| `zig-pkg` (and `--pkg-dir` / `ZIG_LOCAL_PKG_DIR`) | **Mutable dependency working state—never disposable.** Never target a configured package directory or its ancestors with cache cleanup. |
| Global cache (`zig env` -> `global_cache_dir`) | Subdirectories `o`, `h`, `z`, `b`, `tmp` are disposable object/build caches; **`p` (package store) and any custom/unknown subdirectories must be preserved.** |

**Zig 0.17 `--pkg-dir` / `ZIG_LOCAL_PKG_DIR` hazard:** `zig build/fetch --pkg-dir`
and `ZIG_LOCAL_PKG_DIR` can relocate local package sources *inside* a cache-like
directory (e.g., `.zig-cache/vendor`). Past CLI `--pkg-dir` flags are not
discoverable from the environment—inspect build/CI invocations and pass them to
the drain helper; if package locations are unknown, do not delete.

### Guarded cache drain helper

Resolve `zig_skill_root` to this loaded skill's directory (dry-run by default;
pass `--yes` only when deletion is authorized and Zig builds are stopped):

```bash
uv run --no-project python3 "$zig_skill_root/scripts/zig_cache_drain.py" --root .
uv run --no-project python3 "$zig_skill_root/scripts/zig_cache_drain.py" --root . --yes
uv run --no-project python3 "$zig_skill_root/scripts/zig_cache_drain.py" --root . --include-zig-out
uv run --no-project python3 "$zig_skill_root/scripts/zig_cache_drain.py" --root . --include-global --older-than 7
uv run --no-project python3 "$zig_skill_root/scripts/zig_cache_drain.py" --root . --pkg-dir custom-packages
```

Key safety guarantees enforced by [zig_cache_drain.py](../scripts/zig_cache_drain.py):
- Validates one `--root` at a time (never sweeps nested projects by basename) and
  checks the full selection before deleting anything.
- Protects `zig-pkg`, non-empty `ZIG_LOCAL_PKG_DIR`, repeatable `--pkg-dir` paths
  (resolved against `--root`, including symlink destinations and parent/child
  overlaps), tracked Git files, nested `.git` directories/worktree files,
  symlinked cache dirs, active `zig` processes (`pgrep`), and recent descendants
  (`--older-than`).
- `--global-path` asserts the path from `zig env` (never overrides to an arbitrary
  dir). Under `--include-global`, only known disposable subdirs (`o`, `h`, `z`,
  `b`, `tmp`) are drained; `p` (`CACHE_DEPENDENCIES_UNTOUCHED`) and any extra
  non-standard directories (`CACHE_UNKNOWN_UNTOUCHED`) are left intact, while
  source trees / Git repos are refused (`CACHE_LAYOUT_REFUSED`).
- Does not verify rebuilds; run the project's actual `zig build` when needed.

### Cache routing, CI policy, and sandbox `PermissionDenied`

Route caches deliberately instead of repeatedly draining:

```bash
zig build --cache-dir "$PWD/.zig-cache" --global-cache-dir "$HOME/.cache/zig"
```

- **CI:** use ephemeral per-job local caches; share global object caches only
  under explicit keys/TTLs (Zig version, host/target, build inputs, dep/fork
  state). Never persist mutable `zig-pkg` or global `p/` as disposable cache.
  A cache hit is an optimization, never validation evidence.
- **Sandbox `PermissionDenied`:** diagnose the actual failing path before blaming
  code or blindly rerouting caches. Retry with a writable `--global-cache-dir` /
  `--cache-dir` only when cache access is the identified failure.

## Formatting, `zig ast-check`, and linting

Target authorized files rather than reformatting unrelated or vendor trees:

```bash
zig fmt --check path/to/file.zig
zig ast-check path/to/file.zig
zig ast-check build.zig.zon
```

- Match `zig fmt` to the selected compiler (it can also apply syntax migrations)
  and inspect `git diff` afterward. A formatting-only task does not require extra
  build/test runs beyond repository-required checks.
- In Zig `0.17.1`, `zig ast-check` accepts both `.zig` and `.zon` files (`--zon`
  forces ZON parsing), checks syntax/ZIR only, and does not replace semantic
  compilation or tests (see [testing & verifiers](testing_and_verifiers.md)).
- **Steering `zig fmt`:** a trailing comma where grammar allows requests expanded
  multi-line layout (omit to allow collapsing); arrays use a trailing comma plus
  an intentional first-row break for columnar tables; split differently shaped
  array chunks with `++` (e.g., `.{ "cmd", arg } ++ .{ "--flag", val, }`).
- **Repository lint (`zlinter`):** use the project's existing pinned `zig build lint`
  step when present. Do not install historical `0.16.x` `zlinter` branches into
  a `0.17` project or assume `master` is compatible; a compiler upgrade does not
  authorize adding or upgrading a linter.
