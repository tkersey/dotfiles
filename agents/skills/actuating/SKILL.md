---
name: actuating
description: >-
  Implement accepted fixes or changes; analyze counterexamples. Implicit use
  keeps requested scope; plain review, audit or analysis is read-only.
  Explicit bare $actuating runs through PR and review.
  Fix bugs, failing tests, regressions, incidents, or review findings by
  constructing the required behavior, preserving valid cases, and excluding
  the implicated failure family. Use when asked to implement, fix, resolve,
  address, or close out changes with correctness stakes, or when a repair
  keeps failing or reviewers find recurring problems. A direct local
  correction suffices when it establishes the complete required relationship.
  A local fix stays local. Read-only analysis uses $actuating analyze.
---

# Actuating

## Mission

Make the required relationship the unit of work. Derive what must hold whenever
a fact, authority or effect is granted, even on an error path, and what must
remain possible. Use findings to challenge that construction. Keep the whole
obligation active through repair, delegation and verification.

For every current applicable liability admitted by Review Fold, reconsider
correctness by construction before selecting its response, beginning with the
first finding. Use [architecture.md](architecture.md) for the unchanged shared
Glaze–Metanoetic activation; no user reminder, recurrence, failed local repair,
or preidentified redesign is required.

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

The accepted source and current user own requirements and effect authority; Git
owns the actual candidate; repository-native verifiers own executed validation;
the selected executor owns review provenance; Review Fold owns finding admission
and its immutable corpus; Ship and the provider own publication and readback.
Actuating owns construction selection and closure, not another durable store or
Ledger transition gate. Supporting skills cannot enlarge authority. Agent-authored
labels, narratives, and equal digests do not certify semantics.

## Selected guidance

Read the applicable sections before their governed decision or effect; reuse
adequate evidence. Do not load every guide at entry or impose a reasoning sequence.

| Selected work | Guidance |
|---|---|
| Implementation or source-bound analysis | [construction.md](construction.md): source, construction, proof, and applicable obligations. Analysis stays read-only with `corpus_write_authorized: false`. |
| Building, changing, or analyzing a program or library | [Construction rules](construction.md#construction-rules) and [simulation-first correctness](construction.md#simulation-first-correctness), which classifies it as stateful or concurrent, a pure library, or a one-shot tool. Also [re-injection](counterexamples.md#re-inject-confirmed-defects) of every confirmed runtime defect before a head carrying its fix becomes reviewable or is published (using the simulator for stateful or concurrent software, property-test generators for pure libraries, and effect-seam fault injection for one-shot tools). `analyze` judges against them without building or mutating. |
| Delegation, resumption, or local completion | [Working Set](construction.md#construction-working-set) and [completion](construction.md#completion). |
| Finding, failed check, or counterexample-driven selection | [counterexamples.md](counterexamples.md) before admission; the [construction decision](construction.md#construction-decision) and its [supporting skills](architecture.md) govern the response. |
| Supporting construction skills or architecture techniques | [architecture.md](architecture.md). Universalist's `candidate`, `preserve-incumbent`, `unresolved`, and `obstructed` results remain interpretable, not required output. |
| Materially costly verification, slow qualification, or broad retry while cost impedes the Goal | [verification.md](verification.md); ordinary cheap validation needs no extra workflow. |
| Unsuccessful required verification, invalidated review, repeated correction, falsified elimination, unresolved broader Goal after narrow repair, or efficacy assessment | [recurrence.md](recurrence.md) before another correction, broad retry, successor wave, or retained claim. |
| Review-closeout or bare Actuating reaching review | [review-closeout.md](review-closeout.md) before dispatch. Standard review begins with its [pre-epoch screen](review-closeout.md#pre-epoch-screen) only before the first epoch (at most five screens). An explicit Consilium selection runs the panel directly. |
| Authorized publication or a review-closeout terminal decision | [Ship](../ship/SKILL.md) for public effects; [closure.md](references/closure.md) for closure. Publication alone does not complete review-closeout. |

The review contract's JSON is checked-in policy, not workflow state. The decision
contract and `tests/` are audit/evaluation material, not another runtime itinerary;
read them when a binding, audit, or evaluation needs them.

<a id="epoch-close"></a>

## Construction selection

Initial work and substantive returns from accepted findings, failed verification,
screens, closed epochs, or changed source evidence use one
[construction decision](construction.md#construction-decision).
Recover the [assignment](construction.md#construction-working-set) and material
[attempt history](recurrence.md#progress-before-another-iteration) before selecting
a successor; missing narration alone does not require repeating an adequate
execution or argument. Specialized routes retain their evidence, admission,
recovery, freeze, and review-credit rules; none prescribes the patch or grants new
effect authority.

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
