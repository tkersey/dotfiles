# Construction and acceptance

Use the applicable sections for implementation, source-bound analysis, proof,
and local completion. Closeout review lives in [review-closeout.md](review-closeout.md).
Global engineering, continuity, and verification-credit laws in `AGENTS.md`
remain binding and are not repeated here.

## Source binding

Derive the Goal directly from the current accepted specification or direct user
instruction (never only a summary). Bind repository, immutable base, authorized
path scope, required outcomes, non-goals, compatibility contracts, and migration
obligations. Separate binding requirements and source-fixed architecture from
suggested mechanisms or examples: do not promote a suggestion into a law or
demote a requirement.

When a restriction rules out a material alternative, verify whether the accepted
source actually adopted it; agent-selected boundaries stay revisable, while
unrecovered authority stays binding and unresolved. Refresh bindings before
affected mutation if requirements, scope, or authority change, and have
`$review-fold` reclassify applicable findings against the refreshed Goal.
Reuse adequate bindings directly; no separate Goal packet or store is needed.

<a id="initial-construction"></a>

## Construction decision

Start at a use the caller must be able to finish. Work backward to the
**last point where we can still ensure it**. Derive the operation forward
from the choices still open there. Use this for the initial Goal and every
substantive successor, directly in the work.

Before committing to an interface, layout or rollout order, try the next
use through the proposed operations alone. Vary a supported caller, reply or
time of revelation. Where does the caller first need a fact or a choice
the designer had? For example, derive what a caller recovering a partial
write needs from the result before choosing an error type.

Does the accepted use force the missing guarantee? If so, derive it even
when nobody named it. If two compliant designs disagree, keep the choice
open until needed and settle it within authority. A newly possible use
alone creates no obligation.

1. **Substitute the decision.** Apply its effects to the requirements. What
   does it establish, spend, expose or make impossible? Carry forward the
   obligations still owed, including new ones the decision creates. Preserve
   who decides what, when, and which choices must coexist. Distinguish a right
   to refuse from a duty to recover. Start with commitments already incurred.
   Include supported producers, existing data, aliases and partial effects.
   Preserve a way through each supported intermediate state, including mixed
   versions and interrupted migrations.
2. **Find a way through.** For each covered reply or failure, continue with
   the facts, time, resources and authority then available. The actor needs
   one move that works across futures it cannot yet distinguish. Branch when
   the deciding fact becomes available. Follow each obligation to discharge
   or a justified downstream guarantee. Where progress is owed, show what
   ensures it across retries and handoffs. Two owners
   can each plan to switch once and finish, yet switch forever if each
   handoff restarts the plan.
3. **Construct the choice.** Use [Universalist](architecture.md) to derive
   the simplest native operation before assuming today's division of work.
   If two parts must agree, hold one fixed and vary the other. Which required
   use needs that freedom? Where the design introduced it, go back to the
   first operation that allowed the disagreement. Drop the second input,
   derive the view, or replace a sequence callers must coordinate with one
   operation that enforces the result. Make a forced decision once at its
   owner and carry it to any successor that cannot derive it. Preserve
   promised alternatives and enforce relationships between genuinely
   independent choices where they meet. Validate external facts on entry,
   preserve established relations and recheck volatile facts at use.
   While control is away, who can supersede the decision? On return,
   which effects can the original caller still perform?
