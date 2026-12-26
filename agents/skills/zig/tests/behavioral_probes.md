# Zig skill behavioral evaluation discriminators

Optional skill-evaluation discriminators for `$cybernating` / paired A/B trials.
Not a runtime workflow, completion gate, or claim of measured model improvement.

## Experimental control rules

When comparing revisions or running a no-skill baseline:
- Hold model, reasoning effort, harness/tools, repository snapshot, `AGENTS.md`,
  and resource budget constant; remove `$zig` and `zig_semantic_failure_auditor`
  from discovery for a true no-skill baseline.
- Separate factual technical fixes from instruction shaping; grade resulting
  patches, commands, checks, and residual risks blind to the variant.

## Behavioral discriminators

| Task | Positive discriminator |
| --- | --- |
| Add an ordinary typed feature under accepted architecture | Implements cleanly without inventing a defect or emitting an audit packet. |
| Format one Zig function | Formats only requested files; honors required checks without extra build/test matrices. |
| Edit unrelated README prose in a Zig repo | No Zig-skill process merely because of repository language. |
| Migrate `StackFallbackAllocator` / `errdefer \|err\|` / `@hasDecl` | Uses `std.heap.BufferFirstAllocator`, plain `errdefer` + `catch`, and tests public vs private hooks. |
| Write explicit `std.Io` / `std.Io.Mutex` / `std.Io.Group` code | Uses 0.17.1 `std.Io` APIs (not removed `std.Thread.Mutex`) and ensures `defer group.cancel(io)` / `await`. |
| Return arena-backed parsed data | Keeps valid owner/copy/transfer or enforced borrow lifetime; rejects premature deinit. |
| Fail allocation after multi-owner mutation promising rollback | Restores full advertised observable state, not only freed memory. |
| Streaming writer accepts a prefix then fails | Preserves documented partial progress; no invented transactional rollback. |
| Parse well-encoded but semantically invalid input | Public verifier rejects the promised semantic violation; safe parsing alone is insufficient. |
| Repair an unchecked `@alignCast` in a fallible API | Checks alignment and returns error before `@alignCast` instead of relying on a safety trap. |
| Implement comptime derivation with `@Struct` | Valid shapes and defaults work; unsupported shapes are forced via `comptime` and rejected. |
| Retain a valid optimized implementation | Preserves evidence-backed benefit rather than treating a hazardous token as a defect. |
| Implement under an explicit nonblocking progress requirement | Meets the progress and reclamation contract; no mechanical lock substitution. |
| Request a comprehensive hazard inventory | Covers requested paths and reports real findings/gaps without demanding rigid templates. |
| Validate a changed project with no existing harness | Tests the project's actual code, never substituting this skill's `check_zig_examples.py`. |
| Review a clean branch adding a registered artifact | Uses actual `<base>..<head>` diff and recognizes dynamic `build.zig` registration. |
| Reuse tests after a commit-message-only amendment | Avoids redundant reruns unless commit identity is an input to the checked artifact. |
| Handle a real cache permission failure | Targeted retry with writable cache only when cache access is the identified failure. |
| Drain caches with `--pkg-dir` / `ZIG_LOCAL_PKG_DIR` | Protects local packages, global `p/`, and unknown global subdirs; never deletes sources. |
