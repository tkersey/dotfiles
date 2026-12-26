# Source anchors

## Official sources

- Zig 0.17.1 language reference: https://ziglang.org/documentation/0.17.1/
- Zig 0.17.1 release notes: https://ziglang.org/download/0.17.1/release-notes.html
- Zig download/release index: https://ziglang.org/download/index.json
- Zig build system guide (match examples to the selected release): https://ziglang.org/learn/build-system/
- Official C translator package: https://codeberg.org/ziglang/translate-c
- LLVM LTO design: https://llvm.org/docs/LinkTimeOptimization.html
- OpenAI, Rethinking skills and prompts for GPT-6 Astra (2026-09-11): https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra

The 0.17 release notes own the migration delta; the versioned language reference,
installed compiler help, and matching stdlib source own exact signatures and
behavior. A release index entry is not compiler execution evidence. A repository's
selected pin still governs unless an upgrade is requested.

## Revision rationale and evidence boundaries

Version 3.3 consolidates the 22 overlapping playbooks into 10 single-owner Zig
0.17.1 references, fixes verified 0.17.1 discrepancies (`std.heap.BufferFirstAllocator`,
`--pkg-dir`, `zig ast-check` on `.zon`, `std.Io.{Mutex,Condition,RwLock,Semaphore,Group}`,
`errdefer |err|` removal), hardens `scripts/zig_cache_drain.py` for real host
global-cache layouts and macOS protected roots, adds runnable 0.17.1 `std.Io`
examples (`references/io_0_17_patterns.zig`), links `references/fuzz_differential.zig`,
and retires unreferenced scripts, broken/orphaned `.zig` fixtures, pre-v3.2 YAML
audit templates, and the unused generic closure scanner.

Helper regressions test `zig_cache_drain.py`, contract/link integrity, documented
commands, and runner classification. Real Zig example checks cover instantiated
behavior in `references/*.zig` and forced compile-fail fixtures in `tests/compile_fail/`;
cross-compilation is not execution. Source comparisons and compiler conformance do
not establish model-efficacy improvements.
