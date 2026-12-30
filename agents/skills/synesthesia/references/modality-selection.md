# Synesthesia modality selection

The examples below are starting points. You can invent the operation itself.
For worked renditions, read [architecture-renditions.md](architecture-renditions.md).

## What can you do with a trace?

The [instrument](../assets/one-note.html) shows six gestures at a time.
Reset, then tap A, B, A, Echo, A, B. At least one finger stays down.

> Put a strip of paper under Switch. Prick it wherever the row disagrees
> with Fingers. Run your thumb along the strip. You feel holes at 3, 4
> and 6. Now lift the paper away. You have a row of your own.

Run your thumbs along **any** two strips side by side. Prick a fresh
strip wherever just one thumb meets a hole. Try Count's disagreement
strip (4 and 6) against Switch's. You get a single hole at 3. This
strip detects a quarrel between receivers. It goes quiet when both
are wrong.

What did we hold still? The alignment. Slide a copy of Switch's
disagreement strip one gesture to the right. Cut the fresh strip to
the overlap, columns 2 through 6. You get holes at 3, 5 and 6. Now
you feel the **edges** of an error. The two strips give you no earlier
mark to compare at 1. Smooth paper there would falsely say you checked
and found no change.

Which edge is a recovery? The new strip alone can't tell you. Lay it
beside Switch's original disagreement strip. At 5 the edge meets smooth
paper. The error clears. At 3 and 6 it begins.

Reset and tap A, B, A, Echo, B, A, Echo, B. Number the six visible
columns from 1 again. Switch now disagrees at 1, 2 and 5. The edge
strip feels exactly the same, yet every edge has reversed direction.

Each result can go back under your thumb. A reader might have no
interest in errors. What can they still take away?

### Lift the threads

Return to the first run. Open **Follow a press off the edge** and
select the tracing. Copy it as tab-separated text. Each press has its
own thread, even when the same finger comes down again.

| Step | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| A #1 | Press | Hold | Lift | Echo | . | . |
| B #2 | . | Press | Hold | Hold | Hold | Lift |
| A #3 | . | . | . | . | Press | Hold |

Run a finger along B's thread. Both of A's touches cross it. You can
lift that interval out intact. The step numbers let you lay it back
against the other threads, the sound rows or a record of your own.

One reader marks where they looked away. Suppose they missed steps
3 and 4. On either side they see the same two fingers down. Fold the
paper there. B's thread meets itself across the fold. A's two ends
belong to different presses. The reader supplied the fold. The source
supplied the identities. Nothing in the instrument tracks attention.

Steps count gestures since Reset. In the second run the visible
columns are steps 3–8. A thread can enter from the left with its
beginning unknown. Copies from the same run can meet at a shared
step. The same numbers after Reset belong to a different run.
The tracing uses source information the receivers still don't get.

## What else could an eyedropper pick up?

Suppose a drawing tool has gray levels from 0 to 100. The paper is 40.
A stripe takes its value from the paper. A dot has its own value of 70.
We keep saying the stripe “picks up” the paper color. Stay with that verb.

> Tip the paper slowly toward the light. The stripe rises with it. The dot
> stays put. Touch the eyedropper to the stripe while it's moving.
> What if you could paint the dot with that movement?

Move the paper from 40 to 45. The stripe goes from 40 to 45 and the dot
stays at 70. Reset to 40. Now imagine applying the sampled motion to the
dot at 70. Replay the move. The dot would rise to 75. Try 40 to 35 instead.
Would the dot fall to 65? Suddenly we can ask to copy **how a mark responds**
while leaving its appearance alone at the instant of copying.

One possible new binding is `dot = paper + 30`. It breaks when the paper exceeds 70.
Clipping would sacrifice some motion. Restricting the paper would take
away an existing choice. The imagined tool has exposed a design question.
The original editor still has only the stated behaviors.

The phrase suggested the move. The stated rules let us check it. With
only a still image, even the stripe's response would be unknown. If changing
the paper left every mark fixed, we could let the idea go.

## Selection and combination

What should the listener be able to do with the scene? Choose a sensation
that makes that operation natural. A single voice is easy to follow through
a changing chord. A fingertip resting on a catch can feel exactly which
movement frees it. The operation may suggest a question before you know
the technical explanation. Check the answer against the artifact.

