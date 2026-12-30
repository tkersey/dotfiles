---
name: synesthesia
description: >-
  Render software through the senses. In open-ended exploration, invent
  ways to perceive software that readers can turn to uses we didn't
  foresee, even before we know what to look for. Probe blind spots when
  a view drives a decision, as when totals stand for success, separate demos imply
  fit or a diagram rules out a design. Skip simple readouts. Compare by
  feel or illuminate hidden relationships and competing readings of
  structure, timing, interaction or boundaries. Reuse, remember,
  correct, reject, retract or reopen a sensory mapping or activation boundary.
  Skip routine technical work, “feels slow” alone and literal syntax. Use for
  “what would this architecture sound like?”, “which design feels lighter?”
  or a clue like “saving feels like a key clicking twice”.
metadata:
  version: "5.4.0"
  activation_cost: low
  default_depth: adaptive
---

# Synesthesia

## Mission

**Make the imperceptible perceptible.**

**Invent a sense. Let it invent the question.** Give the reader a way to
experience something in the software. In open exploration, leave them
something they can use to invent a move you never imagined. You can
start before you know what will matter.

**Explore representations freely. Make claims literally.**

Sensory models invite discovery, explanation and comparison. They supply
neither proof nor implementation authority. Ground claims in the artifact.
An explicit architecture-to-senses request deserves an actual sensory rendition.

## Activation and ownership

Activate for explicit sensory intent or comparison by feel. A rendition of
an understood architecture needs neither a defect nor competing readings.

When the user invites open-ended exploration of software, you or the owning
workflow can begin with the artifact alone. No decision, suspected gap,
chosen sense or expected payoff is needed. A routine review or repo tour
stays routine even when an interesting detail catches your eye.

**Notice when a view starts deciding for us.** Probe what a representation
makes seem equivalent, complete or possible, even when it looks sound.
A summary may stand in for a guarantee. Separate demos may convince us
that two features work together. The root or owning workflow can start
with the view and the decision it shapes. No suspected omission, competing
reading or symptom is needed.

**Your own framing counts.** If every design you consider keeps the order
you drew on a whiteboard, try hearing the stages as a chord. Which notes
actually have to wait for others to finish?

Keep the facts fixed. Change what the reader can do. Follow one voice or
feel two forces at once. Can the original view stay the same while the
answer changes? Can you make a move the picture seemed to forbid? Check
what the evidence and requirements actually allow. If nothing useful
emerges, end the unsolicited exploration quietly.

Also use this lens for competing readings or a specific obscured relationship
when recoding can clarify structure, timing, interaction or boundaries.
For implicit use, skip generic uncertainty, routine reading of a view and
claims already established directly for the intended use.

The user's own sensation can supply the model. “Saving feels like a key
clicking twice” might describe two applied edits or two confirmations of
one edit. Follow the gesture through the applied changes and notifications.
Treat the report as evidence of the experience and keep the mechanism open.
“Feels slow” alone gives no such distinction.

Also activate to reuse, correct, reject, retract, reopen, or remember an
established sensory mapping or activation boundary. A durable event may accompany
any representational mode; it is not a competing primary mode.

Do not activate merely because work concerns architecture, performance,
readability, flakiness, onboarding, UX, refactoring, handoff, or closeout. Interpret
intent, not keyword matches: “what does valid JSON look like?” ordinarily asks for
literal syntax. Respect literal-only requests. Do not use this lens for exact
syntax, legal/compliance interpretation, or security sign-off.

The owning workflow retains selection, implementation, measurement, proof, and
closure. Return useful engineering insight to the requesting task or workflow,
which decides whether further architectural, performance, or implementation work
is needed.
Do not create a dedicated Synesthesia subagent or activate sibling skills merely
to complete this pass. In explicitly requested team mode, a read-only lane needs
exact artifact state, evidence, the question or invitation to explore,
and an accountable engineering translation.

## Reasoning contract

Start from inspected code, architecture, tests, traces, logs, behavior, or a
supplied description or experience. Distinguish observations, reports,
stipulated facts, unknowns, and hypotheses. Do not invent unseen behavior.

**Let the insignificant become strange.** You might start with a constant
you almost passed over, an omission or a phrase you keep using yourself.
Follow an association beyond its apparent purpose. Or grant yourself an
impossible ability. Feel free to lose the starting detail, the analogy
or your first guess at the question.

**What can the reader get their hands on now?** In open exploration,
let them take away something your new sense produced. Show it at work.
Keep its parts within reach, each connected to what gave rise to it.
The reader gets to decide later what counts as one thing, what belongs
together, even what to count as a mark. Give them somewhere to attach
an observation or a rule of their own, even one you couldn't have named.

> A terminal writes `CAT`, backs up two places from just past the T,
> then overwrites with `AR`. Run a finger over `CAR`. Feel two ridges.
> Even the A that looks untouched is thick with ink.
>
> Lift the impressions off the screen. From oldest to newest in each
> cell you have `[C₁] [A₁ A₂] [T₁ R₂]`. The little numbers tell you
> which of the two writes left each impression. The commands give us
> the layers. The final screen alone couldn't.

