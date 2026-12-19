---
name: universalist
description: >-
  Recognize law-bearing structure and derive or assess simpler, adequate
  constructions using algebra and category theory. Use when designing, reviewing, or changing
  a data model, type, interface, state machine, or algorithm; when cases may
  share a construction; when merging, caching, retrying, undoing, or ordering
  must stay correct; when deciding what observations transformations preserve,
  who owns a decision or effect, whether effects commute or behaviors are
  equivalent; or when deriving laws, proofs, generalizations, or alternatives
  with different semantics. No bug, duplication, named boundary, or failed
  attempt is needed. Reuse adequate derivations. Not mechanical edits, unchanged
  checks, formatting, rebases, Ship, or Land.
---

# Universalist

**Generalize in the reasoning. Specialize in the realization. Prove the connection.**

<a id="boundary-decision-trigger-uni-boundary"></a>
<a id="common-path"></a>

## Generative common path

Explicit `$universalist` always activates. Use algebra and category theory when
the task needs semantic reasoning about behavior, representation, algorithms,
composition, observations, effects, ownership, or proof (`UNI-BOUNDARY`). Start
from a required use, a question about code, or an unexplained burden. Reuse
adequate derivations silently. Mechanical work needs no renewed inquiry.
Stay within the task's authority. A supporting contribution cannot select the
target, run experiments, mutate, or claim completion on its own.

**What formulation makes required behavior follow from the construction?
Could a different formulation eliminate a responsibility altogether?**
Treat model-owned carriers, operations, axes, interpretations, typed holes,
decompositions and proof strategies as hypotheses.
Preserve accepted requirements, source-fixed choices, authority, effects and
resource limits. Check the direction of a rule. Requiring every match leaves
nonmatches open unless another condition excludes them.

