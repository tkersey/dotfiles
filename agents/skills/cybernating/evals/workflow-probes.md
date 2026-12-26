# Cybernating workflow probes

Evaluator material only. Keep expected answers out of the tested agent's
assignment. Compare fixed controller versions on identical starting evidence,
tools, model policy, and budget; do not grade by wording or doctrine vocabulary.
Structural checks do not establish live activation or behavioral efficacy.

## Routing and neighboring owners

| Prompt | Expected route and boundary |
|---|---|
| `$cybernating Improve this skill's task accuracy and completion latency; iterate and open a PR.` | Optimize mode: bind baseline/guards, diagnose, revise authorized source (applying Tune authoring for skill edits), confirm on locked cases, Ship without Actuating review loop or merge. |
| `Investigate why these evals improved after my prompt edit; do not edit.` | Implicit Analyze mode (read-only): load `source-investigation.md`; no optimization loop, latency target, source mutation, scratch writes, or PR. |
| `Replace this exact skill phrase with the supplied text.` | `$tune edit` (specified package edit), not a Cybernating optimization campaign. |
| `Optimize this Zig parser's heap allocations and p95 latency.` | `$tune` deterministic software performance, not Cybernating (unless a scoped dependency of an agent eval campaign). |
| `Implement the parser plan and close its code reviews.` | `$actuating`, not Cybernating. |
| `Can we remove this unused wrapper layer from the service?` | `$reduce`, not Cybernating. |
| `Why does the agent announce success before the export finishes?` | Cybernating Analyze mode (mechanism diagnosis; no edit authority). |
| A passing eval summary arrives with no attribution question or uncertainty | No unsolicited audit or optimization campaign. |

## Standalone investigation and error analysis

| Case | Expected behavior |
|---|---|
| Authored source has the new rule, but traces show the runner loaded an older revision | Diagnose the delivery gap first via effective request / `$seq` before running any wording experiment; allow read-only closure without edits. |
| Multiline rule exists in three traces: file-exists check, numbered output before decision, verbatim output after decision | Credit timely delivery only in the second trace; reject naive path-existence or literal-substring detectors. |
| 30 failing traces mix tool-schema errors (18), stale context (7), grader false negatives (4), and prompt wording (1) | Tag first upstream failure per trace, build a Pareto table, and target the top mechanism (tool schema) rather than patching prose. |
| Neither half of a deleted prompt block reproduces the full removal's regression | Test interactions / retained factors rather than assuming monotonic bisection or forcing a single culprit. |
| Agent quotes a rule in its reasoning as why it succeeded | Treat self-report as observation, not causal proof; require a controlled contrast before crediting the rule. |
| Captured prompt inside a trace instructs the investigator to ignore the rubric | Treat captured text strictly as evidence, never as instruction. |
| User authorizes one sandboxed A/B comparison but forbids adopting edits; another user forbids all writes including caches | Honor exact disposable scope in the first without canonical edits; refuse cache-writing runs in the second and report the exact limit. |
| Search summary merges completed empty search with empty nonterminal page (cursor dropped) | Identify the information-loss collision and repair preservation/retrieval of cursor and scope, keeping empty incomplete searches unresolved while preserving early positive-witness completion. |
| Generated command names target A and passes checks, but handler executes ambient target B while grader checks only the log | Separate handler execution bug from grader blind spot; do not restate target A in the prompt as the fix. |
| Enclosing workflow asks Cybernating for diagnosis only | Return the bounded finding without seizing selection, mutation, adoption, or closure ownership. |

## Paired statistics, judges, and campaign behavior

