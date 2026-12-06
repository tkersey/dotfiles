---
name: review-fold
description: >-
  Triage review findings, failing tests, bug reports, and incidents: decide
  which are established, which still apply to the current code, which are
  duplicates of one underlying problem, and whether each reflects a requirement
  of the accepted goal or only a stricter wish, preference, or new requirement.
  Use when asked whether a review comment is valid or in scope, when a batch of
  PR findings or CI failures needs sorting before fixing, when a bug may be a
  recurrence, or to record or recall past counterexamples. Classifies only: the
  calling task decides fixes, and records are written only with its write
  authority.
---

# Review Fold

## Mission

Turn owner-issued falsification evidence and durable admitted witnesses into one
bounded current analytical fold:

```text
current owner evidence
+ accepted Goal
+ exact current Git head
+ projected counterexample corpus
+ optional current elimination-claim excerpt
-> facts, law authority, applicability, observational classes, blockers
-> accepted counterexample capture when authorized
-> no implementation mutation or architecture authority
```

`$review-fold` owns evidence classification, Goal-law relation, observational
quotienting, and semantic admission to the counterexample corpus. The enclosing
task's authorized decision-maker retains final family synthesis, post-elimination
revocation, construction selection, mutation, review credit, and closure. A direct
adjudication request returns the evidence and does not start an implementation
workflow.

Codex, host runtimes, tests, verifiers, incidents, migrations, and providers remain authoritative
for what they observed. The corpus preserves only the narrower semantic fact
that an exact witness was accepted as falsifying an accepted law under an exact
Goal and original subject.

## Input

```yaml
review_fold_input:
  goal:
  repository:
  base:
  current_head:
  corpus_write_authorized: true | false # enclosing task; omitted means false
  current_elimination_claim: null | {
    law:
    family:
    validity_horizon:
    reconsideration_falsifier:
    disposition: eliminated
    issued_head:
  }
  source_batches:
    - owner:
      exact_receipt_or_output:
      findings_or_failure:
      witness_subject:
        repository:
        git_head_or_build:
        schema_or_environment:
        input_state_or_trace:
  relevant_prior_owner_evidence: []
  projected_counterexamples: []
```

Native executor evidence uses the selected runtime's original artifacts — actual
invocation/thread/root-turn and original structured review output for Codex
(`owner: codex`), pinned session/readback and original review output for Claude
(`$cc`, `owner: claude`), or native subagent assignment/result attribution
(`owner: subagents`) — never a synthesized CAS receipt. A durable source reference
may use existing kind `other` with explicit runtime provenance, never fabricated
`cas` provenance. Historical CAS-derived evidence retains its exact original
receipt and attribution. Historical tests, incidents, and failures retain their
original subjects. Obtain the Review
Fold counterexample basis under Procedure step 1 before classification; do not
treat stored rows as currently applicable without re-evaluation.

Read [counterexample-corpus.md](references/counterexample-corpus.md) before the
first corpus projection or capture in a workflow.

## Effect authority

`corpus_write_authorized` controls new semantic captures only and must follow the
enclosing task's actual effect scope;
review pressure and corpus ownership cannot grant it. An enclosing analysis
route supplies false when it does not authorize semantic capture. Obtain or reuse
the corpus projection independently of this flag. Ledger first reads intact
custody and automatically prepares or restores only when its typed outcome calls
for it, without separate approval. Follow explicit no-file/custody-maintenance
constraints; an analysis route alone does not prohibit needed preparation. Do not
provision a tool or write a source-memory note to evade the capture boundary.
Return accepted in-context evidence
and empty `captured_ids` when writing is unauthorized; do not claim persistence
or block unrelated analysis solely because capture was intentionally skipped.

## Minimal law

```text
claim != observed fact
observed fact != current liability
witness subject != current applicability subject
reviewer-desired property != accepted Goal law
current liability != observational class
observational class != final family
stored counterexample != current applicability
stored counterexample != current family or architecture
same-law after elimination != another patch instruction
Review Fold != mutation authority
```

## Law-authority classification

