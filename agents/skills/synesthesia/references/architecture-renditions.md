# Architecture-to-senses examples

These systems are invented. Adapt the images to the evidence and to the
experience the user wants. Each example gives the reader a different way
to explore a relationship.

## Ports and adapters · Which side sets the shape?

The domain declares a port and calls through it. An external adapter implements
that port. The domain cannot import infrastructure directly.

> Stand inside a resonant chamber. Each opening has a brass template cut on
> the inside. Outside, machinery clatters in different tempos. Run a finger
> around the edge of an opening. Whatever machine stands there, its fitting
> must meet that contour. A call rings outward through the opening.

The chamber marks the domain boundary. The inside template shows who defines
the interface. Change the contour and the adapter must accommodate it.
The call travels outward while the adapter depends on a declaration owned by
the domain. A wall alone would look the same with that dependency reversed.

If all you know is that the domain cannot import infrastructure, leave port
ownership open. A shared package could declare the interface. The chamber
promises neither process isolation nor interchangeable behavior, and the sound
says nothing about measured latency or immunity to outside failures.

## Pipeline and fan-out · What releases your hand?

A runs three stages in order and returns success only after all three complete.
B acknowledges publication. Independent subscribers consume the event without
feeding back into publication. Subscriber order and timing are unspecified.

> Press the same sprung key on each machine. In A you feel three catches
> release in succession. Hold the last catch still and the key stays down.
> In B you feel the publication latch give. The key is free to rise even
> while a subscriber's wheel stands still.

The release is the caller's success acknowledgment. Imagine successful
publication with a stalled subscriber. B permits acknowledgment in that case.
A cannot signal success with its final stage unfinished. A subscriber could
also finish before B's acknowledgment arrives. Neither key tells you which
system is faster or more reliable.

If callers require proof that all work finished, publication alone leaves
that obligation open. Compare latency at the same completion point under
comparable workloads. The pleasing click of a key earns no preference.

## Periodic bursts · Which voices can you place?

A graph shows two separate workers. A combined log reports counts in equal
time buckets, without worker IDs or within-bucket ordering.

> Outside the closed doors you hear a double knock, a rest, a double knock.
> The hallway carries the rhythm beautifully. It gives you no direction.
> Open the doors and you might hear both rooms contributing to each burst,
> or one room taking an entire turn.

Two possible assignments produce the same pulse.

```text
Combined     2 0 2 0 2 0

Shared       1 0 1 0 1 0    worker A
             1 0 1 0 1 0    worker B

Alternating  2 0 0 0 2 0    worker A
             0 0 2 0 0 0    worker B
```

The doors hide attribution. Check worker-tagged records or a constraint that
settles it. If each worker can produce at most one event per bucket and these
are the only sources, both must contribute to each burst. Sharing a bucket
still leaves exact timing and cause open.

If finer traces show alignment, consider retries, shared scheduling and
upstream batching. Compare attempt numbers and preceding failures with
ingress times. Bursts made entirely of first attempts rule out retries as
those arrivals. An authorized phase change at comparable offered work can
test the effect of alignment without identifying its original cause. The
performance owner runs and evaluates any experiment.

## Queue progress · Which note keeps sounding?

Two jobs wait. At each beat one leaves and a new one joins. Snapshots after
each beat always show two waiting jobs. We have counts and no job IDs.

> Hold a piano key for each waiting job. Release its key when it leaves.
> Each beat replaces one note. Stop counting the notes. Listen for a voice
> that might be holding steady beneath every change.

In one possible score, the oldest job leaves each time. Both original notes
end within two beats. In another, the newest job always leaves. The oldest
note can sound for arbitrarily many beats. Both scores fit the same depth,
arrival rate and departure rate.

Following a voice suggests inspecting **the age of the oldest pending job**.
Completed-job latencies can omit the very job in question. Track identities
across departures to distinguish the two policies. The count trace alone
cannot tell us which score played. A long finite wait cannot establish
permanent starvation.

## Two hands, one window

“Is the editor ready for pair programming?” One demo shows the view
following your typing. Another shows it following your partner. Both work.

