---
name: actuating
description: >-
  Implement accepted fixes or changes; analyze counterexamples. Implicit use
  keeps requested scope; plain review, audit or analysis is read-only.
  Explicit bare $actuating runs through PR and review.
  Fix bugs, regressions, failing tests, incidents and review findings.
  Derive what users must be able to do and make the code uphold it by
  construction. Use when repairs keep failing or new counterexamples
  challenge the design. A direct correction can suffice. A local fix stays
  local. Read-only analysis uses $actuating analyze.
---

# Actuating

## Mission

**Adequacy by construction.** Make every required use possible and every
admitted use uphold the promise. Derive both from the user's purpose as
established by the accepted source.

What can the next caller safely do without knowing the history of failures?
Build that capability into the operations they use.

## Public routes

| Intent | Route | Mutation | Terminal result |
|---|---|---:|---|
| Bare `$actuating` or `/goal $actuating` | implement -> Ship -> review-closeout | Explicitly authorized | `complete` |
| `$actuating implement` | compile and realize locally | Explicitly authorized | local `complete` |
| `$actuating analyze` | deepest honest read-only construction judgment | Forbidden | construction, incomparability, containment, or obstruction |
| `$actuating review-closeout` | falsify, realize successors, Ship, converge | Explicitly authorized | `complete` |

Use `$actuating review-closeout with consilium` (or explicitly ask for Consilium
to review the closeout) to select [cross-model review](review-closeout.md#consilium-review).
Without that selection a new closeout uses the standard review policy.

An unqualified review, inspect, audit, classify, or analyze request selects
`analyze`. It may acquire evidence about an existing candidate but cannot mutate,
publish, grant closure credit, or claim completion. Mutation requires explicit
implement, fix, resolve, address, or closeout intent.

For analysis, `corpus_write_authorized: false` forbids new semantic captures.
When projecting existing evidence, Ledger first reads custody and can automatically
prepare or restore it only when its typed result calls for it. Explicit file or
custody-maintenance prohibitions still govern. If blocked, report the evidence
gap and continue independent analysis. See [admission](counterexamples.md#observe-and-adjudicate).

`implement` begins from the accepted Goal and exact Git state. It dispatches no
review and requires no review receipt, counterexample, or initial falsification
wave. Existing owner evidence may inform it without a fresh review campaign.
Initial work enters the [construction decision](construction.md#construction-decision)
directly from the Goal; no revoked predecessor theorem is required.

Implicit selection makes this skill available; it does not authorize mutation,
publication, or a broader route. Follow the user's requested scope and endpoint.
A local fix stays local unless publication is authorized; an analysis remains
read-only. Mentioning this skill as the subject of a question is not a bare
invocation. Explicit bare invocation retains the end-to-end route above.
Review executor or scheduling selection alone neither dispatches review for
`implement` nor enlarges `analyze` authority.

## Authority and fact ownership

The accepted source and user govern requirements and effects. Git identifies
the candidate, native verifiers establish executed results, and the selected
executor owns review evidence. Review Fold owns admission and its corpus.
Ship owns publication and readback. Actuating selects, realizes and judges
the construction. No supporting skill, summary or digest grants authority.

<a id="epoch-close"></a>

## Construction selection

**Given everything we now know, what would we build that makes these
failures impossible while preserving every required use?**

Use one [construction decision](construction.md#construction-decision) from
the initial Goal through every successor. Starting with the first applicable
liability admitted by Review Fold, reconsider **the entire implementation**
against the accepted Goal and all applicable counterexamples together. Reopen
that decision with each new liability, even when the causes differ or a local
correction looks obvious. Apply the [shared Glaze and Metanoetic
activation](architecture.md) before selecting a response.

Recover the [assignment](construction.md#construction-working-set) and
[attempt history](recurrence.md#progress-before-another-iteration) on return.
Reuse applicable evidence. Missing narration alone does not require repeating
an adequate execution or argument.

## Selected guidance

Read the relevant sections before acting. Do not load every guide at entry.

| When | Use |
|---|---|
| Implementing or analyzing | [construction.md](construction.md) for source, decision, proof and completion. Analysis stays read-only. |
| Building, changing or analyzing software | [Construction rules](construction.md#construction-rules) and [simulation-first correctness](construction.md#simulation-first-correctness). [Re-inject confirmed runtime defects](counterexamples.md#re-inject-confirmed-defects) before reviewability or publication. Analysis judges without building or mutating. |
| Findings and failed checks | [counterexamples.md](counterexamples.md) before admission and response. |
| Deriving or reconsidering a construction | [architecture.md](architecture.md) for supporting skills and independent reconstruction. Universalist may contribute `candidate`, `preserve-incumbent`, `unresolved` or `obstructed` without a separate report. |
| Delegation or resumption | [Working Set](construction.md#construction-working-set). |
| Verification cost impedes the Goal | [verification.md](verification.md). |
| Unsuccessful required verification, invalidation, repeated correction, falsified elimination, unresolved broader Goal or efficacy assessment | [recurrence.md](recurrence.md) before another correction, broad retry, review wave or retained claim. |
| Review-closeout | [review-closeout.md](review-closeout.md) before dispatch. Only standard review uses the [pre-epoch screen](review-closeout.md#pre-epoch-screen), before its first epoch only, at most five times. |
| Publication or review-closeout completion | [Ship](../ship/SKILL.md) for public effects and [closure.md](references/closure.md) for the terminal decision. |

The review contract is policy. Use the decision contract and tests for audit
and evaluation, never as a runtime itinerary.

## Section links

<a id="source-binding"></a>
[Source binding](construction.md#source-binding).
<a id="initial-construction"></a>
[Initial construction](construction.md#initial-construction).
<a id="construction-decision"></a>
[Construction decision](construction.md#construction-decision).
<a id="proof-acceptance"></a>
[Proof acceptance](construction.md#proof-acceptance).
<a id="comments-in-code"></a>
[Comments in code](construction.md#comments-in-code).
<a id="realization-and-common-proof-obligations"></a>
[Common proof obligations](construction.md#realization-and-common-proof-obligations).
<a id="construction-working-set"></a>
[Construction Working Set](construction.md#construction-working-set).
<a id="completion"></a>
[Completion](construction.md#completion).
<a id="observe-and-adjudicate"></a>
[Counterexample adjudication](counterexamples.md#observe-and-adjudicate).
<a id="compile-the-first-loss-of-guarantee"></a>
[Causal compilation](counterexamples.md#compile-the-first-loss-of-guarantee).
<a id="architecture-compilation"></a>
[Architecture compilation](architecture.md#architecture-compilation).
<a id="recurrence-and-progress"></a>
[Recurrence and progress](recurrence.md#recurrence-and-progress).
<a id="review-epoch-immutability-and-evidence-acquisition"></a>
[Review epochs](review-closeout.md#review-epoch-immutability-and-evidence-acquisition).
<a id="review-and-closure"></a>
[Review and closure](review-closeout.md#review-and-closure).
