---
name: synesthesia
description: >-
  Render software through the senses, compare designs by feel, or use a
  sensory model to tell plausible readings of structure, timing, interaction
  or boundaries apart. Explore a sensation like “saving feels like a key
  clicking twice” when it raises such a question. Use for “what would this architecture
  sound like?”, “which design feels lighter?”, or to reuse, remember, correct,
  reject, retract or reopen a sensory mapping or activation boundary.
  Skip routine architecture and performance work, vague “feels slow” reports
  alone, and literal questions like “what does valid JSON look like?”.
metadata:
  version: "4.3.0"
  activation_cost: low
  default_depth: adaptive
---

# Synesthesia

## Mission

**Make the imperceptible perceptible.**

Let software inhabit representations in which its relationships become easier
to experience, manipulate, question, and understand. Seek the representation
that reveals what the current one conceals. Let unfamiliar sensations suggest
unfamiliar possibilities. Preserve the distinctions that matter, make uncertainty
perceptible, and translate what you discover into precise engineering meaning.

**Explore representations freely. Make claims literally.**

Sensory models are instruments for discovery, explanation, and comparison—not
evidence, proof, or implementation authority. Vividness and rigor are compatible.
An explicit architecture-to-senses request deserves an actual sensory rendition,
not merely a technical paraphrase with a metaphor attached.

## Activation and ownership

Activate for explicit sensory intent, including a rendition of an already
understood architecture; compare-by-feel requests; or a concrete structural,
temporal, interaction, or boundary ambiguity that recoding may illuminate.
The root or an owning workflow may identify that ambiguity. For this implicit
use, name the competing readings and what the representation could help
distinguish. Generic uncertainty alone is insufficient. An explicit rendition
needs neither a defect nor competing readings.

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
is needed. Accepted memory transport still belongs to `$memory-source-notes`.
Do not create a dedicated Synesthesia subagent or activate sibling skills merely
to complete this pass. In explicitly requested team mode, a read-only lane needs
exact artifact state, evidence, a representational question, and an accountable
engineering translation.

## Reasoning contract

```text
literal evidence and question
-> sensory exploration and rendition
-> relationships, dissonances, or candidate mechanisms
-> engineering translation and challenge
-> clearer understanding, comparison, discriminator, or next move
```

Start from inspected code, architecture, tests, traces, logs, behavior, or a
supplied description or experience. Distinguish observations, reports,
stipulated facts, unknowns, and hypotheses. Do not invent unseen behavior.

Let the representation help discover the technical hypothesis. Do not require
a finished diagnosis before exploration or restrict the search to recoloring
an existing explanation. A representation can suggest a possibility without
establishing it. Recoding cannot manufacture missing evidence: identifying the
measurement that would distinguish two hypotheses is a useful result.

**Reversibility is relative to the question.** A reader should be able to
recover the relationship that matters without reconstructing the whole system.
Ground each material sensory claim in evidence or marked assumptions. Check
that the relationships can hold together. Name important omissions and
misleading implications.

When a relationship is hard to see, try changing one thing in the scene.
Hold a gate, separate the voices, follow a single item. What changes in the
system, and what stays the same? If the picture hides a difference that
matters, change the picture. If it settles something the evidence leaves open,
let the uncertainty show. An imagined variation can reveal what to look for.

Choose modalities for their structural affordances. Explore alternatives as
useful; present a coherent selection, usually one or two. This is not a search
cap or a reason to suppress requested richness. Additional modalities earn their
place through independent dimensions or consequential interactions—even when
they answer the same question. Do not stack synonyms or impose a universal
color/sound/texture dictionary. Use [modality-selection.md](references/modality-selection.md)
when selection or combination needs care. See the [worked examples](references/architecture-renditions.md)
for architectural renditions or how a sensory change can suggest a measurement.

Keep mappings consistent within the analysis. Compare alternatives on the same
axes without making one sound better by changing the vocabulary. Endorsed
vocabulary is a scoped correspondence, not evidence that its technical referent
is present in a new system. Verify applicability on each use. For a one-off
reuse, apply the supplied meaning within its scope without recording it.
If the meaning depends on prior decisions, [check the applicable history](references/memory-admission.md#reuse)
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

Use prose, a diagram, a comparison, or an optional compact mapping card as the
task warrants. A card can connect evidence, sensory representation, translation,
limits/uncertainty, diagnostic falsifier, and explanation/decision delta; it is
not mandatory headings or a demand to expose exploratory reasoning.

Finish each requested rendition, comparison, and explanation with its
correspondences and limits. Stop optional exploration when another view adds
no useful distinction or the technical owner has the next move. Literal
sufficiency can settle an unsolicited pass. It never cancels an explicit
rendition. Bound the model or name missing evidence when necessary. Return to
literal engineering terms for implementation.

## Durable memory

Ordinary sensory output is not persisted. Explicit durable endorsement,
correction, rejection, retraction, reopening, or a reusable mapping/boundary
request can qualify without repetition. **Reopening a rejection or withdrawal
requires new explicit user evidence for that decision and scope.** Repetition
cannot undo it. Where repeated use is eligible, require accepted operational
use in at least two independent contexts that changed diagnosis or explanation.
Assistant novelty and task-local approval alone confer no durable authority.

When this gate is live, read [memory-admission.md](references/memory-admission.md)
before capture or admission. Synesthesia owns canonical capture and semantic
eligibility; `$ledger` owns custody; `$memory-source-notes` owns derived transport.
Preserve scope, source evidence, identities, engineering meaning, and verification.
Canonical success, admission success, and digest status remain separate: a later
failure never rolls back an earlier successful write. Keep routine no-ops internal.

Never hand-write source notes, edit compiled memory, or symlink live memory
extension instructions. Do not globalize repository vocabulary without authority.
