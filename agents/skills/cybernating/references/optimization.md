# Optimization

Use only for an [authorized improvement request](../SKILL.md#select-intent-before-the-workflow).
Keep the **original baseline**, **qualified incumbent**, and **exploratory
candidates** distinct; an experiment can inform the next step without
displacing the incumbent. Apply [evaluation.md](evaluation.md) for all
comparisons, statistics, exposure rules, and confirmation.

## 1. Bind goal and unchanged baseline

Recover the target, accepted plan, required behavior, non-goals, authorized
paths, compatible consumers, model policy, and evaluation environment. Bind the
objective (unit and endpoint), protected outcomes, quality floors, resource
ceilings, accepted tradeoffs, and experiment budget in the existing work
context.

Measure a representative unchanged baseline covering successes, failures, and
near misses (reusing applicable observations). Freeze sampling, precision, and
decision criteria before inspecting candidate outcomes.

## 2. Explore without displacing the incumbent

Iterate while the accepted objective warrants further work—no arbitrary round
ceiling:

1. **Diagnose:** Run [source-investigation.md](source-investigation.md) to
   locate the top failure bucket or bottleneck. Reconcile interacting findings
   before selecting a repair; switch to [evaluator-repair.md](evaluator-repair.md)
   when grader errors could change selection.
2. **Choose the lever:** Compare remedies at the responsible owner (delivery
   fix, tool/schema repair, removing unnecessary scaffolding via `$reduce`,
   critical-path lever, or targeted wording change). Attribute bundled changes
   to the bundle until isolated.
3. **Realize safely:** Edit only authorized sources. Preserve required
   capabilities, discovery, links, and canonical verbatim skills (`$glaze`,
   `$metanoetic`). For skill packages, apply [Tune authoring](../../tune/authoring.md).
   Verify package/build/lint/test checks and confirm the delivered/loaded form.
4. **Compare frozen arms:** Freeze candidate and evaluator for a matched
   comparison ([evaluation.md](evaluation.md)). Never edit a running candidate
   in place. Isolate parallel trials against shared-cache or quota contention.
5. **Adjudicate:** Inspect gains, regressions, unchanged cases, resource cost,
   and rival explanations. Keep an exploratory intermediate that misses a guard
   isolated and ineligible for adoption even if it informs a successor. Retire
   dead lines of inquiry once further work cannot change the decision.

## 3. Confirm before adoption

Confirm the assembled candidate on the native task against the original
baseline and qualified incumbent, including protected successes, opposing
obligations, and locked confirmation cases. Require fresh confirmation, all
guards, and all required checks before promoting the incumbent.

Individual task timeouts count as task failures; an unfinished, stopped, or
timed-out qualification run remains incomplete—recover its status before
retrying. Discard only session-owned rejected edits and preserve concurrent
work.

## 4. Continue, close, or deliver

Carry goal, source identities, measurement conditions, exposure history,
accepted/rejected trials, remaining hypotheses, and required checks across
compaction and delegation in the existing task record (no separate store or
per-round report).

- Close a bounded task once its target and required checks pass.
- For open-ended optimization, re-baseline after adoption and inspect the next
  limiting mechanism until no justified experiment remains in scope and budget.
- Protect the budget required to confirm a viable candidate before spending it
  on optional exploration; never spend confirmation budget on an already
  ineligible candidate.
- Retaining an adequate incumbent is valid; report unmet targets, unresolved
  tradeoffs, or budget-blocked qualification honestly as incomplete.

For requested PR publication, invoke [Ship](../../ship/SKILL.md) directly with
exact base/head, validation, task state, and objective results (read back PR,
head, and assignment; never fabricate an Actuating handoff, launch automatic
reviews, or merge). Report the retained change or no-change decision,
before/after metrics with denominators and uncertainty, protected outcomes,
attribution limits, validation gaps, stopping reason, and delivery status.
