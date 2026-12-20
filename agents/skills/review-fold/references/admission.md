# Review Fold admission

This reference owns law-authority classification and counterexample admission.
An enclosing workflow may read it directly for one integrated, read-only
adjudication without invoking the full Review Fold workflow.

The caller supplies accepted requirements and non-goals, the exact current
subject and scope, source or owner-issued evidence, and prior subjects when
relevant. Here, `Goal` means that accepted task authority; reusing this reference
does not require a formal Actuating Goal artifact. Infer obligations from
traceable source authority, not from a reviewer's preferred result.

The caller retains its merge/completion policy, report shape, and effect limits.
An `accepted` witness establishes a validated relevant violation; it does not
by itself make the issue a merge blocker or validate a repair. Preserve that
distinction in the existing handoff, without another review or decision packet.
An unknown blocks only the claim or action whose required decision depends on
it, not unrelated completion or an optional improvement.

Reading this reference grants no corpus projection or capture, recurrence
analysis, native-review invocation, reviewer dispatch, or mutation authority.
The full [Review Fold entrypoint](../SKILL.md) still owns its workflow inputs,
history, corpus rules, and permissions when that workflow is invoked.

## Contents

- [Law-authority classification](#law-authority-classification)
- [Counterexample admission](#counterexample-admission)

## Law-authority classification

For every proposed governing law, choose:

```text
entailed
  exact evidence shows the property follows from accepted Goal authority

strengthening
  beneficial property not required by the current Goal

preference
  design preference without a current correctness obligation

new-requirement
  legitimate property requiring new source or user authority

underdetermined
  current Goal evidence cannot decide
```

Record an `entailment_basis` or `non_entailment_basis`.

Trace any exception or changed contract to accepted source authority. The
candidate's implementation or documentation cannot by itself authorize departure
from an accepted obligation. Documentation that records an accepted decision
remains usable when that authority is traceable; do not seek approval again for
an already authorized change.

```text
entailed + validated current, task-relevant falsifier
  -> accepted

strengthening
  -> follow-up, non-blocking

preference
  -> rejected

new-requirement
  -> follow-up with authority_action: reopen-goal

underdetermined
  -> blocked with authority_action: seek-authority
```

Reviewer consensus does not manufacture entailment. Adjudication never rewrites
an owner-issued `findings` verdict into `clean`.

Preserve a judgment challenge's positive claim, earliest failed premise, and
claim-strength consequence in the existing witness handoff. Distinguish an
observed behavior violation from an omitted coverage path or an unsupported
proof claim. Missing proof alone is not evidence that the behavior is false;
it may falsify an accepted evidence or truthfulness obligation. Apply the same
law-authority test before admission; the enclosing workflow decides the response.
A workflow fingerprint binds identity, not reviewer access to parent-only
premises; preserve material evidence-access limitations in the existing horizon.
Do not infer a new correctness liability from an unavailable premise.

## Counterexample admission

Decide one proposition at a time. Split a report wherever the law, subject,
evidence or verdict can differ. Name the precise claim being judged alongside
its disposition. Keep the original wording and link each judgment to the
observation that supports or refutes it. Shared evidence can be cited once.

For example, a report says both importers drop valid rows. If only the CSV
trace establishes a loss, accept that violation. Reject the JSON allegation
if the cited row survived, or leave it unresolved if the trace is unavailable.
The CSV finding alone cannot decide either outcome for JSON.

Review findings, failed assertions, differential mismatches, and verification
failures use the same admission decision. An attributed native result or historical CAS receipt establishes what was
reported; a test result establishes its recorded execution and disagreement,
not the authority of its expectation or a production defect. Before admission,
establish each witness independently:

1. **Obligation.** Cite the accepted outcome, compatibility contract, invariant,
   protocol, or mandatory verification condition and its required observation.
   Derived obligations need a traceable basis, not a verbatim user sentence;
   preferences and optional strengthening do not become laws through severity.
   Separate the source that requires the outcome from the source that shows
   what happened. A candidate or its tests can illustrate a convention without
   establishing that the Goal requires it.
2. **Validity.** Trace the actual candidate, caller preconditions, permitted
   operations, environment, and observed consequence. Establish a feasible
   violation or the exact unmet mandatory proof obligation. Use the smallest
   decisive source trace, existing verifier result, or authorized reproduction.
   An expected result needs authority independent of the allegation: a test that
   merely asserts the reviewer's desired behavior is not an independent oracle.
3. **Relevance.** Bind that evidence to the current head and accepted Goal.
   Compare the base when delta causality matters. Neither an unchanged file nor
   a pre-existing defect is exempt when a Goal-wide obligation applies. Historical
   provenance alone establishes no current liability; require current applicability.
4. **Countercase.** Inspect the strongest readily available source evidence that
   could refute or narrow the finding: existing enforcement, actual call paths,
   companion changes, caller obligations, mitigations, or an applicable authorized
   exception. A named guard, opaque type, passing suite, or reviewer consensus is
   not a defense without showing how it defeats this witness. Equally, malformed
   input at a covered trust boundary is not out of scope merely because it is
   invalid; safe rejection may be the obligation. A rare but demonstrated
   violation remains real.

For failed checks, inspect the expectation's source authority, fixture preconditions,
actual artifact and environment, and the assertion or execution stage that failed.
Attribute the supported defect to the implementation, oracle, fixture, or harness;
an obsolete implementation-detail assertion is not a preserved law. Checker changes
need independent justification and preserved verification of every still-required
obligation, or explicit authority retiring that obligation. Never change expected
results merely to agree with the candidate. Agreement among implementations sharing
one assumption is not independent validation of that assumption.

Preserve the exact failed result. Rejecting its diagnosis does not create a pass
or waive mandatory verification; obtain fresh applicable evidence after correction.
A check that could not run leaves evidence unavailable, not a behavioral falsifier.
A resource failure within an accepted workload/budget can itself be a violation.
A later passing retry does not erase an unexplained failure. Keep uncertainty in
its dependent claim; do not label a failure flaky or environmental without evidence.

Settle the decisive premise, then stop. Reuse decisive execution evidence rather
than reproducing it ceremonially; routine expected-red implementation work needs
no separate investigation or invented family. An obvious source trace can suffice;
do not require an executable reproduction, fabricate a defense, or demand proof
that no possible bug exists. Respect enclosing effect authority and frozen-head
rules. An unavailable or unsafe experiment leaves an evidence gap, not authority
to mutate the candidate or invent a result. Failed reproduction alone does not
refute a possible interleaving. Reuse an unchanged decision and its evidence;
reconsider only when material new evidence changes it. No extra reviewer, lane,
recursive challenge loop, mandatory report, acceptance quota, or rejection quota.

Admit only the supported claim after this examination. Separate established
validity, its consequence for a mandatory completion obligation, and any proposed
repair. A valid witness proves neither the suggested fix nor the whole causal
family. Validate members before grouping; one proven consequence cannot admit
an unvalidated sibling. When narrowing, dispose of the excluded parts too.
Do not manufacture a replacement finding to save a refuted one;
a genuinely new issue needs its own evidence and provenance.

Use existing dispositions: `accepted` for a validated relevant violation;
`rejected` for a refuted, already-satisfied, unrelated, or preference-only claim;
`follow-up` for an unrequired improvement or new requirement. Keep a material
unknown in `unresolved_questions`; use `blocked` only for the claim or action
whose required decision depends on it. Unknown is neither acceptance nor
exoneration, and an unmet mandatory verification condition is not downgraded
merely because no runtime failure was reproduced. Record the decisive evidence,
countercase result, and any limiting premise in the existing witness handoff,
not a second packet. An all-accepted wave is legitimate when every claim earns it.
