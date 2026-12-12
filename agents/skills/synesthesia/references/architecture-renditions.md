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
