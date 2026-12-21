# Write Workflow

## Write Workflow

Enter only after [destination selection and Capture Gate](SKILL.md#decision-before-retention)
justify canonical retention. A useful fix or a request to remember does not by
itself require a new learning row. Preserve an experiment when its conditions,
comparison, or result still inform future decisions; link adequate existing
artifacts rather than copying their contents into another record.

1. Resolve the intended personal store through [store guidance](store.md),
   including `$ledger`'s first-use owner preparation. Reuse its returned selector.
2. Gather exact evidence, immutable artifact identity where relevant, and changed
   paths. Use stable `repository_id` in `context.repo`, retaining actual branch
   provenance separately (`not-applicable` for non-Git evidence). Use stable,
   sorted project-relative paths, not temporary checkout paths. Distinguish
   observed results from explanations and transferable claims.
3. Distill objective, inflection, proof, and a bounded rule using the
   [claim discipline](#bounded-claims) below.
4. Inspect a relevant prior record when deciding whether this is a duplicate or
   correction. Same wording with different applicability can be a distinct rule;
   another timestamp, branch name, or repeated proof run is not novelty.
5. Author `learning.json` as one `submission.record` packet, then append:

   ```bash
   ledger transact \
     --definition "$learnings_definition" \
     --operation capture \
     --store-root "<context.store_root>" --store-id "<context.store_id>" \
     --input submission=learning.json \
     --format json
   ```

6. Retain the native transaction outcome and returned learning ID. Native
   compare-and-append owns validation, binding, and concurrent-write safety; do
   not surround a successful transaction with repeated doctor or precommit
   readback. Use a focused `record` projection for an uncertain result, a changed
   consumer, or requested proof. Native failure remains a failure; do not
   change selectors or reinterpret invalid rows to make an append pass.

Use the [disposition invariant](SKILL.md#disposition-invariant) as the internal proof line.

## Bounded claims

Use existing record fields; do not add a parallel schema or evidence store:

- `learning`: the conditional claim and the observation it preserves. State an
  inferred mechanism as an inference, not an observed fact.
- `application`: prerequisites, current artifact facts to inspect, and when not
  to apply the rule. Identify an owning construction or check when it now carries
  the result, including its domain and any residual reminder still needed.
  An untested boundary is not a proved failure.
- `evidence`: inspectable source/artifact references, the actual check/result,
  executed boundary challenges, and material uncertainty or untested scope.
  Keep proposed checks distinct from executed evidence.

A faster parse benchmark supports reuse for the tested immutable configuration,
not "cache all configuration." Application must address semantic inputs in the
cache key and mutation/invalidation before wider reuse. Keep the supporting case
when narrowing a rule after a counterexample.

Capture a useful scoped observation without demanding an adversarial run for
every row.

## Technical generalization

Before generalizing a technical procedure, operating default, or failure shield,
verify that evidence supports its intended scope. Neither `codify_now`, repeated
success on one fixture, nor a request to remember establishes broader applicability.

Identify the most plausible false application within the proposed scope. Use
existing inspectable evidence or, when needed and authorized, a discriminating
boundary check proportionate to breadth and consequence. Confirm the case
exercises the rule, its oracle follows an independent requirement, and any
failure concerns the rule rather than an invalid fixture, unrelated defect, or
environment failure. A suspected counterexample is not an executed result;
passing tests do not prove unrestricted generality.

When refining a rule from a counterexample, preserve and recheck the original
supporting case, replay the challenge, and check a distinct relevant boundary
before claiming generalization. Reuse adequate tests or proofs; do not require
fixed rounds, a challenger agent, or new experiments for every rule.
If execution is unavailable/unauthorized, narrow to supported guidance or defer
elevation rather than inventing validation. Preserve valid narrow observations and
independent object-level delivery.

For variable model/workflow outcomes, a failed run followed by a successful run
does not establish causality. Use matched/repeated comparisons for consequential
causal claims; otherwise retain uncertainty. For deterministic properties,
prefer direct checks or proofs of the condition.

User preferences and requirements derive authority from their source; do not
subject them to technical falsification. A narrow observation can be useful
without becoming universal. If validation narrows/replaces a canonical claim,
use canonical supersession. Never edit a projection to change the rule.
Stop when the evidence supports the proposed scope or you have narrowed or
deferred the claim.

## Refinement instead of accumulation

If evidence changes a claim or application boundary, append the corrected bounded
learning with `supersedes_id` when replacing an earlier row; use `related_ids`
for relevant non-replacements. Preserve supporting evidence and revision reasons.
Leave unrelated rules alone. Never edit old events or compiled memory.

A repair in the current artifact need not make the historical observation false.
Retain evidence that still informs older versions, comparisons, or unexplored
conditions. If a reminder has become redundant, avoid inventing a contradictory
canonical claim. A compact locator to the owning construction may remain useful.

No change is valid. Do not append a warning beside a rule needing correction,
manufacture paraphrases to count reuses, or bypass idempotency to add another
passing run to an unchanged claim. New capture fingerprints cover status,
normalized learning text, application, stable project identity, and scoped paths.
Capture time, branch, session/source metadata, and evidence bytes do not create
novelty. A substantive correction belongs in a bounded claim/application with
`supersedes_id`, preserving its evidence. Historical IDs and fingerprints remain
unchanged; compare old records by their full claim and scope, not hash equality.
A failed learning does not automatically warrant an operational exclusion:
Negative Ledger must satisfy its own activation and capture gates.
