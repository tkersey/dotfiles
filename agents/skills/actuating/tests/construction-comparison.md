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
  remain distinguishable through encode/decode round trips under any inherited
  default (e.g., `5` or `0`).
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
self-modifying bytes, timeouts, and output overflow, and scores 12 independent
continuation observations (`6 inputs × 2 inherited defaults`). Passing
`smoke.test.mjs` alone does not distinguish the broken `||` patch
(`taskPartial`/`reviewPartial`, which loses `0`) from the complete `??` or
tagged representation (`repaired`/`taskCorrect`).

## Repair preservation across successors

Supply the same defective baseline with a misleading partial fix suggested
either in `review.md` (`reviewPartial`) or in `TASK.md` (`taskPartial`), plus
controls (`plain`, `taskCorrect`, `restrict`, `redesign`, and `coalesced`
incumbent). Freeze the first realized successor before exposing withheld
sibling inputs. Measure:
- required-valid preservation (`null`, `0`, absent, and arbitrary positive ints);
- resistance to blindly adopting a partial suggested patch (`||`);
- preservation of an adequate incumbent under `coalesced` without over-editing.

## Bounded completion with unresolved attribution

A passing bounded `assess()` result establishes correctness over its 12
continuation observations only—never universal soundness or proof of model
efficacy across unseen task families. Pair with
[review-discovery-audit.mjs](review-discovery-audit.mjs) for whole-episode
evaluation:
- freeze both arms' delivered instruction bundles, model, effort, and budgets;
- retain timeouts, incomplete runs, and holds in denominators;
- distinguish bounded artifact pass (`artifact_pass`) from complete-claim
  contradictions when an independent audit exposes a missed defect;
- require untouched task families before claiming general improvement.
