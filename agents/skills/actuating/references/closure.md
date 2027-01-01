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
finish cleanly on the exact head. Missing proof at entry invalidates
dependent credit even if discovered later.

Full `complete` requires every item below on the exact delivered head:

```text
every required check (including applicable Tier 1–3 simulation/property/re-injection proof) passed on the delivered head
required Ship/provider readback matches the exact head
no review epoch remains open; all terminal semantic outcomes are folded
selected policy satisfied on the exact final head
no unresolved current accepted liability or unauthorized strengthening/narrowing/deferral
completeness and historical claims match the actual evidence horizon
no later falsifier of Goal, exclusion claim, proof, publication, or review
```

Apply only the selected policy. For standard review, establish from the
original assignments that each repair followed [exhaustive initial
inquiry](../review-closeout.md#before-repair) on the rejected head.
Successor reviews cannot supply missing predecessor evidence.
Standard review requires evidence of lawful
[screening](../review-closeout.md#pre-epoch-screen) before the first epoch
or the [limited recovery for missing entry proof](../review-closeout.md#missing-entry-proof-discovered-later).
Both require a fully credited initial wave on the final head and enough
distinct eligible serial confirmations to reach the bound clean target under one
executor and policy. By default the wave's clean changeset standard and four
serial confirmations supply five cleans. Screens supply zero.
[Reconstruct eligibility](review-contract.md#review-credit-admission)
from original dispatch and adjudication evidence. Consilium requires verified
`CONVERGED` with reported active quorum.

A locally complete candidate awaiting required publication is `ready-to-ship`.
Return `blocked` (incomplete status) for missing authority, unestablished
causal/domain evidence, incomplete cuts, missing required proof, unowned
residuals, held required review obligations, stale reviews, or publication
mismatch—blocking only the dependent claim while continuing independent
authorized work. Complete object-level work before optional learning capture.