4. **Challenge both directions.** Try to defeat the purpose using only allowed
   operations. Try a required use or extension the design would exclude.
   Apply [all applicable counterexamples](counterexamples.md#compile-the-first-loss-of-guarantee).
   Try to recreate the disagreement through another producer, alias, retry
   or restore while each local check passes. Show what prevents it before
   the first dependent effect. A shared helper still leaves a choice if
   callers can skip it or overwrite its answer. Keep independent observations
   independent. Derive faster equivalents from the meaning if the direct
   operation costs too much.

If no move works, revisit the earliest commitment that took away the needed
choice. Can we remove it, defer the effect, recover a distinction in time or
change who owns the operation within the Goal? Challenge the inferred contract
itself. A failed search leaves a question open. For a demonstrated conflict,
show the incompatible demands and smallest change that would resolve it.
If only the user can resolve a shared policy choice, present it once with
consequences. Preserve existing obligations and keep independent work moving.

For example, suppose a queue must keep every job claimable during a rolling
rename of `pending` to `ready`. A backfill can miss a later write of
`pending` by an old producer. Derive the order from the reader. Make the existing
atomic claim accept either spelling before enabling new writes. Keep that
ability on every supported rollback path, or defer switching writers. Retire
the old spelling once no old jobs remain and no writer, replay or rollback
can recreate them. With all clients stopped and no replay or downgrade, one
atomic conversion may suffice.

### Which decision can disappear?

An editor may publish only the exact revision a reviewer approved. A new
editing command forgot to clear the document's `approved` flag. Adding a
reset fixes that command. Why can editing decide what the reviewer approved?
Bind approval to the immutable revision. Publish that same revision after
checking its approval. An edit creates a fresh revision, so even an edit
between check and publication cannot substitute unreviewed text. If the
reviewer can revoke approval independently, the revision alone cannot settle
that question. Enforce revocation at the required publication boundary.

### One decision before the caller knows enough

Three technicians A, B and C can each take one call. Call 1 needs A. Call 2
can use B or C. Only after dispatch 2 does the customer choose a last call
requiring B alone or C alone. Each itinerary has a complete schedule. At
call 2 we must still have **both** B and C free afterward. Neither dispatch
works. Accepting the three-call promise already loses the guarantee.

Derive the interface backward. Group unfinished itineraries by the call
visible next. Offer a technician now exactly when eligible and removing them
leaves at least one workable dispatch for **each** such group. Finished
itineraries need nothing further. Dispatch consumes the technician and returns
the remaining possibilities on which to repeat the operation. Each step
shortens the itineraries. The customer can choose any covered continuation.

Allow a fourth technician D on call 2 and the operation forces D. Reveal the
last requirement before dispatch 2 and the original three suffice. If dispatch
can fail after consuming capacity, use the capacity actually left. An unknown
outcome needs a move safe in both cases or timely reconciliation. The same
reasoning can yield a single field, a different ordering, or deletion of a
premature choice. No general planner or additional receipt is required.

### Constructive repertoire

Select a native move from the unsupported premise (not a checklist or quota):

| Premise to establish | Native construction | Deciding countercase |
|---|---|---|
| Value determined by another fact | Derive via that fact's owner instead of a second stored setting | Equal current values carry different required history or future behavior |
| Only certain states or sequences valid | Tagged cases and owner-controlled transitions carrying needed state | Alias revives consumed state, or protocol forbids a required retry |
| Postcondition and progress required | Invariant, preserving step, and well-founded decrease or progress argument | Invariant holds while execution stalls, overflows, or skips work |
| Recursive cases and combination | Native fold or interpreter with justified primitive & composition laws | Cases work alone but composition duplicates, drops empty, or reorders effects |
| Judgment survives phase/representation change | Preserve authoritative facts across phases; instantiate rather than guess | Both phases pass locally while a required distinction or continuation fails |
| Intermediate exists only for one observation | Compute directly, fuse traversal, or scope production to consumption | Sharing, identity, replay, early exit, or resource bounds need it |
| Complex search yields checkable witness | Untrusted producer plus small, independently justified admission checker | Producer and checker share a false premise; sound rejection ≠ search progress |

For quotienting or conservative approximation, justify total interpretation,
violation reflection, exclusion, and required-valid preservation separately
(disclosing excluded optional safe behavior). When native closed surfaces do
not establish route or migration completeness, derive predecessor/successor
topology independently of any candidate-authored list and account for every
migrated, privatized, derived, retired, or residual path.

No finding, advance alternative, or completed diagnosis is required to begin;
no separate report packet is required.

## Construction rules

- **One authority per fact.** Derive views and incremental caches from the
  authority; keep history separate from live state, predictions from recorded
  outcomes, and independent oracles from production decisions.
- **Account for every admitted input to rest.** Do not lose or duplicate work.
  Provide an ordinary path to rest (nothing owed) via interface transitions,
  completion, time, specified faults, or restart—never manual data repair.
- **Preserve meaning across boundaries.** Carry identity, lifetime, wire
  spellings, and compatibility; a reference is valid only where its receiver
  can resolve it against the right state.
- **Retire displaced compensators.** Remove redundant production checks once a
  construction discharges them; keep a second production check only for a
  distinct obligation or justified [defense/observation role](../reduce/SKILL.md#check-duties).

## Simulation-first correctness

Reviews and example tests sample traces. Stateful and concurrent laws quantify
over them. A sequence law depends on the order of operations, even when all
state is in memory. Classify changed software by its actual properties and tier
verification proportionally (docs-only changes need no classification).

- **Tier 1 — Core stateful/concurrent systems & state-machine changes:** The
  Goal builds or materially changes durable state (data outliving a run and
  read back later), concurrency/actor interleavings, retry/restart/recovery/replay,
  clocks/deadlines/schedules, coordinated external effects or state-machine
  transitions, including purely in-memory protocols. Exercise the affected
  real paths with the smallest simulator that covers their laws and sources
  of nondeterminism. Required construction elements:
  - **Executable laws & two-way coverage:** Each trace-dependent law is an
    executable check carrying its accepted-source citation (and construction
    rule if applicable); sequence laws are checked by property tests. Every
    binding law is covered, and no gating check lacks source authority.
  - **Lifecycle tables:** Each stored-state machine declares its states,
    ordinary transitions, enabling conditions, and source-cited obligations,
    with a mechanical rest-reachability check (compile-time where supported),
    observed-transition membership in simulation, and proof that real code
    implements the relied-on exits and feasible guards.
  - **Deterministic simulator over real code:** One seed controls all
    nondeterminism (time, RNG/hash seeds, actor scheduling, external service
    fakes checked against real contracts, and filesystem/disk fault seams when
    power-loss/torn-write durability is required; run embedded storage for real
    in per-run scratch). Replaying a seed reproduces the exact event trace;
    safety laws run after every event; required progress is checked under
    source-stated fairness/drain assumptions (without inventing forced timeouts
    for source-permitted waits; idle recurring schedules are at rest). Pin every
    failure as seed + recorded trace; sweeps record seeds, generator version,
    and produced event kinds.
  - **Optimization oracles:** Keep the slow, obviously correct counterpart as
    an independent oracle sharing none of the optimized deciding logic.
- **Tier 2 — Scoped localized changes in stateful codebases:** The Goal changes
  pure/deterministic logic or an isolated seam inside a stateful repo without
  altering durable formats, concurrency, recovery, or state-machine transitions.
  Require property tests for sequence/pure laws, targeted negative-control
  regressions, and fault injection at touched effect seams. Run the applicable
  repository simulator when one exists and extend it as needed. For a confirmed
  sequence defect in stateful or concurrent software, exercise the affected real
  code in a deterministic simulator and calibrate the property generator as
  well. If needed, build the smallest simulator that runs those paths, controls
  their nondeterminism, and checks the affected laws. One run can satisfy both
  obligations when the simulator drives the property generator through admitted
  operation sequences on real code and checks the affected laws. Never silently
  downgrade a Tier 1 change to Tier 2.
- **Tier 3 — Pure libraries & one-shot fail-fast tools:** Property-based tests
  with two-way law coverage, domain/boundary generators, and optimization
  oracles. One-shot tools also inject failures at every effect seam to confirm
  errors are reported and leave no partial state a later run reads.

On the exact candidate, replay applicable pinned seeds and traces and run a
fresh sweep in each required simulator. Record the seeds, generator version,
and event kinds that exercised the changed code. A sweep is incomplete if it
misses an event kind the changed code handles within the accepted fault and
behavior scope.
Event-kind coverage alone does not establish coverage of the combinations,
ordering, or timing a law depends on.

An optional **executable behavioral model** (e.g., Quint) may explore abstract
state transitions to resolve design uncertainty. Required real-code simulation
still applies. Keep sampling, bounded search, exhaustive checking, and induction
distinct and verify correspondence to real code. In `analyze`, classify and judge
against these rules without building or mutating.

## Proof acceptance

Required verification gates local completion and reviewability on the exact
delivered head; only the user may reduce accepted verification requirements.
Track each required check's command, mode, inputs, candidate, and terminal
result in the proof inventory.

For continuing obligations that require executable evidence, keep the checks
in the repository's verification path and confirm they run there.

Before realizing a candidate, pick an exact-head verifier and discriminator.
Observe the result when the caller relies on it, before later mutation or
serialization can erase the distinction. In simulation vary hidden facts
behind the same visible history. Let the oracle see the full trace while
the implementation sees only what the contract reveals at each step.
Probe the last safe choice as well as the eventual result.

1. **Sufficiency:** Challenge the implication from mechanism to required
   outcome across shortcuts, error paths, refusals, and permitted continuations.
2. **Distinction:** Ensure summaries, caches, or views never merge cases that
   need incompatible decisions under a permitted continuation
   ([determination](../universalist/references/claim-appropriate-proof.md#determination-before-cancellation),
   [countermodels](../universalist/references/domain-algebra/property-test-derivation.md#test-whether-the-laws-specify-the-intended-behavior)).
3. **Composition & correspondence:** Verify assembled meaning under permitted
   callbacks, handlers, replayed effects, [resource boundaries](../universalist/references/resource-sensitive-effects.md),
   and [actual execution handlers](../universalist/references/syntax-semantics-pivot.md#from-construction-rules-to-interpretation)
   ([claim-directed correspondence](../universalist/references/claim-appropriate-proof.md#claim-directed-correspondence)).

**Anti-weakening diff audit:** Before accepting validation for completion or
reviewability, inspect the base-to-candidate diff, check selection, and the
campaign's accumulated source-entailed behavioral discriminators for deleted
tests, weakened assertions, skipped checks, or reduced coverage (including your
own edits and reverted candidates). Replacing or reverting a failed candidate
may drop assertions coupled only to its abandoned representation, never a
source-entailed behavioral discriminator it already established. Require
preserved/stronger proof, a source-grounded oracle correction with independent
evidence, or explicit user authority.

## Comments in code

Do not write explanatory comments in source code, tests, or examples (inline,
block, docstrings, or optional API docs), including in delegated edits. Express
intent through precise names, types, ownership, and operations; never add
abstractions or extra doc files merely to avoid a comment. Reserve comment
syntax for mandatory legal notices, required machine directives, and
documentation explicitly required by the accepted source or user. Preserve
unrelated existing comments and check added comments during diff inspection.

## Realization and common proof obligations

One operation realizes a selected construction (initially or as a successor).
Local experiments require mutation authority outside an open review epoch and
earn no review or completion credit. Every realized candidate must establish:

- required relationships realized, required-valid behavior preserved and
  every admitted transition leaves a way to fulfill what remains under the
  accepted progress and failure assumptions;
- current accepted witnesses addressed and supported causal families covered at
  the declared claim strength (finite exhaustive or justified open-domain
  generator + preservation; never turn containment into silent elimination);
- required verifiers, applicable Tier 1–3 checks, and sibling/domain
  discriminators passed on the exact candidate;
- all sanctioned producers, consumers, transitions, aliases, lifetimes, and
  bypasses accounted for without relying solely on a candidate-authored list;
- all correctness-bearing Git deltas authorized and displaced compensators
  retired or justified.

## Construction Working Set

Carry the Goal, source binding, exact base/head, construction, witnesses and
provenance, [attempt history](recurrence.md#progress-before-another-iteration),
proof inventory, retirements, residuals, and dormant restrictions across
delegation, resumption, and compaction. Preserve effects already incurred,
pending outcomes and who can act next. Try the recipient's next operation
using only what crosses the handoff and what they can recover in time.
Before dropping a check or record, reconstruct the decision it supported.
Can they make every promised choice, or one safe choice if that is all
the Goal asks? Follow the result through the next handoff too. Reuse
proof only where its premises still hold. Recover or reopen just the
dependent work when they change.

Keep disposable probes, reproduction scripts and optional working-set checkpoints
outside the target repository (never inside the Git tree) so test discovery,
uncommitted-diff reviews, and compaction or quota handoffs stay unpolluted
without losing credit.
Preserve reusable consequences through
[Learnings](../learnings/SKILL.md#decision-before-retention) after finishing
object-level work.

## Completion

Before the first publication effect, reconcile the Goal's exposure and
ordering constraints with [Ship](../ship/SKILL.md). If review must precede
exposure and the route cannot do that, resolve the conflict before pushing.
Distinguish the public, locally proved and converged heads when they differ.

`implement` ends when the exact head fulfills the Goal, required validation
(including applicable [re-injection](counterexamples.md#re-inject-confirmed-defects))
has passed, no accepted liability or unauthorized strengthening remains, and
claims and residuals match the evidence. Bare `$actuating`
continues directly through [Ship](../ship/SKILL.md) and
[review-closeout](review-closeout.md) without pausing for approval merely
because the first implementation exists. Read [closure.md](references/closure.md)
for publication-bearing or closeout terminal judgments.