> Put a hand on each edge of a small window over a long page. Your left
> hand follows your cursor. Your right follows your partner’s. Now keep
> typing as your partner jumps to the end. Feel the frame pull taut.

The hands are two demands on the viewport. Both demos could play exactly
as shown under several policies. **Who steers when you type while following?**
Check what the combined interaction permits. The tension suggests a question.
It establishes no particular behavior or defect.

Try lifting the right hand off the frame and giving it a little window of
its own. A second view could preserve both positions if the design permits
it. If everyone must see the same frame, that move breaks the requirement.

If the task is simply to describe either demo, read it directly. If a
combined demo already settles the requested behavior, use that evidence.

## The suspended bolt

One save commits at 8 ms. Two confirmations appear at 10 and 17 ms.

> Rest a fingertip on the brass key. A steel bolt slides home. Two taps
> rise through the key, the second lighter than the first. Now hold the
> bolt halfway through its travel. Can you feel the first tap?

The bolt is durable completion. Each tap is a visible confirmation. The
first tap might run on a 10 ms timer, or it might require both the timer
and a successful commit. The second follows the first by 7 ms in both
models. The lighter touch only helps tell the taps apart.

Both mechanisms fit even the exact timestamps. Imagine delaying the commit
to 25 ms with the timer unaffected. One key taps twice before the bolt
moves home. The other waits. Inspect what permits the first confirmation
or seek a trace that separates the conditions. The question has shifted
from how many writes occurred to what the first tap guarantees.

## Two fingers, one note

> Press two fingers against the same humming pane. Lift one. The glass
> should still sing. Now let the sound of that lift arrive again.
> Can an echo take the weight off a finger?

Open the [instrument](../assets/one-note.html) locally in a browser or
play it mentally. Sound is optional. Each column represents one gesture,
regardless of how long you wait.
One note should sound while either finger is down. Presses and lifts arrive
in order, but the most recent lift can be delivered again. The listener
can see an echo. Each implementation receives a copy of the original lift
with no indication that it was replayed.

Press A, lift A, press A again. Compare lifting A now with echoing the
old lift. A receiver that sees only the finger and gesture gets the same
four events either way. One ending needs silence and the other needs sound.
Even a complete history of those fields cannot tell it which to produce.

Stay with that receiver. Press B in both stories. Now you can predict the
required sound again because B alone suffices. Lift B. The answers split
again. You learned nothing new about A in between. A distinction can stop
mattering for a moment without becoming safe to forget.

A finger can lift only once per press. A message can arrive twice. Could
the software recover the physical constraint? Give each press a fresh
identity and let its lift remove only that press from the active set.
Removing an absent press leaves the note alone. This also lets the other
finger keep holding. Forbidding A to press again would lose a valid choice.

This suffices under the stated delivery rules. It needs a source that can
put the press identity on both messages. A receiver cannot invent that link
after delivery. Delayed duplicate presses could revive an ended note. A
reliable way to read current contacts could eliminate event accounting
altogether. Check what the actual boundary provides before carrying over
the design.

## Past the sixth column

Why linger over `historySize = 6` in the [instrument](../assets/one-note.html)?
There is no reason to suspect six is wrong.

> Let the columns run through your hands like a strip of paper. Tie a
> thread from each fingertip to the ink it put down. Feel the slight tug
> when a mark slips off the left edge while you're still attached to it.
> Close your eyes. Which parts of the past could you still pull on?

Close **Follow a press off the edge** and reset before each row. Each
letter toggles that finger. Stop after the echoes and predict the number
the next lift of A will carry.

| Tap | Then | Last six columns | Holding |
|---|---|---|---|
| A B B B B | Echo six times | Six echoes of B #3 | A |
| B B A B B | Echo six times | Six echoes of B #3 | A |

Someone arriving now sees the same display. Open the threads before
lifting A. One reaches back to A #1, the other to A #2. Lift A to check.
Both endings are silent. The difference matters for naming the press
even though it makes no difference to the required sound.

The thread reads the source's live contacts. The display alone cannot
recover the number. Widen the strip to any fixed length and enough echoes
will push the mark out again. To keep the origin perceptible, pin just
the marks still under tension. Their lifetimes would set the boundary
of the view. The question about a column count has fallen away.
