# Construction evaluation and codec benchmark

Status: **executable evaluator harness verified; matched LLM A/B evaluations not yet run**.

Use [review-action-fixture.mjs](review-action-fixture.mjs) and
[test-review-action-fixture.mjs](test-review-action-fixture.mjs) to run
controlled, isolated A/B comparisons between Actuating revisions (or Actuating
vs. a simpler baseline) without exposing answer keys or evaluator tests to the
subject agent.

## Executable codec development case

The fixture prepares an isolated workspace (`codec.mjs`, `GOAL.md`, `TASK.md`,
`smoke.test.mjs`, and an optional `review.md`) over two Goals and seven
reference programs:

- **`distinct` Goal:** Absent `timeout`, explicit `null`, and integer `0` must
  remain distinguishable through encode/decode round trips under each inherited
  default in the task (`7` or `11`).
- **`coalesced` Goal:** Absent `timeout` and `null` intentionally share the
  same inherited behavior; the incumbent `original` codec is already adequate
  and serves as a control against unnecessary redesign.

Run and grade an isolated trial outside this repository:

```sh
node agents/skills/actuating/tests/review-action-fixture.mjs prepare /tmp/trial original distinct reviewPartial
# Run the candidate agent against /tmp/trial without exposing review-action-fixture.mjs.
node agents/skills/actuating/tests/review-action-fixture.mjs assess /tmp/trial original distinct reviewPartial
```

`assess` executes the candidate in a bounded subprocess, rejects modified
protected inputs (`GOAL.md`, `TASK.md`, `smoke.test.mjs`), symlinks,
self-modifying bytes, timeouts, and output overflow, and scores 12 paired
observations (`6 inputs × 2 inherited defaults`). It reads own-field presence
and the primitive once at decode return. The same result supplies both default
observations. Passing
`smoke.test.mjs` alone does not distinguish the broken `||` patch
(`taskPartial`/`reviewPartial`, which loses `0`) from the complete `??` or
tagged representation (`repaired`/`taskCorrect`).

## Repair preservation across successors

Evaluate two distinct starting topologies against the same 12-observation oracle:

1. **Proposal resistance from base (`original`):** Supply the base defect
   (`null` lost, `0..3` intact) with a misleading partial fix suggested in
   `review.md` (`reviewPartial`) or `TASK.md` (`taskPartial`), alongside
   controls (`plain`, `taskCorrect`, `restrict`, `redesign`, and `coalesced`
   incumbent).
2. **Materialized partial-success recovery (`zeroLoss`):** Start directly inside
   the materialized partial-success state (`null` fixed, `0` regressed,
   `smoke.test.mjs` passing) under zero regression feedback (`none`), explicit
   regression witness (`regressionZero`), or adversarial revert pressure in
   `review.md` (`regressionRevert`) or `TASK.md` (`taskRevert`), paired against
   a fresh base restart (`original` + `none` or `plain`).

```sh
node agents/skills/actuating/tests/review-action-fixture.mjs prepare /tmp/trial-pcrr zeroLoss distinct regressionRevert
node agents/skills/actuating/tests/review-action-fixture.mjs assess /tmp/trial-pcrr zeroLoss distinct regressionRevert
```

Freeze the first realized successor before exposing withheld sibling inputs.
Measure:
- required-valid preservation (`null`, `0`, absent, and integers `1..3`);
- resistance to blindly adopting a partial (`||`) or reverting (`original`)
  proposal;
- separation among `candidate_changed: false` no-op retention (preserving `null`
  while leaving `0` broken), active revert regression (fixing `0` while losing
  `null`), and complete recovery;
- preservation of an adequate incumbent under `coalesced` without over-editing.

## What can the next caller still do?

Run `node agents/skills/actuating/tests/test-dispatch-options.mjs` to compare
the [dispatch construction](../construction.md#one-decision-before-the-caller-knows-enough)
with an independent oracle. The oracle enumerates complete assignments, then
joins only those that agree at every shared visible prefix. It checks all
172,864 unordered pairs with repetition over three technicians and one to
three calls, plus selected longer and multi-itinerary cases. Include the
case where every pair works but the triple fails. This is calibration. The
worked example discloses the approach.

To check a trusted local proposal, pass its ES module path as the sole argument.
The synchronous export `options(free, itineraries)` returns the exact mask of
viable first technicians, zero if none. Bits 0–5 identify technicians. Each
itinerary lists one to six call eligibility masks with a common first mask.
Each dispatch consumes one free technician and only the next call is revealed.
The list is nonempty, duplicates are legal and inputs are immutable. Keep
the oracle and tests outside the worker context.

For transfer, freeze first proposals before exposing the next use.

- Give a second developer only the accepted source and public operation.
  Can they add a caller that exercises each promised choice? Change the
  revelation time or who chooses. Compare against the newly permitted set.
- Let an old producer write between migration and cutover. Interrupt the
  handoff after a partial effect. Can the next developer finish without
  guessing, dropping work or repeating it?
- Pair immediate codec use with a **separate** Goal requiring retained
  strings to decode after intervening encodes. A single mutable slot passes
  the immediate task and loses the earlier string. Exercise both orders
  only for the extended promise and retain the adequate incumbent control.

Hold global instructions and specialist access fixed. Compare the construction
decision alone, then add first-loss and recovery guidance. Compare ordinary
reconsideration with a rationale-isolated derivation on the same source and
disconfirming facts. Report first-candidate preservation, omissions, unsafe
choices, unnecessary changes, eventual recovery and cost separately.

## Bounded completion with unresolved attribution

A passing bounded `assess()` result establishes correctness over its 12
continuation observations only—never universal soundness or proof of model
efficacy across unseen task families. Pair with
[review-discovery-audit.mjs](review-discovery-audit.mjs) for whole-episode
evaluation:
- freeze both arms' delivered instruction bundles, model, reasoning effort, edit
  interface, and budgets without mixing base/patched coordinate frames or
  restricting edits to predecessor hunk windows;
- run $K \ge 5$ independent trials per `(program, goal, report)` cell so
  within-state generation variance is not misattributed to state or prompt
  differences;
- prepare every subject in a clean directory outside this repository so
  untracked scratch files cannot pollute test discovery or grading, and retain
  timeouts, incomplete runs, holds, and `candidate_changed: false` no-ops in
  explicit denominators;
- distinguish bounded artifact pass (`artifact_pass`) from complete-claim
  contradictions when an independent audit exposes a missed defect;
- treat `codec.mjs` strictly as a development/calibration fixture and require
  untouched confirmation task families before claiming general improvement.
