# Distinguish dormant capability from redundant burden

When a change removes a buffer, fallback, recovery path or feedback channel,
follow a real interruption from the affected state to the required outcome.
Use evidence already available in the enclosing task.

## Establish the role under the required disturbance

Normal-path inactivity is not evidence that a surface has no work. Identify the
accepted disturbance or recovery obligation, the state/resource it preserves,
and the concrete path that uses it. Bind the claim to the relevant failure model,
reserve, replenishment/consumption rates, and recovery horizon. Do not invent a
disaster requirement to retain an otherwise unsupported abstraction.

Distinguish a reserve that absorbs a burst from a mechanism that restores capacity.
A larger queue may postpone exhaustion without increasing sustainable throughput;
removing all spare capacity may preserve average throughput while losing required
recovery. A finite reserve can be sufficient for a finite accepted job. Size and
timing need workload evidence, not a universal buffer ratio.

For feedback, identify the observation, its age, the decision it changes, and the
actor's actual ability to respond. A second alert that cannot change an action
may be removable; a quiet channel that enables required recovery may not be.
Source and behavior evidence decide the role, not the label "control point."
When removing a throttle, queue bound or backoff risks retry storms or feedback
amplification, check
[system dynamics](../../universalist/references/system-dynamics.md).

## Cut the surface only after its obligation is discharged

Compare the incumbent with the proposed lower primitive under the relevant
disturbance and recovery, including pending work and later permitted operations.
Show that the role is unnecessary under the accepted contract, derived from a
retained owner, or preserved by an adequate successor. Name the actual successor
and residual costs. Fewer layers or successful steady-state samples do not prove
the recovery obligation has moved.

For example, a lease-expiry reaper may reclaim stalled jobs after a process
crash even though healthy runs finish within milliseconds. If a durable queue's
visibility timeout already reclaims abandoned work across the same crash
boundary, prove that its lifecycle covers the reaper's remaining duties before
removing the wrapper. If the replacement only clears leases on graceful
shutdown, the similar API does not establish crash coverage. A permanent reaper
may be the rightful owner.

Independent verification and production recovery have different roles. A test can
show that recovery works; it does not perform recovery when production fails.
Conversely, retaining a production fallback does not by itself justify every test
or duplicate guard around it. Apply the existing owner and oracle criteria to each.

If the remaining role is uncertain, identify the smallest check that could
settle it. For example, kill a process mid-flight after it acquires a lease but
before it checkpoints progress. Does the proposed successor reclaim the work
within the accepted recovery horizon without executing a second external effect?
Use only failure windows and guarantees in the accepted contract.

Source: Donella H. Meadows, *Thinking in Systems: A Primer*, edited by Diana
Wright, Earthscan, 2009: stocks and flows pp. 18-24; resilience pp. 76-78;
hierarchy and subsystem purposes pp. 82-85; buffers pp. 149-151. The software
examples and obligation-preserving deletion rule are engineering adaptations.
