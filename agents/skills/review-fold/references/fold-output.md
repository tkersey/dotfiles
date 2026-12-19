# Structured Fold Output

Use only when the caller needs the full handoff. Omit inapplicable fields.
A witness entry binds one proposition to its evidence. Cite shared facts once
by reference. A singleton can carry an unresolved or refuted allegation without
inventing an observed discrepancy. Summarize a shared value at class level
only when all judgments agree. No decision is inherited from a class.

```yaml
review_fold:
  current_head:
  evidence_horizon:
    complete_for_claims: true | false
    missing_sources: []
  counterexample_corpus:
    projected_ids: []
    captured_ids: []
    blocked_sources: []
  classes:
    - class_id:
      class_kind: observational
      law:
      law_provenance: goal | public-contract | type-invariant | protocol |
        test-law | derived | hypothesized
      law_authority: entailed | strengthening | preference |
        new-requirement | underdetermined
      authority_basis:
      law_boundary:
      current_owner_set: []
      owner_status: canonical | distributed | absent | contested | unknown
      discrepancy: excess | deficit | incoherence | partiality | misbinding
      quotient_basis:
      witnesses:
        - reported_claim:
          proposition:
          disposition: accepted | rejected | blocked | follow-up
          authority_action: none | follow-up | reject | reopen-goal | seek-authority
          severity: critical | high | medium | low
          observed_fact: # established only
          admission_basis: # decisive evidence, countercase result, limiting premise
          challenged_judgment:
          earliest_failed_premise:
          claim_strength_consequence:
          witness_subject:
            repository:
            git_head_or_build:
            schema_or_environment:
            input_state_or_trace:
          detection_boundary:
          evidence_ref:
          current_applicability:
            subject_head:
            status: still-present | transformed-applicable | already-excluded |
              not-comparable | unknown
            basis:
          independence_basis:
          recurrence:
            scope:
            status: first-observed | recurring | unknown
            prior_evidence_refs: []
            basis:
          post_elimination_relation: none | same-claim |
            same-law-different-family | outside-horizon | different-law | unknown
          post_elimination_basis:
          reconsideration_basis:
          counterexample_ids: []
          capture_status: disabled | existing | captured | blocked | failed | uncertain
  family_hypotheses:
    - witness_refs: []
      predicate_or_generator:
      domain:
      predicted_sibling_classes: []
      prediction_basis:
      claim_strength: proved | exhaustive-finite | bounded |
        property-tested | sampled | hypothesized | unknown
      family_basis:
  unresolved_questions: []
  handoff:
```

Resolve `witness_refs` by exact evidence and proposition within the fold.
Keep [class identity](history-and-classes.md#observational-classes) separate
from [durable witness identity](counterexample-corpus.md#capture-after-folding).
