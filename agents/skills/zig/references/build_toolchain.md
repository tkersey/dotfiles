# Zig build, packages, targets, C interop, and repository closure

Use for `build.zig`, `build.zig.zon`, cross-compilation, package pins, C/C++
integration, release/LTO options, generated artifacts, and repository closure.
Inspect only the build inputs and steps relevant to the task.

## Toolchain and optimize modes

Establish actual support with `zig version`, `zig env`, and `zig build --help`.
A `minimum_zig_version` in `build.zig.zon` is not an exact compiler pin.

In Zig 0.17, optimize mode is `std.lang.Optimize` with lowercase tags: `debug`,
`safe`, `fast`, `small`. Use those spellings for new commands and options; check
project-specific option parsing rather than assuming old aliases work:

```bash
zig build test -Doptimize=debug
zig build test -Doptimize=safe
zig build test -Doptimize=fast
zig build -Doptimize=small
```

Select modes that discriminate the risk (ABI, endian, safety checks, optimizer);
do not blindly run all four for every edit. Use the repository's build harness
when module imports, options, or dependencies make bare `zig test` insufficient.
Cross-compilation (`--test-no-exec` / `-Dtarget=...`) does not establish target
runtime behavior.

## Configurer / maker separation (Zig 0.17)

Configuration and graph execution are separate processes. Treat `build.zig` as
constructing a cacheable build graph, not as an arbitrary script rerun on every
invocation:

- Declare filesystem observations that affect graph shape/outputs using
  `dependOnFileContents`, `dependOnFileMetadata`, `dependOnDirectoryContents`, or
  `dependOnDirectoryMetadata`. A directory-entry dependency does not recursively
  track file contents.
- Prefer `findProgramLazy` when a tool is needed only at make time. `findProgram`
  is appropriate when configuration depends on the result, but poisons configure
  cache reuse.
- Never hide untracked observations with `--cache-poison=ignored`; use
  `--cache-poison=disallowed` as a scoped diagnostic when chasing unexpected
  poisoning. Use `--print-configuration` and `zig cache-cat` to inspect graph and
  cache state. Test real file-content or directory-entry edits rather than trusting
  only a clean rebuild.
- Replace configure-time `b.args` inspection with `run.addPassthruArgs`. Review
  renamed `Run` `*Arg2` option structs, `b.pathList` for `Step.Fmt`, tracked vs
  untracked `Step.Options` paths, and `b.build_root` -> `b.root` (type change, not
  just a rename).
- Custom build-runner overrides are removed; tooling uses the build-server protocol.

## LTO configuration

Configure LTO on the final compile artifact only when release benchmarking or
binary-size analysis justifies it (see [performance & profiling](performance_and_profiling.md)
for measurement and CLI flags):

```zig
const exe = b.addExecutable(.{
    .name = "app",
    .root_module = b.createModule(.{
        .root_source_file = b.path("src/main.zig"),
        .target = target,
        .optimize = optimize,
    }),
});
exe.lto = .thin;
```

Only expose `-Dlto=...` if the repository needs that option; verify LLVM/LLD and
target/object-format support, and keep a separate profiling build when shipping
flags strip needed debug info.

## Packages, `--pkg-dir`, and `--fork`

`build.zig.zon` owns dependency declarations (URL, commit/version, content hash,
fingerprint, path). Use `zig fetch --save` and inspect the resulting diff.

Zig 0.17 observes **`--pkg-dir [path]`** and **`ZIG_LOCAL_PKG_DIR`** in `zig fetch`
and `zig build`. A plain `zig fetch` populates the global cache (`p/`); `--save`
and builds also populate the local package directory. Inventory the actual
configured location rather than assuming `zig-pkg`. Package sources, local forks,
and edits are not disposable compiler output—keep ordinary package trees untracked
unless intentionally vendored, and protect them during cache cleanup (see
[cache & linting](cache_and_linting.md)).

Use `--fork [path]` / `--fork=[path]` when supported by the toolchain and workflow;
never substitute a cache directory for a fork. Dependency/fork changes invalidate
affected checks.

## C translation and interoperability

In Zig 0.17, `@cImport` is removed and `std.Build.Step.TranslateC` (`addTranslateC`)
is deprecated. For new C integrations, prefer the official
[translate-c package](https://codeberg.org/ziglang/translate-c): pin a compatible
tag/revision and hash in `build.zig.zon`, configure `Translator.init`, and import
its generated `mod`.

Match target, C flags, includes, and libc/system libraries. Keep translated
declarations behind a thin wrapper that converts pointers, lengths, status/errno,
and ownership once (see [boundaries & layout](boundaries_and_layout.md)). Never
hand-edit generated translations; preserve a clear regeneration owner. A compiler
upgrade does not authorize unrelated dependency upgrades.

## Repository closure

When adding, renaming, moving, or retiring `.zig`/`.zon` sources, generated files,
compile-fail fixtures, examples, or goldens, verify every build/CI/generator owner
actually covers the change:

1. Check the **actual change scope**: for a clean branch or PR review, inspect
   `git diff --name-status <base>..<head>` (not an empty working tree or assumed
   `HEAD~1`); for local edits, inspect staged, unstaged, and untracked files.
2. Inspect `build.zig` (root modules, `addTest` steps, dynamic directory walkers),
   `build.zig.zon`, CI workflows, test harnesses, manifest/registry files, and
   code generators directly with `rg` / file reads.
3. Distinguish dynamic discovery (e.g., globbing `tests/`) from hardcoded file
   lists; verify via actual execution of the owning build/test/aggregate step
   rather than assuming a text mention proves inclusion.
