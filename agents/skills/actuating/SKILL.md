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

**Adequacy by construction.** Derive each operation from what the accepted
source requires someone to accomplish. Every choice it offers must keep the
promise achievable, including through failure. Offer every choice the caller
is entitled to make.

## Public routes

| Intent | Route | Mutation | Terminal result |
|---|---|---:|---|
| Bare `$actuating` or `/goal $actuating` | implement -> Ship -> review-closeout | Explicitly authorized | `complete` |
| `$actuating implement` | derive, realize, and verify locally | Explicitly authorized | local `complete` |
| `$actuating analyze` | read-only construction judgment | Forbidden | construction, incomparability, containment, or obstruction |
| `$actuating review-closeout` | falsify, realize successors, Ship, converge | Explicitly authorized | `complete` |

Add `with consilium` to select [cross-model review](review-closeout.md#consilium-review);
otherwise closeout uses the standard Adaptive Funnel policy. Its
[pre-epoch screen](review-closeout.md#pre-epoch-screen) runs only before
the first epoch, at most twice, and earns no credit.

- Plain review, inspect, audit, classify, or analyze requests select `analyze`
  (`corpus_write_authorized: false`; read-only, no mutation, publication, or closure credit).
  Ledger may read and prepare healthy custody under its own explicit file restrictions.
- `implement` starts directly from the accepted Goal and exact Git state; it dispatches
  no review and needs no prior counterexample.
- Implicit activation grants no mutation, publication, or broader route. Keep a local
  fix local unless publication is authorized. Asking *about* this skill is not invocation.

## Fact ownership

The accepted source and user govern requirements and effects. Git identifies the
exact subject, native verifiers establish executed proof, the selected executor
owns review evidence, `$review-fold` owns finding admission and its corpus,
`$negative-ledger` owns failed-route exclusions, and `$ship` owns publication
and readback. Actuating owns construction selection, realization, and closure
judgment. No summary, digest, or supporting skill grants authority.

## Core loop: one construction decision

**What must the next caller still be able to do? What must the available
operations make impossible?**

Apply [`$adequacy`](../adequacy/SKILL.md) in the
[construction decision](construction.md#construction-decision) for the
initial design and every substantive successor, including read-only analysis.
Can every part fulfill its proposed contract while the whole defeats the
purpose? Can a caller lose a promised choice? Try to construct both cases.
If either is possible, revise the proposed operation where it allowed the
violation or took the choice away. Keep source commitments fixed.

**When two parts must agree, why can they decide independently?** Change
what operations accept, produce or allow next so the disagreement cannot
arise. Preserve every promised choice through covered replies and failures
with what each actor will know and control then. A direct correction can do
this in one place.

**Apply this to Actuating itself.** Before editing, simplifying, testing,
handing off, dispatching or publishing, derive the available moves from
the route, owner evidence and open obligations. After the proposed move,
can the next actor finish with what they will have? If indistinguishable
histories require different moves, preserve or recover the deciding fact
in time. On return, derive what remains. A retry cannot restore a spent choice.

Derive reviewability, credit and completion from those same facts. Never
let a status authorize its own prerequisites. Reuse the reasoning while
its premises hold. No separate pass or report is needed.

In standard review, an admitted violation revokes all credit immediately.
[Exhaust the initial inventory](review-closeout.md#before-repair) before repair.
From the first current entailed liability admitted by `$review-fold`,
reconsider the whole implementation against the Goal and all applicable
counterexamples together. Apply [architecture compilation](architecture.md)
(shared `$glaze` + `$metanoetic`, `$universalist`, conditional `$reduce`, and
`$negative-ledger` route checks) before choosing a response. On return,
recover attempt history and reuse valid work.

## Selected guidance

Load only the module needed for the active phase; do not preload unselected guides.

| Phase / cue | Load |
|---|---|
| Implementing, proving, or analyzing | [construction.md](construction.md) (analysis stays read-only) |
| Findings, failed checks, or confirmed-defect re-injection | [counterexamples.md](counterexamples.md) |
| Supporting skills (`$universalist`, `$glaze`/`$metanoetic`, conditional `$reduce`, `$negative-ledger`, independent reconstruction) | [architecture.md](architecture.md) |
| Failed verification, recurrence, stall, or falsified exclusion | [recurrence.md](recurrence.md) |
| Costly verification or slow qualification | [verification.md](verification.md) |
| Closeout review (standard Adaptive Funnel or Consilium) | [review-closeout.md](review-closeout.md) |
| Publication or closeout terminal judgment | [Ship](../ship/SKILL.md) and [closure.md](references/closure.md) |

Use [decision-contract.json](references/decision-contract.json) and `tests/` for
audit and evaluation only, never as a runtime itinerary.
