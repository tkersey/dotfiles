# Construction and acceptance

Use the applicable sections for implementation, source-bound analysis, verification,
resumption, or local completion. These are the construction and acceptance rules;
review execution belongs to [review-closeout.md](review-closeout.md).

## Source binding

Derive the Goal directly from the current accepted specification or direct user
instruction; read the exact source, not just a prior summary. Preserve required
outcomes, non-goals, hard constraints, compatibility contracts, permitted breaks,
and migration obligations. Bind repository, immutable base, and authorized path
scope; an implementation or plan cannot silently broaden them.

Separate required deliverables and source-fixed architecture from preferences,
examples, and proposed means. Do not promote a suggested mechanism into a law or
demote an explicit requirement. Source binding records obligations; Actuating
chooses source-permitted means. A plan, review, or prior implementation cannot
broaden source authority.

When a restriction excludes a material alternative, recover its accepted authority.
An agent-selected boundary remains revisable unless the accepted source adopted
it. When that authority cannot be recovered or adoption is unclear, keep the
restriction binding and report it as unresolved. An unavailable capability
constrains current execution; it does not make an authorized capability change
inadmissible. Reconsidering a restriction grants no additional effects or resources.

Keep semantic requirements distinct from execution authority. Bind mutation,
validation, publication, and review posture to the accepted source and selected
route; permission to work neither authorizes every effect nor proves completion.
For each required law, retain applicability and its deciding observation. If that
observation cannot be identified or required authority is missing, block only the
dependent action or claim; continue independent authorized work.

Before affected mutation, refresh these bindings when the source, authority,
scope, compatibility, or required observations change. Have `$review-fold`
reclassify all available applicable findings and failures against the refreshed
Goal; preserve unresolved evidence and original provenance rather than erasing it
or inventing continuity. Existing review-epoch and proof-invalidation rules apply.

Reuse an adequate binding in the Working Set and existing downstream owner formats.
No separate skill invocation, mandatory Goal Contract packet, durable record, or new
identity is required. A summary or digest never replaces the source or proves completion.

<a id="initial-construction"></a>

## Construction decision

