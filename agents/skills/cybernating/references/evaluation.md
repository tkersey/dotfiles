# Evaluation discipline

Use for authorized behavioral comparisons, timing or cost claims, and
confirmation under [the selected route](../SKILL.md#select-intent-before-the-workflow).
Reuse the task's native runner and records. Load specialist guides only when
implicated: [evaluator-repair.md](evaluator-repair.md),
[context-and-caching.md](context-and-caching.md),
[selection-and-trajectories.md](selection-and-trajectories.md), or
[review-economy.md](review-economy.md).

## Freeze the comparison contract

Before running a comparison, record in the existing work context: the deciding
question, declared intervention, baseline/incumbent, protected outcomes,
important case strata, evaluator version, sampling/decision policy, and next
action. Bind every claim to the tested corpus or intended deployment
distribution; keep diagnostic weighting and repeated attempts distinct from
independent task coverage.

A comparator includes exact source revisions, effective delivered request
(verify delivery via [source-investigation.md](source-investigation.md); a
matching Git SHA alone is insufficient if loaded references or generated text
changed), model and reasoning settings, tools/data/runtime state, task cases,
and runner commands. Hold everything fixed except the declared intervention,
without freezing downstream agent actions the intervention is meant to change.

Preserve exact diffs and all attempts, errors, exclusions, cancellations, and
interruptions. Never overwrite failed variants, pool changed configurations, or
retry until pass. Interleave or randomize trial order when provider drift,
machine contention, or cache cross-warming matters.

When a required outcome depends on the relationship across shared, cached,
batched, or repeated calls, evaluate the **joint behavior** or downstream
continuation—matching marginal success rates does not establish joint
correctness.

## Paired statistics and stochastic reliability

Prefer **paired designs** (evaluating baseline and candidate on the exact same
cases) and compute the minimal test supported by the data rather than relying
on headline averages or vague caveats:

- **Paired binary outcomes (same $N$ tasks):** Inspect the discordant pairs
  $(b, c)$ where $b$ = baseline-fail / candidate-pass and $c$ = baseline-pass /
  candidate-fail. Use an **exact McNemar (two-sided binomial) test** on $(b, c)$
  rather than comparing unpaired pass rates.
- **Paired continuous outcomes (latency, tokens, cost):** Compute per-task
  deltas $d_i = \text{candidate}_i - \text{baseline}_i$, report median and tail
  behavior (plus worst regressions), and use a **paired bootstrap CI or
  Wilcoxon signed-rank test** when sample size supports it. Do not assert
  stable p95/p99 from a handful of runs.
- **Capability vs. consistency (`pass@k` vs. `pass^k`):** For stochastic runs
  with $k$ independent attempts per task, separate **`pass@k`** (solved in at
  least one attempt—capability) from **`pass^k`** (solved in every attempt—
  reliability/consistency). Fixing variance and fixing capability require
  different interventions.
- **Null results and multiple looks:** A non-significant difference is not
  evidence of equivalence or non-inferiority. Across an optimization campaign,
  keep **development cases**, **regression controls**, and **locked
  confirmation cases** strictly separate; any confirmation case inspected to
  guide a revision becomes development evidence for its successor. Account for
  multiple candidate looks via one reserved final confirmation or a preselected
  sequential/multiple-comparison rule (e.g., Holm-Bonferroni on finalists).

## Judge and grader discipline

Prefer deterministic checks of required artifacts and state. When a model judge
is necessary:
- Freeze evaluator version and rubric per comparison (declare any rubric edit
  as a separate intervention); blind candidate labels and randomize order.
- **Calibrate with a confusion matrix** against human- or deterministically
  labeled ground truth: track **TPR (sensitivity)** and **TNR (specificity)**
  separately, and check whether false-positive rates shift with output length,
  formatting, or self-preference. A judge with asymmetric FPR/FNR can invert
  candidate rankings.
- Never let a candidate's self-description decide success. Distinguish
  measurement errors from target errors; use
  [evaluator-repair.md](evaluator-repair.md) when a grader defect could change
  selection.

## Joint accuracy, latency, and cost

Keep denominators and per-criterion outcomes explicit. Count failures and
timeouts rather than timing only easy successes; report successful-completion
latency alongside all-task latency and failure rate. Zero successes yield
undefined successful-task latency and undefined cost per success—never zero.

Measure the endpoint the user actually cares about (first token, final answer,
and completed task are distinct). Include model round trips, tools, retrieval,
retries, verification, subagents, and recovery on the **actual critical path**;
do not sum overlapping parallel spans as serial time. Tokens, call counts, and
prompt bytes explain timing but do not replace measured wall time. For local
harness runs, use [`$seq`](../../seq/SKILL.md) (`token-usage.json`,
`turn-metrics.json`) for owned token, cache, and timing accounting. Separate
investigation/experiment cost from candidate runtime cost.

Cost or speed wins require evidence of preserved quality under the accepted
contract; quality wins must respect resource bounds. Absent an accepted
tradeoff rule, preserve quality, latency, and hard guards—retain the qualified
incumbent and report non-dominated tradeoffs without inventing loss margins or
weights. Do not promote a fixed-corpus gate pass into a population
non-inferiority claim (or invent a population gate the task never required).

## Critical-path levers

| Observed bottleneck | Candidate lever | Guard / discriminator |
|---|---|---|
| Avoidable round trips or repeated work | Reuse verified results, deterministic checks, batch compatible tools | Coverage, freshness, semantics, recovery, full completion |
| Serial independent tool spans | Bounded concurrency or dependency restructuring | Side-effect independence, ordering, quotas, backpressure |
| Oversized context or retrieval | Better selection, indexing, incremental context, result shaping | Recall, provenance, hard-case success, invalidation |
| Repeated prompt prefill | Stable reusable prefixes and supported cache controls ([context-and-caching.md](context-and-caching.md#cache-aware-experiments)) | Measured cached tokens under realistic traffic; tenant isolation |
| Output generation dominates | Cut redundant prose/formatting or adjust permitted config | Required content and task quality; total vs. perceived latency |
| Retries or recovery dominate | Fix schemas, tool errors, stale state, brittle routing | Avoided failures and completion rate, not just fewer attempts |
| Subagent / orchestration overhead | Adjust granularity, drop redundant delegation or scaffolding ([context-and-caching.md](context-and-caching.md)) | Preserved parallel value and independent checks |
| Decision quality limits success | Clarify contracts, tools, evidence, or reasoning at the decision | Matched positive, near-miss, and characteristic failure cases |
| Adaptive routing / allocation shifts exposure | Trace pending effects and policy-dependent exposure via [feedback-dynamics.md](../../tune/references/feedback-dynamics.md) | Separate capability from allocation history and cache affinity |
| Deterministic tool or runtime code dominates | Profile and optimize natively via [software-performance.md](../../tune/references/software-performance.md) | Native correctness oracle and end-to-end task latency |

## Confirmation and continuation

Diagnostic deletion can silence a symptom by dropping a required behavior—it
informs attribution, never adoption. Test positive, negative, recovery, and
opposing-obligation cases implicated by the change.

Check every edit's premises against its actual predecessor, and compare the
assembled candidate against both the **original baseline** and the **qualified
incumbent** (beating a weak intermediate proves nothing). Freeze final source,
restore the native entry and task, and run all required package and native
checks. Label-only surrogates cannot qualify native tool workflows.

Record rejected/inconclusive attempts and why they failed; reopening a settled
contrast requires new evidence or a sharper discriminator. Budget limits or
unavailable runners yield partial/blocked status, never fabricated convergence.
No clean streak or count of investigator opinions proves optimality.