Familiar senses can also leave too much work to the reader. Imagine
being able to hear unfinished obligations through walls. Let a note keep its
pitch across a handoff but change timbre with its owner. Now close the room
that started the work. Can the note still sound? If your evidence ends at
the door, put the listener out of earshot. Silence would imply an answer.

Or give the reader a sense for the futures still open to them. Suppose two
print queues both say “waiting.” In one you can cancel until the first mark
on paper. In the other you lose that choice when the printer takes the job.

> Hold one job in each hand. Feel a pulse under each thumb. Both printers
> draw breath. In one hand the pulse goes out. Both sheets are still white.

The breath is pickup. The pulse is the caller’s power to prevent printing.
Pause after pickup and before ink. “Waiting” can accurately describe both
jobs while only the first can still be cancelled. If all you have is the
display, neither pulse is known.

Try the transformation in both directions. What can the reader do that a
caller cannot? If a scene lets you rewind a payment by turning a dial, show
where that promise fails. Perhaps the caller can undo a draft, or request
a separate refund after settlement. Each possibility needs its own evidence.
Conversely, what can the system do that the scene rules out? See
[Two fingers, one note](architecture-renditions.md#two-fingers-one-note).

When a picture could mislead, try a nearby case. Would reversing a dependency
leave the very feature meant to show its direction unchanged? Would a gap in
logging sound like a measured pause? Change the feature or expose the missing
observation. Keep imagined alternatives visibly conditional. The reader need
only see the variations that help.

Usually present one or two coherent modalities. Add another for an independent
dimension or an interaction between dimensions, including two views of the same
question. Search breadth need not become output breadth. A user's request for a
rich multisensory rendition is not a request for redundant synonyms.

| Evidence or explanatory relation | Useful sensory affordances | What must not be imported automatically |
|---|---|---|
| Dependencies, ownership, boundaries, layering | Rooms, distance, doors, membranes, shape, load-bearing structure | Physical distance is not measured latency; a drawn wall is not enforced isolation |
| Sequencing, retries, concurrency, feedback | Rhythm, tempo, phase, echoes, counterpoint, silence | Periodicity does not establish synchronization, causality, or a race |
| API/workflow interaction and state transitions | Texture, grip, detents, drag, elasticity, brittleness | Smoothness is not correctness; an apparent detent need not be atomic or reversible |
| Allocation, saturation, contention, concentrated work | Heat, pressure, reservoirs, flow, cooling paths | Pressure is not a measured queue, CPU load, or limiting resource without evidence |
| Visibility, distribution, change, distinction | Color, light, contrast, transparency, motion, clustering | A chosen color is not an observed property or a universal valuation |

These are affordances, not an ontology. Derive each correspondence from the
artifact and accepted vocabulary. A different artifact can warrant a different
mapping; do not change axes midway through a comparison.

Two modalities may expose an interaction. A graph can place workers in
separate rooms while worker-tagged traces put their steps in the same time
buckets. A combined trace gives the hallway's pulse. It may leave the
individual voices indistinguishable. Neither view establishes the cause.

## Accountability by use

For explanation or rendition, make the important correspondences recoverable and
name the analogy's limits. An experimental falsifier is not mandatory for every
image used to teach an established mechanism.

For diagnosis, translate sensory discoveries into testable hypotheses. Name the
evidence, uncertainty, and observation or intervention that would distinguish or
falsify each material claim. A representation may reveal the need for new data;
it cannot resolve genuine observational equivalence by itself.

For comparison, hold mappings and technical axes stable. Separate descriptive
properties from aesthetic preference: “heavier” may mean more coordination, not
“worse.” Explain the relevant cost or benefit.

## Remove distortion, not the senses

Compress a modality when removing it loses no distinct relationship, explanatory
value, or useful interaction. Do not collapse a requested sensory rendition into
literal prose merely because the underlying system is already understood.

Challenge synonym stacking, canned property-to-color tables, invented runtime
facts, aesthetically rigged comparisons, and implications the source does not
support. Stop metaphorical narration when returning to literal implementation.