**What must someone be able to accomplish?** Derive the simplest account of
the result from the [accepted source](#source-binding). Keep the accepted
Goal, required observations, and effect authority fixed. If the obvious
computation is too costly, use its meaning to derive one that fits.

**Which states must we handle?** Before adding compatibility or recovery
logic, persistent state or a restriction, trace the state to a supported
producer, existing data or an external input. What must the next caller
be able to do? Distinguish successful recovery from safe rejection. A
removed writer or an unreleased format alone cannot retire a promise.
Could preventing the state at its origin satisfy every required use,
including obligations to existing data?

If the answer changes the design, resolve it from the accepted source
and actual callers first. If only the user can decide, present the shared
choice and its consequences once for the affected cases. Preserve existing
obligations meanwhile. Reuse the decision until its premises change.

**What operations would make that result follow?** Use [`$universalist`](architecture.md)
to characterize the abstraction by its uses. Show how to realize every
required use within the constraints and why every admitted composition
honors the contract, including on failure and through later use.

For example, what may a running computation forget? For exact results, two
histories can share a state only if no permitted continuation needs to tell
them apart, given what remains recoverable. That question can determine the
state and its update together. When a [universal property](../universalist/references/claim-appropriate-proof.md#universal-witness-contract)
determines a construction, realize it in the simplest native form. Demand
uniqueness only when the claim requires it.

**What can the caller take for granted?** Challenge the design with [all
applicable counterexamples](counterexamples.md#compile-the-first-loss-of-guarantee).
Could every local guarantee hold while the intended use still fails?
Reconsider whatever assumption makes that possible.

Prefer operations that give callers the guarantee by ordinary use. Try a
representative use or extension allowed by the source. What must the caller
still know, coordinate or prove? If every caller needs the same precaution,
can the operation make the mistake impossible?

**What keeps the parts in agreement?** When a counterexample first exposes
a dependency between independently maintained decisions, derive what must
agree across the full range of required uses. Vary one side as the source
permits while keeping the local guarantees true. Could another operation or
history reproduce the failure? Would a shared helper still have to predict
what the consumer needs?

Reconsider who can guarantee the relationship. Can we remove the dependency
or derive one decision from the other? If the choices must remain separate,
where can we enforce their agreement? Preserve independent checks.
Leave decisions that need current facts with whoever can observe them and
act at the required time. A direct correction can suffice when it establishes
the relationship across the required uses. Compare the full cost, including
work moved elsewhere.

Use this decision for initial work and every substantive return to construction.
Each entry route retains its evidence, admission, recovery, freeze, and
review-credit rules. No finding, advance alternative, or completed diagnosis
is required to begin. No fixed order of inquiry or separate report is required.

## Construction rules

Choose representations by the obligations they discharge. These rules guide
construction. Only a binding law can make a violation a defect.

- Give a fact one meaning. Derive its views, including incremental results,
  from its authority. Keep history distinct from live state, predictions from
  recorded outcomes and independent evidence from production decisions.
- Account for every admitted input through its required outcomes, without
  losing or duplicating work. A state is at rest when it owes nothing.
  Provide a path to rest by ordinary transitions through the interface,
  completion, time, specified faults or restart, under the required
  assumptions. Manual data repair is no exit.
- Across boundaries, preserve the meaning the receiver needs, including
  identity, lifetime and compatibility. Honor required wire spellings.
  A reference only works where the receiver can resolve it against the
  right state.

Retire displaced checks and compensations. A second production decision
needs a distinct obligation or a justified [defense or observation role](../reduce/SKILL.md).
Preserve independent oracles.

## Simulation-first correctness

Reviews and example tests sample traces; the laws of stateful or concurrent
software quantify over them. A law is trace-dependent when its truth depends on
one of the properties listed below: state that outlives a run, the interleaving of
actors, retry, restart, recovery, or replay, time, or the outcome of an external
effect. A law that depends only on the order of operations on in-memory state is
a sequence law; property tests that generate operation sequences check it,
wherever the code lives. Classify each program or library the Goal builds or changes; a Goal
that changes no program or library, such as documentation alone, needs no
classification. It is stateful or concurrent when it has any of:

- durable state: data that outlives the process that wrote it and that a later
  run, or another actor of the same software, reads or relies on;
- concurrency: actors such as threads, tasks, processes, or peers whose
  interleaving can change an observation;
- retry, restart, recovery, or replay of an input;
- time: clocks, deadlines, timeouts, or schedules;
- external effects whose outcome later behavior depends on: calls or writes
  outside the process that can fail, stall, repeat, or reorder, when the software
  retries them, resumes after them, re-runs idempotently over them, compensates
  for them, or coordinates with other actors through them.

Daemons, runtimes, stores, schedulers, and protocols qualify. Software with none
of these, such as a parser, codec, or in-memory data structure, is a pure library.
So is a one-shot tool whose effects only fail fast: on failure it reports and
exits, leaving no partial state that a later run reads, and its outputs are its
result rather than state it reads back, such as a formatter or an artifact
generator. A tool that resumes, retries, syncs, caches, or keeps a state file is
stateful. Classify by these properties, not by repository, language, or size.
[Recurring sequence- or trace-dependent findings](recurrence.md#progress-before-another-iteration)
require reassessing the applicable generator or oracle and this classification.
Input order alone does not establish any of these properties: a pure library's
property tests can generate operation sequences. Reclassify it only when the
evidence establishes a listed property that its earlier classification missed.

For stateful or concurrent software, the construction includes:

- **Executable laws.** Each invariant is a function that tests and the simulator
  call. It carries, as data, the accepted-source location it encodes, such as a
  requirement clause or user instruction, or the construction rule it enforces,
  and its failure report names it. A construction-rule assertion that gates code
  also cites the required source law it protects and the conditions under which
  violating the rule breaks that law. A rule alone grants no gating authority.
- **Two-way law coverage.** Every trace-dependent law in the
  [source binding](#source-binding) is cited by an executable law the simulator
  checks, and every sequence law by a property test. Every executable law that
  gates code cites a binding law; a construction-rule assertion also names the
  [construction rule](#construction-rules) it enforces. A binding law without a
  check is missing required verification. A law that cites no binding law cannot
  gate the code: it either reveals a binding law to add from the source or remains
  a diagnostic without source authority. Where the accepted source has stable
  clause identifiers in the repository, make this check executable. Coverage shows
  that each law is checked, not that its check is adequate;
  [re-injection](counterexamples.md#re-inject-confirmed-defects) calibrates that.
- **Lifecycle tables.** Each stored-state machine has an explicit table of its
  states, [ordinary transitions](#construction-rules), and enabling conditions.
  Each state's pending obligation cites the binding law that creates it; that law
  is the source law the rest-reachability check protects. A mechanical check, at
  compile time where the language allows, establishes that every state reaches
  rest through ordinary inputs under the stated source-required environment
  assumptions. The simulator asserts that every transition it observes is in the
  table. This checks observed membership only; it cannot establish that a
  declared exit is implemented or its guard can be satisfied. Under
  [proof acceptance](#proof-acceptance), establish that the real code implements
  the exits and feasible guards on which the reachability check relies. Reuse
  adequate native evidence or a shared authoritative representation of table and
  implementation. Reachability establishes a possible exit; required eventual
  progress needs the separate check below.
- **A deterministic simulator over the real code**, as specified below.
- **Oracles for optimizations.** Every optimization the Goal builds or changes
  keeps its slow, obviously correct counterpart as an oracle, compared on the
  required observations in tests and in the simulator. The oracle shares none of
  the deciding logic it checks:
  [shared production logic cannot certify itself](verification.md#construct-the-necessary-work).

From one seed, the simulator runs the system's real code, such as its application,
drivers, and daemons:

- It owns every source of nondeterminism that code consumes: time, randomness
  (including runtime-seeded hashing), the scheduling of runnable actors, and
  services outside the software. Run embedded storage code, including an
  in-process database engine, for real in a per-run scratch area. Control its
  filesystem or disk seam when source-required faults include lost unsynced
  writes, torn or reordered writes, or power loss. Keep the real storage
  implementation above that seam; a process restart with surviving operating
  system caches does not establish power-loss durability. Choose the seam by the
  required fault model, not process placement alone. A service in another process,
  including a database server, is faked at its client seam; each
  fake produces the failures, delays, duplicates, reorderings, and isolation
  behavior its contract allows, checked against the real service. A fake that
  cannot produce a permitted behavior hides that behavior's defects.
- It chooses every interleaving and disturbance from the seed: restarts, replays,
  and faults, plus the other disturbances the requirements say the system
  survives, such as clock regression, configuration changes, or handoffs between
  owners. Running one seed twice yields the same event trace.
- It checks safety laws after every event. Check required progress under the
  source-required assumptions about future inputs, dependency availability,
  recovery, and scheduling fairness. State and realize those premises in the
  generated continuation. When the source requires admitted work to drain under
  those conditions, stop new admissions, supply the required outstanding inputs,
  settle faults as specified, and advance fake time through the relevant
  deadlines; check that the admitted obligations reach rest. A source-permitted
  wait for approval, a future input, or an unavailable dependency is valid while
  its progress premise is absent. Do not invent a timeout or terminal disposition
  to force it to rest. Also exercise the continuation where that premise holds,
  so a missing required exit still fails. An idle recurring schedule is at rest.
- It pins each failure as its seed and recorded event trace. The trace replays as
  a regression even after a generator change alters what the seed produces.

Pure libraries use property-based tests of their laws, with the same two-way
coverage against the binding, generators that reach the source domain and its
boundaries, and the same optimization oracles. A one-shot
tool also injects a failure at every effect seam and checks that the failure is
reported and leaves nothing a later run reads.

These are required verification under [proof acceptance](#proof-acceptance), and
only the user can reduce them. The laws, lifecycle checks, oracles, property tests,
and the simulator's pinned seeds and traces plus a sweep of fresh seeds belong in
the proof inventory that makes a head reviewable. Record each sweep's seeds,
generator version, and the event kinds it produced; a sweep that never produces an
event kind the changed code handles is incomplete. A sweep samples traces; keep it
distinct from exhaustive checking under the
[behavioral-model evidence rules](references/counterexample-guided-normalization.md#executable-behavioral-models).

When no simulator exists, build the smallest one that runs the real code paths the
Goal builds or changes, owns the nondeterminism those paths consume, and checks the
laws the Goal establishes or could break; grow it through
[re-injection](counterexamples.md#re-inject-confirmed-defects). A changed module
with no trace-dependent law, such as a string helper or an in-memory deque inside
a daemon, keeps its ordinary tests, with property tests for its sequence laws, and
runs in the simulator as real code; an in-memory module with one, such as an index
or cache that must agree with its source across restarts or interleaved writers,
has that law checked there. For a confirmed sequence defect inside stateful
software, [re-injection](counterexamples.md#re-inject-confirmed-defects) still
requires the simulator. Its seed can drive the property generator through the
real module's admitted inputs and check the sequence law there. One run can
serve both obligations when it satisfies both. Seams the simulator
needs are part of the construction; a seam outside the authorized path scope is a
[source-binding](#source-binding) blocker, not license to broaden that scope. The
simulator drives the real code, so it is not the optional
[executable behavioral model](references/counterexample-guided-normalization.md#executable-behavioral-models),
which abstracts the code. In `analyze`, classify and judge against these rules
without building, extending, or running mutating controls.

## Proof acceptance

Required verification gates completion. Every required check must finish
successfully against the delivered state before you declare the work passed,
verified, or complete. Stopped, interrupted, timed-out, missing, or inconclusive
results leave verification outstanding. Resume or rerun the check; if blocked,
report the blocker and incomplete status. Do not silently waive a check,
substitute narrower evidence, or treat absence of a failure as success. Only the
user can authorize reducing the accepted verification requirement.

Keep each required check's command, mode, inputs, candidate, and terminal result
in the existing proof inventory. Collect the terminal result of a still-running
check; an observation timeout does not stop its execution. A skipped required
check or a successful result for a different candidate or required mode does not
discharge the obligation. Apply this rule to delegated checks and review-reported
validation as well as parent-run checks.

Before realizing a selected candidate, choose the exact-head verifier and a
source-supported discriminator or decisive argument. Selection does not
demand a finished causal account before authorized exploration. Bind the
Goal, base, head, construction, proof inventory and publication state at
entry and on material change.

**Does the guarantee suffice?** [Challenge the implication](references/counterexample-guided-normalization.md#challenge-the-sufficiency-of-a-local-guarantee)
from the mechanism to the required outcome before realization. Establish the
conditions for granting or withholding a fact, authority or effect across its
domain and lifetime. Cover shortcuts, error paths and permitted continuations.
What justifies each refusal? Preserve the nearest required success and
distinguish genuine uncertainty. When reach is in doubt, vary the deciding
premise beyond the report while keeping local checks true. Reuse decisive
native evidence.

**Can the implementation tell the difference?** For a summary, recovered
witness or compared view, can cases that look alike still require incompatible
decisions under a permitted continuation? Account for lawful recovery. Keep
or recover the distinction, move the decision or remove the dependency.
Preserve every required distinction, including independent history and
evidence. Use [determination](../universalist/references/claim-appropriate-proof.md#determination-before-cancellation)
and [countermodels](../universalist/references/domain-algebra/property-test-derivation.md#test-whether-the-laws-specify-the-intended-behavior)
when uncertain. A failed implication can expose a proof gap alone.

**Does it hold together?** For replacement, composition, reordering, sharing
or deletion, establish the required meaning of each primitive and the assembled
result under source-permitted inputs, callbacks, handlers and continuations.
Preserve joint observations in their shared context, including any observable
difference between a captured value, a fresh effect and a replayed response.
Matching types or isolated results cannot establish interchangeability.
Check which premises other edits change and re-establish only affected
arguments. Reuse of reasoning transfers no completion credit.

For partial evidence, vary unrelated observations while holding a condition's
deciding facts fixed. Check the condition and its contribution independently
of the enclosing result. Respect admission, identity, time and authority.
For separately owned resources establish [effect boundaries](../universalist/references/resource-sensitive-effects.md)
through failure and recovery. Establish information independence separately.

Connect [construction rules to actual handlers](../universalist/references/syntax-semantics-pivot.md#from-construction-rules-to-interpretation)
through compilation and erasure. Use [claim-directed correspondence](../universalist/references/claim-appropriate-proof.md#claim-directed-correspondence)
for unresolved transfer to execution and an [executable model](references/counterexample-guided-normalization.md#executable-behavioral-models)
when it supplies otherwise missing deciding evidence.

Keep distinct executable evidence for continuing obligations in the repository's
verification path. Confirm it runs. Combine witnesses of the same relationship
into a property, table, generator or native argument where adequate. Preserve
named inputs, sensitivity to each distinct failure, valid controls and independent
observations. A reference path is authoritative only where the source requires
its behavior. Could replacement fixtures or execution paths pass while missing
a violation their predecessors caught? Preserve the deciding evidence even
when assertions are unchanged. Disclose coverage reductions.

Before accepting validation for local completion or reviewability, inspect the
base-to-candidate diff and actual check selection for deleted tests, weakened
assertions, skipped checks, or reduced coverage, including changes made directly
by Actuating. Map each affected check to its source-backed obligation; require
preserved or stronger proof, a source-grounded oracle correction with independent
evidence, or explicit user authority retiring the obligation. A passing weakened suite
cannot discharge an unchanged requirement. Keep unexplained proof loss unresolved
and block only dependent completion or reviewability. Reuse the existing proof
inventory; no separate critic, packet, or review stage.


## Comments in code

Do not write explanatory comments in source code, tests, or examples, including
inline/block comments, docstrings, and optional API documentation. Apply this rule
to delegated implementation work.

Express intent through precise names, types, ownership, and operations; enforce
invariants in the construction. The absence of comments is not correctness evidence.
Do not add abstractions or documentation files solely to avoid a comment.

Reserve comment syntax for mandatory legal notices, required machine directives,
and documentation explicitly required by the accepted source or current user.
Preserve unrelated existing comments. Check added comments against this rule
during the existing diff inspection.

## Realization and common proof obligations

There is one operation: realize the selected construction, initially or as a
successor. Selection states an intended mechanism and falsifier; acceptance
requires the actual exact-head code.
Local experiments may occur only with mutation authority and outside an open
review epoch. They are not reviewable, publishable as complete, or proof by intent.

Every initial construction and correction must establish the applicable obligations:

```text
required relationships realized and required-valid behavior and observations preserved
current accepted witnesses addressed when present
supported causal families covered at the declared claim strength when present
required verifiers and required sibling/domain discriminators completed successfully on the exact candidate
all relevant sanctioned producers, consumers, transitions, and bypasses accounted for
admission and permitted operations enforce the required law in the declared domain
proof authority, inputs, domain, and public claim agree
all correctness-bearing Git changes have accepted authority
displaced primary compensators retired or justified by distinct obligations
complete Goal-required proof inventory on the exact candidate
```

For an invariant-style safety law, establish valid admission, preservation under
permitted operations, implication of the law, and closure of sanctioned escapes.
Cut coverage proves passage through an owner, not preservation afterward. Account
for aliases, lifetime, interleavings, and externally visible effects when implicated;
transient invalidity must not escape its owning transition. Required progress and
trace behavior need their own arguments; disabling all operations is not success.

Prove every applicable changed-boundary obligation using the strongest adequate
repository-native evidence. A closed construction/operation surface can establish
coverage directly; an opaque type name or passing build alone cannot. Where route
or migration coverage remains unestablished, use the source-derived topology proof
in [counterexample-guided-normalization.md](references/counterexample-guided-normalization.md).
Never derive the verification domain solely from the candidate's asserted list.
New unaccounted sanctioned paths invalidate coverage under either representation.

For finite domains, complete claims need exhaustive coverage or a justified
construction proof. For open domains, they need a justified generator and
preservation argument. Samples, sibling tests, and clean reviews are falsification evidence, not universal proof.
Otherwise report the explicit bounded domain and residuals; never silently turn
containment into elimination or weaken required behavior to obtain a green result.

`isolated-restoration` and `construction-normalization` may describe the actual
delta afterward. They are not pre-mutation certificates or different proof bars.
A changed owner, cut, carrier, interpretation, topology authority, proof universe,
or claim strength cannot be hidden in a batch labeled restoration. A public claim
correction retains its own authority and closure consequence. Unknown evidence
means investigate or block the affected claim, not invent a digest or a rewrite.

## Construction Working Set

Carry the user's required capability, its [source](#source-binding), domain,
required-valid behavior and deciding evidence or uncertainty through selection,
delegation and resumption, including compaction. Closing a finding or finishing
a subtask cannot retire the enclosing obligation.

Keep the current head, construction, witnesses and their provenance, causal
account, [attempt history](recurrence.md#progress-before-another-iteration),
proof, migrations, retirements, residuals and pending work in the existing
thread or accepted specification. Retain independently useful evidence even
when its associated allegation fails. Preserve the meaning, authority and
conditions of restrictions, including dormant ones. A summary cannot create
authority. Credit resets leave evidence intact.

**Could a later decision depend on what you are about to forget?** Keep
the distinction or a way for the next agent to find the actual evidence
within its access and budget. An existing binding can suffice. Naming an
owner alone cannot. Carry irreplaceable facts directly. Drop redundant
copies only when all retention and evidence needs survive.

At the decision, check that the evidence establishes the outcome for the
required subject, scope, mode, authority and freshness. Reuse what still
holds. Recover missing evidence or lawfully establish a new witness. A new
check or review counts only as itself. Never repeat a pending or uncertain
effect to determine whether it happened. Leave unsupported judgments open
and continue independent authorized work.

Preserve reusable consequences through [Learnings](../learnings/SKILL.md#decision-before-retention)
with the premises and evidence needed for reuse. Respect authorization for the
write, audience and lifecycle, including review freezes and publication.
If retention fails, preserve material recovery references in an authorized
handoff. No separate store, packet or gate.

## Completion

`implement` stops at local completion, not publication or review convergence.
Local completion requires the accepted Goal realized on the exact head, its
complete required validation, no unresolved accepted liability or unauthorized
strengthening, and honest claim strength and owned residuals. Do not claim an
experiment or an incomplete proof as complete. Read [closure.md](references/closure.md)
when deciding a publication-bearing or review-closeout terminal state. State the
law attempted, the conclusion established by the actual construction and evidence,
and its limits. A narrower supported claim does not complete a broader accepted Goal.
An explicit limitation or owned residual cannot discharge required verification;
apply [proof acceptance](#proof-acceptance) before any completion claim.

Bare Actuating continues through authorized Ship and review-closeout; do not
stop for approval merely because the first implementation exists. Missing
information, evidence, or authority blocks only its dependent action or claim;
continue independent authorized work. Complete the object-level task before
optional learning or memory capture.
