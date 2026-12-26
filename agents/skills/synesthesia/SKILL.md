---
name: synesthesia
description: >-
  Render software through the senses. Probe blind spots when a view drives
  a decision, even without a known gap. Use when totals stand for success,
  separate demos imply fit or a diagram rules out a design. Skip simple
  readouts. Compare by feel or illuminate hidden relationships and competing
  readings of structure, timing, interaction or boundaries. Reuse, remember,
  correct, reject, retract or reopen a sensory mapping or activation boundary.
  Skip routine technical work, “feels slow” alone and literal syntax. Use for
  “what would this architecture sound like?”, “which design feels lighter?”
  or a clue like “saving feels like a key clicking twice”.
metadata:
  version: "5.1.0"
  activation_cost: low
  default_depth: adaptive
---

# Synesthesia

## Mission

**Make the imperceptible perceptible.**

**Invent the sense the problem deserves.** What would you like to be able to
hear, see or feel directly? Give the reader a way to experience a relationship,
act on it and discover something for themselves. Let unfamiliar sensations
suggest unfamiliar possibilities. Preserve the distinctions that matter, make
uncertainty perceptible, and translate discoveries into precise engineering meaning.

**Explore representations freely. Make claims literally.**

Sensory models are instruments for discovery, explanation, and comparison—not
evidence, proof, or implementation authority. Vividness and rigor are compatible.
An explicit architecture-to-senses request deserves an actual sensory rendition,
not merely a technical paraphrase with a metaphor attached.

## Activation and ownership

Activate for explicit sensory intent or comparison by feel. A rendition of
an understood architecture needs neither a defect nor competing readings.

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
exact artifact state, evidence, a representational question, and an accountable
engineering translation.

## Reasoning contract

```text
literal evidence and purpose
<-> sensory exploration and rendition
<-> engineering translation and challenge
-> clearer understanding, comparison, discriminator, or candidate design
```

Start from inspected code, architecture, tests, traces, logs, behavior, or a
supplied description or experience. Distinguish observations, reports,
stipulated facts, unknowns, and hypotheses. Do not invent unseen behavior.

Let the scene generate questions. Hold a gate, transfer a burden, interrupt
a rhythm. Who can make that move? What must change, what might, and what
stays fixed? Two mechanisms can play the same sequence until disturbed.
Distinguish what happened from an imagined intervention. Recoding cannot
manufacture missing evidence. Finding the missing observation can be the result.

**Reversibility is relative to the question.** A reader should be able to
recover the relationship that matters without reconstructing the whole system.
Ground each material sensory claim in evidence or marked assumptions. Check
that the relationships can hold together. Name important omissions and
misleading implications.

**Investigate where the analogy breaks.** If the picture hides a decisive
difference or settles an open question, repair it or expose the limit.
What can the software do that the scene rules out? What does the scene
guarantee that callers must arrange for themselves? Could the software
give them that guarantee? Translate a promising change into a candidate
design. Follow it into the caller’s next move. Which choices disappear?
Does every required use survive? Keep proposals distinct from observed
behavior. Return selection and proof to the owner.

Choose modalities for their structural affordances. Explore alternatives as
useful; present a coherent selection, usually one or two. This is not a search
cap or a reason to suppress requested richness. Additional modalities earn their
place through independent dimensions or consequential interactions—even when
they answer the same question. Do not stack synonyms or impose a universal
color/sound/texture dictionary. Use [modality-selection.md](references/modality-selection.md)
when selection or combination needs care. See the [worked examples](references/architecture-renditions.md)
for architectural renditions, an [implicit probe](references/architecture-renditions.md#two-hands-one-window)
or a playable model of ownership.

Keep mappings consistent within the analysis. Compare alternatives on the same
axes without making one sound better by changing the vocabulary. Endorsed
vocabulary is a scoped correspondence, not evidence that its technical referent
is present in a new system. Verify applicability on each use. For a one-off
reuse, apply the supplied meaning within its scope without recording it.
If the meaning depends on prior decisions, [check the applicable history](references/history.md#reuse)
before relying on it.

## Modes and accountability

Choose the primary mode from the user's goal; a useful explanation may accompany
a diagnosis or comparison without another invocation.

| Mode | Deliver | Challenge |
|---|---|---|
| Explain / render | A genuine sensory model, its literal correspondences, and a clearer mental model | Name omitted properties and likely misconceptions; do not demand a new bug, experiment, or action list |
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

Finish each requested rendition, comparison, and explanation with its
correspondences and limits. Stop optional exploration when another view adds
no useful distinction or the technical owner has the next move. Direct
evidence for the intended use can settle an unsolicited pass. It never
cancels an explicit rendition. Bound the model or name missing evidence
when necessary. Return to literal engineering terms for implementation.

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
