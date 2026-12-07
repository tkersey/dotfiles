# Actuating finding cross-review

Cross-review outside the initial whole-head assignments to preserve their
independence. Drain any open review round first. Give each other configured
reviewer the same claim, cited evidence and relevant counterevidence on the
frozen head.
Withhold peer votes until replies are in. Batch findings by reviewer if useful.
Ask for an independent read-only `support`, `reject` or `insufficient evidence`
on each claim, with a reason and, for support, blocking or non-blocking severity.
An independent reviewer's explicit finding and severity count as its assessment.
A whole-head verdict supplies no finding assessment. A report from a writer,
the parent or a provider supplies evidence only. Ask every reviewer in that case.

| Configured seats | Individual assessments required | Distinct families supporting the same claim |
| --- | --- | --- |
| 3 | 3 | 2 |
| 2 | 2 | 2 |

Collect every assessment before deciding, even if the first two agree. An explicit
abstention completes an assessment without endorsing the claim. A missing reply
leaves it pending. Apply bound availability and recovery rules. If quorum survives
but collection cannot finish, report `HALTED (blocked)`. Degraded quorum never
reduces the configured row.
Reuse a current assessment once per seat, bound to its reviewer, verdict key, claim
and evidence. Collect only missing or invalidated assessments. Apply the same rule
to new findings from cross-review, recovery, rebuttal or repair before the
next panel decision.

Pass only the scope a majority explicitly supports to Review Fold for admission.
Classify a panel finding as blocking only when a majority also supports that severity.
Record the votes, dissent and evidence for each disposition. Review Fold still
checks applicability and proof. Required verification failures still block on
their own evidence. If a binding defect remains established without majority
support, retain its evidence and report `STOPPED (oscillation / policy-split)`.
These assessments neither spend a rebuttal nor grant or withdraw whole-head approval.
