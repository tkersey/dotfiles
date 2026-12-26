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

Use this single decision for initial work and every substantive successor:

1. **Purpose:** *What must someone be able to accomplish?* Derive the simplest
   account from the accepted source. If the obvious computation is too costly,
   derive a faster equivalent from its meaning.
2. **Reachable states & existing data:** Trace every state, fallback, or
   compatibility branch to a supported producer, existing data, or external
   input. Distinguish successful recovery from safe rejection. Ask whether
   preventing an invalid state at its origin satisfies every required use
   (including existing data). If only the user can settle a shared policy
   choice, present it once with consequences and preserve existing obligations
   meanwhile.
3. **Operations & universal structure:** Use [`$universalist`](architecture.md)
   to characterize the abstraction by its uses. Show why every required use is
   realizable and every admitted composition honors the contract, including on
   failure and later use. For exact results, two histories may share a state
   only if no permitted continuation needs to distinguish them given what
   remains recoverable.
4. **Caller guarantee:** Challenge the candidate with [all applicable
   counterexamples](counterexamples.md#compile-the-first-loss-of-guarantee).
   Try a representative use and allowed extension: if every caller must take
   the same precaution, make the mistake impossible in the operation itself.
5. **Agreement across independent decisions:** When a failure exposes a
   dependency between independently maintained decisions, vary one side as the
   source permits while keeping local checks true. Remove the dependency or
   derive one decision from the other; if separate choices must stay, enforce
   their agreement while preserving independent checks and letting live
   observers decide facts that depend on current state.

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

Reviews and example tests sample traces; stateful and concurrent laws quantify
over them. Classify changed software by its actual properties and tier
verification proportionally (docs-only changes need no classification):

- **Tier 1 — Core stateful/concurrent systems & state-machine changes:** The
  Goal builds or materially changes durable state (data outliving a run and
  read back later), concurrency/actor interleavings, retry/restart/recovery/replay,
  clocks/deadlines/schedules, or coordinated external effects (daemons,
  runtimes, stores, schedulers, protocols). Required construction elements:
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
  regressions, and fault injection at touched effect seams. If a simulator
  already exists in the repo, run and extend it; do not build a brand-new
  full-system simulator from scratch for an unrelated local fix. Never silently
  downgrade a Tier 1 change to Tier 2.
- **Tier 3 — Pure libraries & one-shot fail-fast tools:** Property-based tests
  with two-way law coverage, domain/boundary generators, and optimization
  oracles. One-shot tools also inject failures at every effect seam to confirm
  errors are reported and leave no partial state a later run reads.

An optional **executable behavioral model** (e.g., Quint) may explore abstract
state transitions to resolve design uncertainty, but never substitutes for Tier
1 real-code simulation; keep sampling, bounded search, exhaustive checking, and
induction distinct and verify correspondence to real code. In `analyze`,
classify and judge against these rules without building or mutating.

## Proof acceptance

Required verification gates local completion and reviewability on the exact
delivered head; only the user may reduce accepted verification requirements.
Track each required check's command, mode, inputs, candidate, and terminal
result in the proof inventory.

Before realizing a candidate, pick an exact-head verifier and discriminator,
and verify three questions:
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

- required relationships realized and required-valid behavior preserved;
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
delegation, resumption, and compaction. Before dropping detail, confirm the
next agent can recover deciding facts within its access and budget. Keep
disposable probes, reproduction scripts, and optional working-set checkpoints
outside the target repository (never inside the Git tree) so test discovery,
uncommitted-diff reviews, and compaction or quota handoffs stay unpolluted
without losing credit.
Preserve reusable consequences through
[Learnings](../learnings/SKILL.md#decision-before-retention) after finishing
object-level work.

## Completion

`implement` ends at local completion: Goal realized on the exact head, complete
required validation passed, no unresolved accepted liability or unauthorized
strengthening, and honest claim strength and residuals. Bare `$actuating`
continues directly through [Ship](../ship/SKILL.md) and
[review-closeout](review-closeout.md) without pausing for approval merely
because the first implementation exists. Read [closure.md](references/closure.md)
for publication-bearing or closeout terminal judgments.
