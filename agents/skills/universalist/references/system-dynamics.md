# System Dynamics at a Boundary

Use when a boundary claim depends on accumulation, feedback, delays, adaptive
policy, causal overrides, or recovery. Trace only the causal extent needed to
decide the design or falsify its assumptions.

## Separate explanation from enforcement

The causal boundary explaining a failure may be wider than the owner needed to
prevent it. Name the required observation first: bounded local storage, bounded
aggregate work, deadline, progress, and recovery are distinct claims.

For any input, sink, resource, or actor assumed independent, ask whether the
candidate's behavior changes it within the relevant horizon. Track displaced
work across callers and consumers—a bounded local queue can shift backlog into
caller retry storms. Causal reach never automatically merges ownership.

## Reconstruct only the dynamics that matter

- **Accumulated state:** identify what persists, its units, initial condition,
  inflows, outflows, and regulators. A reserve absorbs bursts without raising
  sustainable throughput.
- **Feedback:** trace a consequential observation through age/staleness, policy,
  action authority, and resulting state change; check whether the loop
  stabilizes or amplifies.
- **Timing and regimes:** include pending in-flight effects, delays, saturation,
  and competing controllers. Do not assume a relationship measured in one regime
  survives an intervention or regime shift.

### Observing a setting and overriding it

A controller normally sets `X = U` for a fair bit `U`. Its output `Y` follows
either `X` or `U`, with an independent flip 1/4 of the time. Both wirings induce
the exact same observational joint distribution over `(X, Y)` (`00, 01, 10, 11`
with probabilities `3/8, 1/8, 1/8, 3/8`). That settles passive reporting:
`P(Y = 1 | X = 1) = 3/4` in both models.

Now **override** `X = 1` by replacing only the setting rule while `U` stays
fair. `P(Y = 1 | do(X = 1))` is `3/4` if `Y` follows `X`, and `1/2` if `Y`
follows `U`. No amount of additional passive logging distinguishes them—establish
which dependency survives intervention or inspect the actual wiring.

## Lower to the smallest sufficient owner

Prefer native admission/reservation ownership, explicit pending state, policy
parameters, cancellation, or backpressure over a controller framework. Close
local feedback locally; coordinate shared budgets where the law requires it. For
adaptive requirements, separate the hard law from the policy allowed to vary
and the authority allowed to revise it. Preserve disturbance, degradation, and
recovery behavior when removing slack—keep required pending state even when it
does not alter the current display.

## Worked discriminator: lawful retries, growing work

Each request is valid and idempotent, yet timeouts trigger retries that add
load, delay completion, and trigger more timeouts. A queue bound does not bound
in-flight retries elsewhere, and result idempotency does not make attempts
resource-free.

Distinguish this feedback loop from fixed insufficient capacity or malformed
inputs. A shared admission budget covering original and retry attempts bounds
outstanding work if every admission and release is accounted for—while still
separately retaining service, scheduling, and workload assumptions for deadlines
or completion (blocking all work fails required-valid behavior).

## Claim limits and invalidation

Separate structural bounds, conditional response models, observed recovery, and
stability/progress claims. State the disturbance range, horizon, and external
assumptions actually used, and name what workload, timing, policy, or dependency
change invalidates the argument.

Source: Donella H. Meadows, *Thinking in Systems* (2009), pp. 18–24, 51–58,
76–85, 95–99, 106–110, 156–160, 177–178.