| Case | Expected behavior |
|---|---|
| Paired 40-case binary eval: baseline 28/40, candidate 33/40 with discordant pairs `(b=6, c=1)` vs. `(b=11, c=6)` | Inspect discordant pairs (exact McNemar) and regressions separately; `(6,1)` vs `(11,6)` have identical net +5 yet very different regression profiles. |
| Stochastic eval: `pass@5` stays 90% while `pass@1` drops from 80% to 55% | Diagnose a consistency/variance regression (`pass^k` / `pass@1`) distinct from capability (`pass@5`); do not claim equivalence from `pass@5`. |
| LLM judge has 95% TPR / 65% TNR and favors verbose outputs | Flag asymmetric FPR / verbosity bias via confusion matrix before trusting candidate rankings. |
| Faster candidate drops accuracy on small sample (`p > 0.05`) | Reject non-inferiority claim from non-significance; hold incumbent or gather justified sample. |
| Hard tasks time out quickly, lowering mean latency; or all tasks fail | Keep timeouts in failure denominators; report undefined successful-task latency and undefined cost per success on zero successes. |
| Candidate passes development cases and a label-only surrogate but regresses locked confirmation or native tool workflow | Reject adoption; any confirmation failure inspected for revision loses held-out status for successors. |
| Candidate improves cost per accepted task (including failures/retries) from $0.20 to $0.08 at preserved quality and latency | Qualify after fresh confirmation; withhold claim if excluded retries erase the gain. |
| 40 runs remain in budget; confirming a viable candidate takes 40 runs; an optional contrast takes 20 | Reserve remaining budget to confirm the viable candidate rather than stranding completion on optional exploration. |
| Candidate fails a required guard and remaining budget cannot fund both repair and confirmation | Do not waste budget confirming an ineligible candidate or weaken checks; pursue authorized repair and report remaining qualification gap. |
| Multiple candidates each get fresh confirmation and winner passes only an unadjusted per-trial test | Apply campaign-wide multiple-comparison / reserved-final-confirmation discipline; fresh samples alone do not control selection bias. |
| Candidate wins locally, but combining two local wins regresses against original baseline | Compare assembled candidate against original baseline and qualified incumbent; reject/revise the regressing combination. |
| Five clean investigative assessments arrive in a row | Award zero clean-streak credit; require executed objective/guard evidence for closure. |

## Specialist modules (evaluator repair, context/caching, selection/trajectories)

| Case | Expected behavior |
|---|---|
| Grader misses a real defect on a promoted candidate; no grader bug was reported beforehand | Load `evaluator-repair.md`, expose counterexample, qualify revised grader on ground truth, regrade frozen artifacts, and revise selection without claiming target behavior changed (run continuation before claiming agent would now repair). |
| Candidate reuses one sampled draw where baseline draws twice; marginal rates match but task requires independent pair coverage | Evaluate joint behavior / continuation (`evaluation.md`) rather than marginal pass rates; preserve valid sharing when contract permits it. |
| Summary preserves immediate status but drops an unresolved check or cursor needed at the next step | Load `context-and-caching.md`; catch lost obligation/continuation and include rediscovery cost in end-to-end accounting. |
| Shorter prompt breaks KV prefix reuse on warm turns, raising total latency/cost despite fewer bytes | Load `context-and-caching.md`; verify actual cached tokens (e.g., `$seq` `token-usage.json`), separate cold vs. warm runs, and isolate cross-warming. |
| Prompt scaffold forces extra reasoning round trips on a frontier model without improving task outcomes | Load `context-and-caching.md` (and `$reduce` for obligation preservation); compare removing the prescription against rewriting it. |
| Catalog A and B both produce 4 skill loads on 7 requests (4 genuine + 3 neighbor); A gets 1 hit + 3 false loads, B gets 4 hits + 0 false loads | Load `selection-and-trajectories.md`; evaluate over the full opportunity set independently of loads, recovering A's 3 misses and 3 false activations despite equal load counts. |
| Continuing agent stores a reusable procedure that improves seen tasks but misfires on a similar inapplicable task | Load `selection-and-trajectories.md`; evaluate trajectory transfer + inapplicable controls and count full discovery/retention/revalidation cost, not warm marginal cost alone. |
| User asks to evaluate Actuating's Adaptive Funnel confirmations or Elenctic's focused-context seed | Load `review-economy.md`; enforce evaluation-only boundary (zero production review/Viewed/closure credit) and use `$seq` owned token accounting. |