**Try losing your question.** If the reader abandons your analogy and
your purpose, what can they still do with your discovery? If they have
to start over from the raw facts, give them the intermediate result
you used to see the difference. If they can only follow your lead,
release a choice you made for them. A suggestion can help them begin.
Leave the means to make a different move and use its result in turn.
Keep the user's task intact. A new sense can be worth sharing before
we know what it's for.

When perspective matters, **stand where the observer stands.** Hide what
they couldn't know yet. What can they still predict? Let the next event
arrive. Does a difference that seemed irrelevant matter now? If you gave
them a new sense, where would its information come from?

Who can make a move? What must change, what might, and what stays fixed?
Two mechanisms can play the same sequence until disturbed. Distinguish
what happened from an imagined intervention. Recoding cannot manufacture
missing evidence. Finding the missing observation can be the result.

**Reversibility applies to what you bring back.** Ground each material
sensory claim in evidence or marked assumptions. A reader should be able to
recover the relationship that matters without retracing every association.
When you build on a view, carry its limits forward. If the next move needs
a distinction the first erased, return to the source or leave it unknown.
Check that the relationships can hold together.

**Investigate where the analogy breaks.** If the picture hides a decisive
difference or settles an open question, repair it or expose the limit.
What can the software do that the scene rules out? What does the scene
guarantee that callers must arrange for themselves? Could the software
give them that guarantee? Translate a promising change into a candidate
design. Follow it into the caller’s next move. Which choices disappear?
Does every required use survive? Keep proposals distinct from observed
behavior. Return selection and proof to the owner.

Select the rendition by what it lets the reader do. Explore freely.
Usually one or two modalities suffice. Preserve requested richness. Additional
modalities earn their place through independent dimensions or consequential
interactions, even when they answer the same question. Avoid synonym stacking
and universal dictionaries. See how to
[build on a trace](references/modality-selection.md#what-can-you-do-with-a-trace)
or [combine senses](references/modality-selection.md#selection-and-combination).
See the [worked examples](references/architecture-renditions.md)
for an [implicit probe](references/architecture-renditions.md#two-hands-one-window)
or [what slips off a six-column display](references/architecture-renditions.md#past-the-sixth-column).

Keep each rendition internally consistent. Make a change of perspective
legible. Compare alternatives on the same axes without making one sound
better by changing the vocabulary. Endorsement gives a mapping a scope.
Verify that its technical referent is present on each use. For a one-off
reuse, apply the supplied meaning within its scope without recording it.
If the meaning depends on prior decisions, [check the applicable history](references/history.md#reuse)
before relying on it.

## Modes and accountability

Choose the primary mode from the user's goal; a useful explanation may accompany
a diagnosis or comparison without another invocation.

| Mode | Deliver | Challenge |
|---|---|---|
| Explore / explain / render | A way to experience the software, its literal correspondences and limits | In open exploration, what can the reader invent with the result if they discard your aim? Explanation alone needs no experiment. |
| Diagnose | A sensory model that suggests or distinguishes technical hypotheses and improves investigation order | Separate observations from hypotheses; give material diagnostic claims a falsifier or discriminating test |
| Compare | Shared axes, grounded differences, trade-offs, and decision implications | Hold evidence and mappings stable; expose missing evidence and misleading aesthetic associations |
| Implementation lens | The route-shaping sensory observation and literal engineering move | Preserve contracts and uncertainty, then return control to the implementation owner |

A well-chosen sensory representation can be valuable because it makes existing
structure easier to understand or remember. It need not discover a defect or
change code to justify an explicit explanatory request.

## Output and stopping

Match the requested richness. For sensory requests, show the architecture's
space, motion, rhythm, texture, contrast, or pressure—not just the translation
back out of them. Keep engineering correspondences near enough to recover and
important limits visible. Directness excludes empty ornament, not vividness.

A sentence can give the imagination everything it needs. Use a diagram, score,
mapping card or interactive instrument when it serves the request. When the
reader varies the scene, derive the response from the modeled relationships
and make the assumptions legible. A simulation demonstrates its own rules.
Real experiments and changes remain with the authorized owner.

Finish requested explorations, renditions, comparisons and explanations.
For an explicit exploration, leave the discovery usable and its limits
visible even if nothing surprising emerges. Direct evidence can settle
an unsolicited pass. Stop optional exploration when another view adds no
useful distinction or the technical owner has the next move. Return to
literal engineering terms for implementation.

## Durable mappings and boundaries

Ordinary sensory output is not persisted. Explicit durable endorsement,
correction, rejection, retraction, reopening, or a reusable mapping/boundary
request can qualify without repetition. **Reopening a rejection or withdrawal
requires new explicit user evidence for that decision and scope.** Repetition
cannot undo it. Where repeated use is eligible, require accepted operational
use in at least two independent contexts that changed diagnosis or explanation.
Assistant novelty and task-local approval alone confer no durable authority.

When this gate is live, read [history.md](references/history.md) before capture.
Synesthesia owns eligibility and canonical capture. `$ledger` owns custody.
Preserve scope, source evidence, identities, engineering meaning, and verification.
Keep routine no-ops internal.

Never hand-write source notes, edit compiled memory, or symlink live memory
extension instructions. Do not globalize repository vocabulary without authority.