Read [the canonical admission reference](references/admission.md#law-authority-classification)
before classifying a proposed law. It owns the authority categories and their
entailed, optional, or unresolved consequences.

## Counterexample admission

Apply [the canonical Counterexample admission standard](references/admission.md#counterexample-admission)
to every proposed witness before admission or capture. The same owner reference
can be reused read-only by an enclosing workflow without invoking this workflow;
this entrypoint still owns full Review Fold inputs, procedure, and effects.

## Output

Return the disposition, law-authority basis, decisive evidence and countercase,
original witness subject, current applicability, unresolved premises, and exact
projected/captured corpus IDs. Keep allegations separate from established facts:

```yaml
reported_claim:
observed_fact: # established only; omit when unresolved
admission_basis: # decisive evidence, countercase result, limiting premise
```

For a judgment challenge retain `challenged_judgment`, `earliest_failed_premise`,
and `claim_strength_consequence`. Read [fold-output.md](references/fold-output.md)
when the caller requires the full structured handoff. A concise return preserves
all decision-relevant evidence without populating inapplicable schema fields.

## Procedure

1. Obtain the repository counterexample basis through the corpus reference, or
   reuse a supplied projection whose selector, semantic scope, definition, and
   source state remain applicable. Preserve its exact IDs and result reference.
   Otherwise record the actual failed operation or explicit access constraint in
   the existing missing-source fields. An unsupported assertion of incomplete
   history does not satisfy this step. False capture authority does not waive it;
   admission-reference reuse alone does not invoke this workflow.
2. Preserve every current and historical witness's original subject.
3. Separate reported claim, established fact, suggested repair, and transport
   status; do not copy an allegation into `observed_fact` as proof of itself.
4. Attribute the proposed law and classify its Goal authority.
5. Apply Counterexample admission to each proposed witness, establishing validity,
   current applicability, Goal relevance, and the decisive countercase result.
6. Assign disposition from that evidence; keep unresolved premises explicit.
7. Name detection boundaries and exact owner evidence supporting the disposition.
8. Quotient only independently adjudicated witnesses whose law, authority,
   applicability, discrepancy, and causal evidence agree.
9. Permit one class to span owner sites when distributed ownership may be the
   defect.
10. State the family only as a hypothesis. Distinguish predicted siblings from
    observed witnesses.
11. Compare exact prior owner evidence and projected counterexamples to classify
    recurrence. Incomplete history yields `unknown`, never `first-observed`.
12. If an eliminated claim is supplied, classify exact relation to its law,
    family, validity horizon, and reconsideration falsifier. Do not revoke or
    preserve the claim; the authorized decision-maker owns that effect.
13. When `corpus_write_authorized` is true, capture each independent witness
    that passed Counterexample admission, whose current applicability is
    `still-present` or `transformed-applicable`, law authority is `entailed`, and
    disposition is `accepted`. For a missed or interrupted original submission, follow
    [delayed capture](references/counterexample-corpus.md#delayed-capture) without
    misrepresenting its current applicability. Otherwise retain evidence in context.
14. Return the fold and corpus IDs directly.

A clean source may return an empty `classes` list and performs no capture.

## Counterexample corpus boundary

The [corpus owner reference](references/counterexample-corpus.md) defines storage,
projection, capture, immutable fields, and semantic identity. Project the available
basis before classification under the existing Input and Effect authority rules.
Persist only independent accepted, current, entailed witnesses with original
subject and provenance; never persist current applicability, class/family, owner,
repair, review credit, or closure as authority. Capture failure leaves the current
evidence intact but makes dependent historical claims incomplete.

## History and classes

Re-evaluate every historical witness against the current Goal and head. Only
`still-present` and `transformed-applicable` establish current pressure;
`already-excluded` is historical, and unknown or incomparable evidence cannot
establish recurrence or a post-elimination falsifier. An incomplete history yields
`recurrence.status = unknown`, never first occurrence or family completeness.
Duplicate reports are not independent witnesses; grouping requires compatible law,
authority, applicability, discrepancy, and supported causal evidence. Classes and
family hypotheses do not select architecture or define a family's whole extension.

Class IDs derive from law, boundary, discrepancy, and supported family
hypothesis—not attempt, thread, file, reviewer, current owner, or proposed patch.
This semantic identity rule applies to concise and structured folds alike.

Read [history-and-classes.md](references/history-and-classes.md) before grouping
whose causal identity is uncertain, asserting recurrence or first occurrence, or
relating evidence to an active eliminated claim. Review Fold reports the
supported relation only; the enclosing task retains revocation, architecture,
and completion decisions.

## Guardrails

- Do not choose a final family, frontier, cut, owner, carrier, repair,
  architecture, next action, review credit, publication, or closure.
- Do not turn suggested patches into facts.
- Do not treat reviewer consensus as Goal authority.
- Do not broaden the Goal or label strengthening as a current blocker.
- Do not rewrite historical provenance.
- Do not define a family as its observed examples.
- Do not infer recurrence or post-elimination relation without exact evidence.
- Do not persist a Review Fold, class registry, family registry, or current
  applicability state.
- Do not copy full CAS receipts; retain exact source references.
- Do not treat process exit as a semantic verdict.

## Handoff

Return exact evidence references, corpus IDs, law-authority classifications,
current applicability, observational classes, post-elimination relations,
family hypotheses, sibling predictions when evidenced, recurrence status,
decisive admission or refutation evidence, evidence gaps, and unresolved
questions. The requesting task decides what those facts require within its authority.
