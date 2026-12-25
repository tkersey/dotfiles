# Live Closure

Closure is a current judgment over owner facts, not stored workflow state:

```text
Close(Goal, Git, validation, review evidence, ReviewFoldCorpus, Ship, current evidence)
-> continue | ready-to-ship | complete | blocked
```

- `implement` needs local realization and proof only (no review or publication).
- Bare `$actuating` and `review-closeout` require publication and review convergence.
- `analyze` never mutates, publishes, or claims closure.
- No review epoch may remain open at closure.

## Reviewability and completion

A candidate is `reviewable` only once realization, authority-complete diffs,
retirements, [proof acceptance](../construction.md#proof-acceptance),
applicable [simulation-first checks](../construction.md#simulation-first-correctness),
and [confirmed-defect re-injection](../counterexamples.md#re-inject-confirmed-defects)
finish cleanly on the exact head. Discovering missing pre-review proof later
invalidates prior credit.

Full `complete` requires every item below on the exact delivered head:

```text
every required check (including applicable Tier 1–3 simulation/property/re-injection proof) passed on the delivered head
required Ship/provider readback matches the exact head
no review epoch remains open; all terminal semantic outcomes are folded
standard review: Stage 1 + required Stage 2 changeset auxiliaries and eligible focused files credited; 3 consecutive distinct credited changeset standard cleans (no admitted entailed findings) under one bound executor/policy
Consilium review: bound panel CONVERGED on the exact head with reported active quorum
no unresolved current accepted liability or unauthorized strengthening/narrowing/deferral
completeness and historical claims match the actual evidence horizon
no later falsifier of Goal, exclusion claim, proof, publication, or review
```

A locally complete candidate awaiting required publication is `ready-to-ship`.
Return `blocked` (incomplete status) for missing authority, unestablished
causal/domain evidence, incomplete cuts, missing required proof, unowned
residuals, held required review obligations, stale reviews, or publication
mismatch—blocking only the dependent claim while continuing independent
authorized work. Complete object-level work before optional learning capture.
