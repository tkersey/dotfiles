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

Turn owner-issued falsification evidence and bounded relevant history into one
current analytical fold:

```text
current owner evidence
+ accepted Goal
+ exact current Git head
+ bounded relevant counterexample recall
+ optional current elimination-claim excerpt
-> facts, law authority, applicability, observational classes, blockers
-> selective counterexample capture when authorized and durable
-> no implementation mutation or architecture authority
```

`$review-fold` owns evidence classification, Goal-law relation, observational
quotienting, and semantic admission to the counterexample corpus. The enclosing
task retains final family synthesis, post-elimination revocation, construction
selection, mutation, review credit, and closure. A direct adjudication request
returns the evidence and does not start an implementation workflow.

Executors, host runtimes, tests, verifiers, incidents, migrations, and providers
remain authoritative for what they observed. The corpus preserves only the
narrower semantic fact that an exact witness was accepted as falsifying an
accepted law under an exact Goal and original subject.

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
  relevant_prior_owner_evidence: [] # bounded corpus recall rows or prior owner evidence
```

Native executor evidence uses the selected runtime's original artifacts — actual
invocation/thread/root-turn and structured output for Codex (`kind: codex`),
pinned session/readback and review output for Claude (`$cc`, `kind: claude`),
native subagent assignment/result attribution (`kind: subagent`), or human/PR
review threads (`kind: review`) — never a synthesized CAS receipt. Preserve
`kind: cas` for historical CAS-derived evidence; use `other` only when no
specific kind fits.

Read [counterexample-corpus.md](references/counterexample-corpus.md) before the
first corpus read or capture. Ledger owns custody and recovery.

## Effect authority

`corpus_write_authorized` controls new semantic captures only and must follow
the enclosing task's actual effect scope; review pressure and corpus ownership
cannot grant it. Bounded corpus recall runs independently of this flag. Ledger
reads intact custody first and automatically prepares or restores only when its
typed outcome calls for it, without separate approval; honor explicit
no-file/custody-maintenance constraints. Do not provision a tool or write a
memory note to evade the capture boundary. When writing is unauthorized or a
witness does not warrant durable retention, return the accepted evidence in
context with empty `captured_ids` and never claim persistence.

## Minimal law

```text
claim != observed fact
observed fact != current liability
witness subject != current applicability subject
reviewer-desired property != accepted Goal law
current liability != observational class
observational class != final family
stored counterexample != current applicability or architecture
admitted finding != automatic durable corpus capture
same-law after elimination != another patch instruction
Review Fold != mutation authority
```

## Law-authority classification

Read [the canonical admission reference](references/admission.md#law-authority-classification)
before classifying a proposed law. It owns the authority categories and their
entailed, optional, or unresolved consequences.

## Counterexample admission

Apply [the canonical Counterexample admission standard](references/admission.md#counterexample-admission)
to every proposed witness before admission or capture. An enclosing workflow may
reuse that reference read-only without invoking this workflow; this entrypoint
owns full Review Fold inputs, procedure, history, and corpus effects.

## Procedure

1. **Bounded corpus recall.** Obtain relevant prior witnesses through
   [counterexample-corpus.md](references/counterexample-corpus.md#recall-before-folding)
   (`goal-history`, `recall`, or `recent`, drilling into hits with `record`), or
   reuse a supplied projection whose selector, definition, and source state
   remain applicable. Reserve full-store `custody-basis` for explicit
   exhaustive-horizon (`first-observed`) claims. If custody cannot be read,
   record the actual failed operation or access constraint in
   `missing_or_blocked_sources`; an unsupported claim of incomplete history does
   not satisfy this step. False capture authority does not waive recall;
   read-only reuse of `references/admission.md` alone does not invoke this
   workflow.
2. **Preserve provenance.** Keep each original subject, detection boundary, and
   exact source. Separate allegations, established facts, suggested repairs, and
   transport status.
3. **Admit per proposition.** Apply Counterexample admission separately to each
   proposition on each witness. Decide authority, validity, current relevance,
   and countercase before assigning a disposition. Keep unresolved premises
   local to their consequences.
4. **Relate to history and claims.** Compare each judgment with relevant history
   and any supplied elimination claim under [History and classes](#history-and-classes).
   Preserve distinct relations even among witnesses with the same observed
   discrepancy.
5. **Group conservatively.** Combine duplicate reports and group observations
   only as far as justified, preserving every judgment, source, and independent
   witness.
6. **Selective durable capture.** When `corpus_write_authorized` is true, apply
   [Decision before retention](references/counterexample-corpus.md#decision-before-retention)
   to each independent witness that passed Counterexample admission with current
   applicability (`still-present` or `transformed-applicable`), law authority
   `entailed`, and disposition `accepted`. Capture only witnesses that earn
   durable cross-session or recurrence value; keep transient single-PR defects
   in context or the enclosing Working Set. [Resolve identity](references/counterexample-corpus.md#resolve-identity-before-append)
   via `exact-witness-match` first, reuse existing IDs, and append only through
   [conditional append](references/counterexample-corpus.md#conditional-append).
   For a missed or interrupted original submission, follow
   [delayed capture](references/counterexample-corpus.md#delayed-capture).
7. **Return directly.** Return the fold, corpus IDs, and any gaps. A clean
   source returns empty classes and performs no capture.

## History and classes

Re-evaluate historical witnesses against the current Goal and head. Only
`still-present` and `transformed-applicable` establish current pressure. Bounded
recall can establish positive `recurring` evidence; an unsearched remainder
leaves negative absence `unknown` rather than `first-observed`. A class cannot
supply a member's disposition, recurrence, family membership, or
post-elimination relation.

Read [history-and-classes.md](references/history-and-classes.md) before grouping,
judging recurrence, or relating evidence to an eliminated claim. Review Fold
reports the supported relation; the enclosing task retains revocation and
closure.

## Output and handoff

Return only decision-relevant fields and omit inapplicable ones. Keep
allegations separate from established facts, and never inherit a judgment from a
class:

```yaml
review_fold:
  current_head:
  witnesses: # grouped into observational classes only when justified
    - reported_claim:
      proposition: # exact claim decided, including any narrowing
      disposition: accepted | rejected | blocked | follow-up
      law_authority: entailed | strengthening | preference | new-requirement | underdetermined
      authority_action: none | follow-up | reject | reopen-goal | seek-authority
      observed_fact: # established only; omit when unresolved
      admission_basis: # decisive evidence, countercase result, limiting premise
      witness_subject: # original repository, artifact_state_id, environment, trace
      current_applicability: still-present | transformed-applicable | already-excluded | not-comparable | unknown
      recurrence: first-observed | recurring | unknown # with stated scope
      post_elimination_relation: none | same-claim | same-law-different-family | outside-horizon | different-law | unknown
      counterexample_ids: []
      capture_status: disabled | skipped-ephemeral | existing | captured | blocked | failed | uncertain
  family_hypotheses: [] # optional; distinguish observed members from predicted siblings
  unresolved_questions: []
  counterexample_corpus:
    projected_ids: []
    captured_ids: []
    evidence_horizon_complete_for_claims: true | false
    missing_or_blocked_sources: []
```

For a judgment challenge retain `challenged_judgment`, `earliest_failed_premise`,
and `claim_strength_consequence`.

## Guardrails

- Do not choose a final family, frontier, cut, owner, carrier, repair,
  architecture, next action, review credit, publication, or closure.
- Do not turn suggested patches into facts or reviewer consensus into Goal law.
- Do not broaden the Goal, label strengthening as a blocker, or rewrite history.
- Do not dump transient branch-local review comments into durable custody or
  persist folds, classes, families, repairs, or current applicability.
- Do not infer recurrence or post-elimination relation without exact evidence,
  or treat process exit status as a semantic verdict.
