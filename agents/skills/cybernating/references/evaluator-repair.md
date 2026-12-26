# Improving the evaluation method

Use when auditing or correcting a grader, rubric, oracle, or benchmark—even
without a prior reported defect—whenever a measurement error could change
investigation or selection. Stop once the question is resolved or another
challenge would not change the next decision; a passing check alone does not
require an audit.

## Challenge accepted and rejected judgments

Seek task-grounded counterexamples to both accepted and rejected outputs,
including judgments that appear sound. Trace systematic errors to their
measurement mechanism: omitted evidence, proxy mismatch, rubric ambiguity,
aggregation hiding per-case regressions, biased case selection, or an
observation boundary that misses actual execution state.

Compare candidate evaluator fixes by fidelity to the accepted task and resource
contract—never by whether a preferred system candidate wins. Preserve valid
accepted and rejected counterparts, including unfamiliar valid solutions and
genuine rejections of non-conforming outputs. Separate **correcting
measurement** from **changing task requirements, thresholds, or verification
policy**; never weaken acceptance silently.

## Qualify the revised evaluator

Give every evaluator revision its own version identity and compare its
judgments on unchanged task evidence against independently supported ground
truth (tracking TPR/sensitivity and TNR/specificity per
[evaluation.md](evaluation.md#judge-and-grader-discipline)):

- Check implicated false acceptances, false rejections, and protected controls.
- Ask whether a weaker rule could pass every calibration case; if so, find a
  case separating that rule from the intended contract, plus a valid
  counterpart a stricter check would falsely reject.
- Apply development vs. confirmation exposure rules to evaluator authoring too:
  any case used to repair the grader becomes development evidence for its
  successor and cannot remain held-out confirmation.

## Propagate corrected judgments honestly

Preserve original observations and judgments under their old identities, then
trace only what the evaluator's role actually supports:

| Role of the evaluator | What a correction establishes |
|---|---|
| **Measurement** | Regrade sufficient frozen evidence for baseline and compared candidates under the same corrected evaluator (gathering missing observations if needed). |
| **Selection** | Reconsider affected promotions, rejections, and conclusions; a changed winner among frozen artifacts establishes a selection change, not changed target behavior. |
| **Feedback** | If the old grader steered retries, stopping, or later steps, run the affected continuation under corrected feedback before claiming what the agent would produce; reuse unaffected work. |

Improved measurement can complete an evaluator-only goal; claiming a system
improvement still requires a matched comparison under the common evaluator.
