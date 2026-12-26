---
name: tune
description: >-
  Create or directly edit agent skill packages, or profile and optimize
  measured software performance (latency, throughput, memory, allocations,
  I/O, build/tool bottlenecks). Use for "create a skill", "update or fix the
  skill", specified package/frontmatter edits, "optimize this code", profiling,
  p95/p99 latency, or deterministic tool/harness bottlenecks. Read-only on
  inspect/audit requests; apply edits only when authorized. Route eval failure
  attribution and iterative prompt, skill, or agent eval optimization to
  cybernating. Skip ordinary feature work.
---

# Tune

**Profile the real mechanism; make the weakest valid change that earns its keep.**

`$tune` owns two distinct jobs—**deterministic software performance** and
**skill-package authoring**—kept strictly isolated after target selection.
Eval failure attribution and iterative prompt, skill, or agent eval campaigns
belong to [`$cybernating`](../cybernating/SKILL.md).

## Select the target first

Choose the branch before loading any deeper guide. Never impose skill-authoring
prerequisites on code optimization or performance benchmarks on skill edits.

| Target | Load only | Skip |
|---|---|---|
| **Software performance** (app, library, service, CLI, build, runtime, or deterministic tool/harness code) | [performance.md](performance.md) and [software-performance.md](references/software-performance.md) | Skill discovery, `authoring.md`, `openai.yaml`, Seq/Ledger skill history |
| **Skill package** (create a new skill, apply a specified edit, improve progressive disclosure/reasoning, or run a bounded Seq decision-history check) | [authoring.md](authoring.md) (plus [tuning-evidence.md](references/tuning-evidence.md) only for historical Seq inspection) | `performance.md`, profiling tools, software benchmarks |
| **Eval attribution or iterative prompt/skill/agent eval optimization** (accuracy, regressions, prompt caching, orchestration, review economy) | Hand off to [`$cybernating`](../cybernating/SKILL.md) ([evaluation.md](../cybernating/references/evaluation.md), [source-investigation.md](../cybernating/references/source-investigation.md), [review-economy.md](../cybernating/references/review-economy.md)) | Do not run a parallel eval optimizer in Tune |

For a mixed target (e.g., an agent slowed by a deterministic tool), profile the
deterministic code via `performance.md`, apply `authoring.md` only if a skill
package changes, and hand agent-level eval comparisons to `$cybernating` under
one shared objective.

## Public modes

Choose intent independently of target and authority:

- `create` — author a new skill package when no existing owner covers the intent.
- `edit` — apply a specified skill change, known defect fix, or specified code
  optimization (code optimizations still require baseline and oracle checks).
- `tune` — profile and optimize measured software performance, or run a bounded
  Seq skill decision-history check (route eval score/prompt campaigns to `$cybernating`).

`inspect`, `apply`, target kind, regression, and publication state are not modes.

## Authority gates

### Mutation and disposable observation

- **`inspect` (read-only):** selected for analyze, audit, review, inspect,
  *"what should change?"*, proposal-only, or any explicit no-edit request.
  Forbids changes to protected targets (source, index, git history, persistent
  config, canonical custody, unrelated files).
- **Disposable observation:** separate from `apply`. Only when authorized by the
  user or enclosing workflow, targeted tests, profiles, or scratch fixtures may
  write strictly outside the protected target using inspected local commands and
  existing tools/budgets. Automatic caches, logs, and fixtures count as writes:
  redirect/disable them or do not run. Explicit no-file/no-write limits forbid
  even scratch outputs.
- **`apply`:** selected for create, edit, fix, update, patch, or optimize when
  target and objective are clear and no edit prohibition applies. Preserve
  unrelated and concurrent work; never install tools, run production load,
  incur paid API spend, or export private data without separate authority.

### Publication

Local mutation authorizes neither commits nor remote effects:
- `commit` requires explicit commit/save/ship/PR intent (one experiment need not
  be one commit; never rewrite shared history);
- `push` and `PR` require explicit publication intent (use [`$ship`](../ship/SKILL.md)
  for PR publication).

## Evidence, stops, and reporting

Run the strongest authorized observation on the actual changed artifact; missing
tooling permits bounded diagnosis and an exact reproduction command, never
fabricated measurements or unverified speedup claims. A text edit proves changed
text, not activation or model outcomes; a microbenchmark or fewer tokens/calls
does not establish an end-to-end win.

Stop when the objective is met, no worthwhile supported candidate remains, the
authorized budget is exhausted, or a concrete blocker prevents the next legal
step. Distinguish `no-change`, `inconclusive`, and `blocked`; never claim global
optimality or credit rejected experiments.

Report concisely, omitting empty or inapplicable fields:

```text
Tuned:
- Target, mode, and authority:
- Expected delta and protected behavior:
- Evidence and limits:
- Selected intervention and files changed:
- Validation and before/after observations (variability, tradeoffs):
- Rejected attempts, stopping reason, and remaining uncertainty:
- Publication:
```

For validation of Tune itself, see [tune probes](evals/tune-probes.md). Keep
expected answers out of the tested agent's assignment.