**What can vary independently? What must stay related?** For each decision
maker, hold their view fixed and vary the histories, replies and future
choices the contract still permits. Which use would distinguish cases the
design treats alike? Work back to the information needed when someone must
act. Preserve required observations and choices through every permitted
composition.
If a caller can [replace an internal stage](references/domain-algebra/algebra-driven-design.md#what-can-the-caller-replace),
hold the surrounding work fixed and vary the stage over the allowed choices.
Once the choice is fixed, what history do the remaining uses still need?

When rules meet, derive the
[mixed cases](references/domain-algebra/algebra-driven-design.md#when-rules-meet)
their separate checks leave open. Would a summary invent a forbidden combination
or lose a required one? Distinguish preserving every option from
providing one valid response.

For exact observations, preserve each required distinction. When one response
must serve every case behind a key, find a choice valid for the whole group
that preserves required progress. Pairwise agreement can miss a joint conflict.
If needed, refine the representation, recover the deciding fact lawfully
within budget, move the decision to an authorized owner who knows it, or
remove the need to distinguish the cases.

When the same occurrences must survive, [follow their matches](references/claim-appropriate-proof.md#which-matches-must-survive).
Can one assignment explain the overlapping observations and still respect
what earlier steps fixed? Allow consistent changes of private names.

**Who can choose, and when?** Distinguish a possible outcome, permission to
ask for it and a guarantee of obtaining it. For each guarantee, show a
strategy that works across the covered cases and replies using only the
information, authority and resources available at each decision. With
[separate decision makers](references/effects-and-coalgebras.md#separate-decision-makers),
their local strategies must work together. A successful run for each case
can require guessing.
For a later request, find one preparation that keeps all promised options
open. Respect environmental choices and permitted refusals.

**When do the alternatives coincide?** Look for a permitted difference or
prove why the distinction disappears for the required uses. Can that proof
remove stored information, coordination or repeated work? Check effects,
resources and rights separately where the proof leaves them open. Failure
to find a difference leaves the question open.

Use [continuations](references/effects-and-coalgebras.md#derive-state-from-continuations)
to derive state, [common choices](references/mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering)
to derive a local decision, [strategies](references/effects-and-coalgebras.md#who-can-choose-an-outcome)
to test a guarantee, or [chunk summaries](references/domain-algebra/algebra-driven-design.md#what-must-a-chunk-retain)
to justify discarding information. These techniques are optional. Compare
material alternatives under [consequential-boundary.md](references/consequential-boundary.md).
Prefer a native realization. Stop when a supported correspondence, adequate
incumbent or justified construction settles the question. When claiming a
[smallest design](references/mechanics/residuated-composition.md#how-many-keys-must-survive),
say what “smallest” means and prove it.

## Semantic-derivation trigger (`UNI-BOUNDARY`)

A distributed law, live boundary choice or fired invalidator warrants inquiry.
An accepted public interface can leave its algorithm, internal representation
or proof open. Do not wait for duplication, a failed ordinary implementation,
an identified owner, a typed hole, or an already-derived challenger.

Purely mechanical realization of a settled construction, unchanged checks,
formatting, review bookkeeping, rebasing, `$ship`, and `$land` need no renewed
inquiry. Judge by the unresolved semantics, independent of file type, diff
size or whether an edit is owner-local. Never invent work or a no-op receipt.

Subagent use follows the current session and applicable repository instructions.
When they authorize delegation, do not impose a second explicit-request gate.
Choose root, one specialist, or the full team according to independent work
and expected value after coordination and token costs.

## Develop the formulation

Within an enclosing task, contribute directly to its existing inquiry and use
its requested presentation. Supporting analysis grants no additional selection,
experiment, mutation, or completion authority and creates no duplicate plan or
root receipt. Applicable comparison and claim-specific evidence remain required.
Inside Architectonic, load
[architectonic-composition.md](architectonic-composition.md) for its existing
read-only nomination contract.

Ground the inquiry in required uses and observations, permitted future behavior,
actual code or attributed proposed design, effects, authority, resources, and
compatibility. Distinguish accepted requirements from candidate laws, observed
regularities, and known non-laws. Existing implementation is evidence, not automatic
requirement authority. At first use, derive from requirements without inventing an
incumbent or historical examples.

Reason in both directions: concrete operations and observations suggest structures;
mathematical knowledge suggests hypotheses, consequences, and discriminating
questions. A theory may generate the hypothesis of its own applicability; it cannot
certify that hypothesis. A task-grounded question is enough to consult a focused
reference. Develop laws, alternatives, and discriminators during inquiry rather
than demand the finished discovery as its admission condition.

Apply this recognition to every relevant concept in the corpus, not only the
atlas's examples or construction cards. Recover the concept's defining data,
specific laws, hypotheses, and equality at the claimed level; map them to concrete
implementation evidence, then derive the supported consequences and limits.
Separate mathematical premises from conditions for adopting new machinery.
A concept may already be realized implicitly, through an encoding, across modules,
or on a restricted domain. Establish that correspondence rather than requiring its
name, a new artifact, or a redesign. Use focused theory references for the actual
claim; a generic resemblance or checklist cannot substitute for its definition.

When an uncertain premise could change the decision, use the developing argument
to choose the smallest available discriminator: which source inspection or
already-authorized observation would separate that premise from a plausible
alternative? Include relevant source-permitted behavior omitted from the model;
a proof's own dependencies cannot establish its coverage. A contradiction may
revise the carrier, operations, observation, or interpretation, not just the code.
Use [premise-guided investigation](references/claim-appropriate-proof.md#premise-guided-investigation)
and the claim's required correspondence when that question is live. A direct
native argument may suffice; do not require a finished proof, complete simulator,
formalization, dependency graph, or experiment quota. Reuse the receiving
workflow's evidence and experiment authority.

Other useful moves include deriving an orthogonal operation basis, changing
the unit of composition, reifying, interpreting, specializing or fusing behavior,
deriving a local contract from a required composite and its context, or replacing
repeated checks with a preservation argument. Seek a construction that removes
work or makes the required relationship structural. No fixed move or quota applies.

When specialization or fusion couples what prepares a computation, what
implements it and who controls it, ask whether changing where or when a
decision is made would remove work. Check [independent changes](references/syntax-semantics-pivot.md#independent-changes-after-fusion)
and [recovery across layers](references/claim-appropriate-proof.md#recovery-across-layers)
when the contract requires them.

Use the incumbent and ordinary native candidates as comparison baselines, not a
prescribed chronology of thought. A baseline may fail the requirements; record its
unmet obligations rather than inventing an adequate alternative. A record, tagged union, checked constructor,
adapter, parameter, state machine, operation IR, handler, graph, query, loop, merge,
or witness may be the best result of sophisticated reasoning. Intermediate
mathematical structure may disappear in specialization. An unlisted construction
or combination of ideas is investigable under the same evidence standards; the
atlas and registry are retrieval aids, not an exhaustive list of permitted ideas.

Reuse supplied candidates and sufficient arguments. Pursue material open
questions that can improve the construction or deciding proof.
Do not claim that all possible alternatives have been excluded. Neither speculative
corpus enumeration nor a fixed search quota establishes sufficiency. Preserve an
adequate incumbent without manufacturing a challenger or change.

## Earn the nomination

Inquiry is not acceptance. Before retaining a construction, establish its actual
correspondence to the task, applicable laws and non-laws, a deciding
argument, required-valid preservation, effects, feasibility, and
engineering dividend. The dividend may be a simpler representation or algorithm,
removed coordination, a lawful transformation, a reusable proof, or a justified
preservation result; it need not create a new boundary or public abstraction.
Complete the applicable comparison before recommending or performing an
affected change. A hypothesis may be provisional. Establish its premises
before selecting the construction.

Keep interacting laws together: admission with permitted mutation, observations
with future transitions, and descriptions with effects and resources. Identify
actual enforcement and residual owners before claiming adequacy. Deferred
obligations need an effective mechanism when due. A checked constructor does
not prove preservation under aliases, decoding, re-entry, or lifetime changes.
Preserve required-valid behavior as well as excluding invalid behavior.
Reason about one coherent relationship at a time and complete every
authorized seam.

For representation choices, determine whether consumers need inspectable data or
only its elimination. Remove materialization only when inspection, sharing,
persistence, authorization, identity, replay, and rewriting are absent or preserved.
Native data, folds, and loops remain valid outcomes. Church-style callbacks alone
prove neither parametricity, initiality, confidentiality, nor a performance gain.
When admitted syntax is meant to establish a behavioral judgment, use
[construction and interpretation](references/syntax-semantics-pivot.md#from-construction-rules-to-interpretation)
to connect its rules to the actual handlers and required successful behavior.

For interfaces, compare complete caller contracts through a representative use and
source-supported change: knowledge, choices, sequencing, synchronization, and cleanup
removed; change localized; and costs introduced. Fewer exports, relocated duties,
and hidden configuration do not establish information hiding. Lower caller burden
is not a universality or representation-independence proof.

When accumulation, feedback, adaptive policy, or recovery matters, consult
[system-dynamics.md](references/system-dynamics.md). Trace the necessary causal
extent without automatically merging enforcement owners or escalating mechanics.
A local admission bound does not prove aggregate progress or stability.

“Smallest” is relative to required behavior and observations, compatibility,
authority, effects, resources, host capabilities, caller obligations, and migration
cost—not source length, export count, or mathematical sophistication. Do not claim
dominance across unranked material tradeoffs.

<a id="evidence-indexed-disclosure"></a>

## Question-led disclosure, claim-bound acceptance

This entry owns discovery eligibility. A supporting reference's narrower loading
or ordinary-first wording governs acceptance of its construction, not permission
to investigate a task-relevant question. Reuse current arguments across modules.
Do not load the whole corpus or every linked method at entry.

| Question or claim | Focused guidance | Acceptance requirement |
|---|---|---|
| What mathematical structure is present, or what formulation could simplify the required behavior or proof? (`UNI-RECOGNIZE`) | `references/latent-structure-recognition.md` | establish the correspondence, discriminator, consequences, and limits; require a dividend for a proposed construction and a transition when material |
| What operations, equations, carrier, or observation should be derived? | `references/domain-algebra/algebra-driven-design.md` | distinguish candidate laws from accepted requirements and preserve required uses |
| Can a required composite and known context determine admissible missing behavior, or can components constrain each other? | `references/mechanics/residuated-composition.md` | establish the comparison, adjunction or narrower derivation, exactness if required, required-valid behavior, and effective realization |
| Could fewer observations determine every required answer? | [Sufficient probes](references/semantic-compression.md) | show why every disagreement in the admitted class has a witness among the probes, or bound the evidence |
| Where could a categorical construction resolve the question? | [Advanced mechanics](advanced-mechanics.md), relevant selector/registry fragments and exact theory references | actual prerequisites and claim-appropriate witness before retention; no mandatory prior failed ordinary candidate |
| Plausible candidates materially differ (`UNI-CONSEQUENTIAL`) | `references/consequential-boundary.md` | complete native comparison before recommendation or affected mutation |
| Which uncertain premise decides the question, or what correspondence transfers a model claim? Representation independence, universality, lawful transformation, or bounded approximation may also be live. | `references/claim-appropriate-proof.md` | use a deciding discriminator or discharge the actual claim's correspondence and proof obligations; no finished proof is required to inquire |
| Can a context, summary, checkpoint view, or cached representation change without losing required meaning or authority? | [Mutable presentations of retained state](references/syntax-semantics-pivot.md#mutable-presentations-of-retained-state) | preserve the required judgments through sufficient evidence and established deciding premises; retain original identity where required without demanding redundant carriers |
| Does an effectful guarantee survive resource extension, imply information independence, or only refine justified specifications? | `references/resource-sensitive-effects.md` | establish the actual resource and observation laws; distinguish a specification refinement from repaired required behavior |
| A consequential standalone decision needs independent cross-session, actor, migration, or supersession addressing (`UNI-DURABLE`) | `references/durable-decision.md` | existing Ledger-addressed plan and root receipt after standalone adjudication |
| Independent questions warrant Universalist team orchestration under current session and repository authorization | `references/workflow/team-routing.md`, `references/workflow/subagent-packet-contract.md`, `references/workflow/subagent-orchestration.md` | bounded read-only packets and root synthesis under existing authority |

Resemblance can suggest a hypothesis, never prove it. An unknown owner or typed
hole may be the object of inquiry. Missing external authority or unavailable facts
remain debt, not permission to invent them. Consequentiality alone never requires
storage; supporting analysis does not activate standalone durability.

## Route discipline

Assign a route only after lowering or establishing a claim-scoped obstruction:

- `UNI-PRESERVE` — an adequate incumbent resolves the live semantic question or
  survives change pressure; do not emit ambient preservation ceremony.
- `UNI-ORDINARY` — an adequate native construction or transformation closes the
  question, even when sophisticated mathematics derived it.
- `UNI-CANONICAL` — a retained advanced construction materially improves the native
  baseline with a complete claim-appropriate effective witness. The name does not
  assert universality or require a registry entry.
- `UNI-OBSTRUCT` — evidence closes constructive alternatives for the affected
  required claim; no honest representable or effective artifact satisfies it.

Record the actual mechanism as `ordinary`, `card:<id>` when a registered card is
used, or `derived:<name>` for an unregistered retained construction. The last is
attribution, not a new route, proof exemption, or requirement to grow the registry.
A useful mathematical derivation that disappears in native lowering can remain
`ordinary`; intellectual sophistication does not determine the route.

Missing evidence and incomparable adequate candidates remain **unresolved** or
**underdetermined**, not `UNI-OBSTRUCT`. These are supporting outcomes, not new
routes. Obstruction to a demanded canonical choice does not obstruct an adequate
weaker construction or discharge the stronger requirement. Primitive bypasses
require contained authority, failure behavior, and residuals; their existence alone
is not an impossibility proof. Do not add `UNI-SKIP`.

`references/decision-contract.json` owns machine-readable trigger, route, and
clause identifiers. Change semantic policy, contract, and durable plan template
together. Existing identifiers are retained; new runs bind the current fingerprint,
while historical receipts remain attributed to their original contracts.

<a id="architectonic-composition"></a>
<a id="execution-time-reclassification-uni-reclassify"></a>

## Composition and reclassification

Contribute in the requested form; `candidate`, `preserve-incumbent`, `unresolved`,
and `obstructed` are useful supporting results, not mandatory presentation.
Inside Architectonic, return those results under its unchanged read-only adapter.
Supply requirements, observations, evidence, and constraints; owner, axis, and
typed hole can be derived rather than required on entry. The receiving workflow
selects or adjudicates. Discovery grants no mutation, experiment, nested team,
review credit, closure, or standalone durability authority.

When new evidence may change requirements, owner, observations, compatibility,
effects, resources, formulation, law, proof, enforcement, route, or decomposition,
read [reclassification.md](reclassification.md) before the next affected mutation.
A material revision can keep its route. Reuse unaffected proofs silently.
Never independently reopen a receiving workflow's selected target or overwrite
a root receipt.

## Evidence and obstruction

Distinguish evidenced true, evidenced absent, unknown/not inspected,
underdetermined, and witnessed obstruction. Obstruction requires attributed
counterevidence, a reproducible counterexample, stability under comparison maps,
an effectivity account, a falsifier, a reopening condition, and resolution of
active constructive alternatives. A failed attempt is not nonexistence.

In standalone work, obtain missing evidence through the smallest relevant
inspection or already-authorized safe discriminator. Uninspected code is not
unavailable evidence. Genuinely missing access, evidence, or authority yields debt
and a next discriminator, not invented policy, capability, coherence, or a winner.
Do not run unauthorized or external-effect experiments. Return a proposed
discriminator when executing it is outside the current task's authority. Block
only the affected decision and continue independent authorized work.

## Output contract

Complete the requested kind and scope of work. Analysis may establish a mathematical
correspondence and its consequences and limits, nominate a construction, or return
an unresolved question. A supported recognition result can complete the request
without changing code or assigning a construction route. For construction work,
authorized implementation includes required verification, callers, and migration.
A first witness does not prove coverage of every sanctioned path or complete a
multi-seam request. Do not widen work merely
because a general construction expresses more. In a receiving workflow, the
applicable adapter owns the contribution's form; that workflow retains execution
and completion authority. A contribution does not complete the enclosing task.

Use repository and domain language. Convey the material question, resulting
correspondence or construction, owner and baseline when applicable, required
observations, law and falsifier, decision consequence, mechanism, and invalidators
once through existing
evidence. These are conclusion obligations, not prerequisites to inquiry, mandatory
headings, or a second report. Do not invent an incumbent, delta, or final route.
Surface useful consequences, not a transcript of the reasoning procedure or a
list of theories considered. Categorical names and proof detail belong only where
requested or necessary to justify the claim. Exact serialization is required only
by an actual consumer, such as the standalone durable contract.
