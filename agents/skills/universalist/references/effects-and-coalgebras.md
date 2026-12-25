# Effects, Coalgebras, and Context-Consuming Rules

Use when behavior unfolds over time, effects require multiple interpreters or
strict phase ordering, participants make decisions under partial information, or
local rules repeatedly rebuild structured context. For static indexed
descriptions, context framing, ordered call-by-value effects, or positional
containers, see [Day convolution](mechanics/day-convolution.md),
[Optics & Tambara](mechanics/tambara-modules.md),
[Effects & wiring](mechanics/effects-and-wiring.md), and
[Directed containers](mechanics/directed-containers.md).

## Effect signatures and handlers

Separate operation syntax from runtime execution when logging, retries,
testing, auditing, or simulation are tangled into control flow:

```text
data Operation = ...
data Program   = Pure(value) | Perform(Operation, continuation)
handle : Program -> RuntimeResult | TestResult | AuditTrace
```

Verify that handlers agree on declared observations and exhaustively cover
every operation. When the live question is which resource assertions an effect
establishes or preserves, use [resource-sensitive effects](resource-sensitive-effects.md).

### Worked lowering: component-local plans, globally ordered phases

Components independently declare registration and readiness actions, while
every registration must succeed before any readiness announcement:

```text
Plan = { register: List<Action>, announce: List<Action> }
empty = { [], [] }
combine(p, q) = { p.register ++ q.register, p.announce ++ q.announce }
run(p) = runSequential(p.register); only on success runSequential(p.announce)
```

Unit and associativity follow from list concatenation; composition is **not**
commutative within a phase. Moving a phase-2-only plan past a phase-1-only plan
preserves execution order, while reversing two registrations does not. The
runner owns phase order. If later actions depend on earlier runtime values,
static two-list plans are insufficient—use explicit dependencies or monadic
sequencing. Test within-phase order, cross-phase barriers, empty phases, and
early registration failure with zero announcements.

## Behavioral coalgebras

Model ongoing stateful behavior by transitions plus observations:

```text
step    : State × Input -> State
observe : State -> ObservationResult
```

Having `step`/`observe` is a `structure` claim—it never implies a final
coalgebra.

### State-dependent replies

When exposed interface positions restrict valid replies, retain the dependency:

```text
expose  : State -> InterfacePosition
advance : (s : State, reply : Reply(expose(s))) -> State
```

(`State → p(State)` for polynomial `p(y) = ∑_i y^{E_i}`). Two pending requests
can share the same phase and reply shape yet require different continuations—
preserve operation identity across reversed delivery, replacement, cancellation,
and multi-shot vs. consume-once rules. For temporal adapters between directed
containers, check [backward lift laws](mechanics/directed-containers.md#backward-lift-laws).

### Who can choose an outcome?

Separate actions a participant controls from replies the environment may supply.
Two commands reliably returning `A` and `B` give the caller choice; two commands
that may each return either at the server's discretion expose the same possible
outcomes while guaranteeing neither. Preserve the actual allocation of
authority.

For a promised goal, exhibit **one** implementable strategy: histories
indistinguishable under authorized observations and remembered actions must
trigger the same move; branch on a reply only after it arrives. If the goal
arrives after preparation, the same preparation must serve every promised
selection. Over multiple rounds, check progress under stated scheduling and
failure rules—safe steps alone can loop forever. For single-step guarantees,
see [common actions under uncertainty](mechanics/residuated-composition.md#common-actions-under-uncertainty).

### Separate decision makers

To test whether a global plan is realizable across separated actors in a finite
one-step problem, assign each actor one action variable per local view (reused
whenever that view recurs) and require the joint outcome for every allowed
combination of views.

**XOR/AND parity obstruction:** Two non-communicating devices observe private
bits `x` and `y` (all four pairs occur) and must emit `a(x), b(y)` satisfying
`a(x) XOR b(y) = x AND y`. Every pair admits a solution locally, yet XORing all
four equations cancels every local variable on the left while yielding `1` on
the right—proving no local tables exist. By contrast, `x XOR y` is solved
locally by each emitting its own bit, and one authorized timely message carrying
`x` lets device 1 emit `0` and device 2 emit `x AND y`. Scope the impossibility
strictly to the stated communication boundary.

### Current equality is not behavioral equality

Suppose `NotSent` and `SentConfirmationUnknown` both display `"pending"`, yet
`retry` must `Send` in the first state and `Reconcile` in the second. Quotienting
to the display string makes a deterministic `retry("pending")` impossible.

For a deterministic totalized model (including outputs, effects, and failures
in `Obs`), a sound equivalence satisfies:

```text
s ~ t  ⇒  Obs(run(s, inputs)) = Obs(run(t, inputs))
          for every finite permitted input sequence (including empty)
```

A relation preserved by every step with matching step observations proves this
by induction over finite traces (infinite behavior, divergence, fairness, and
nondeterminism need their own semantics).

### Derive state from continuations

Work backwards from a distinguishing continuation. If crash recovery restores
two jobs identically as `"pending"`, yet `resume` then `retry` requires
different actions, recovery must preserve the distinction before `retry` decides
(e.g. via an authoritative delivery record with intact identity and lookup-error
handling).

For finite deterministic systems with exact finite-trace observations, derive
the minimal exact state space by partition refinement:

1. Group reachable states by identical current required observations.
2. Split any group when an admitted input differs in availability, output,
   effect, failure, or destination group.
3. Repeat until stable (terminates in at most `|States|` splits; every split
   carries an explicit distinguishing suffix witness).

At stability, no exact implementation relying only on retained state can merge
different groups. (A native design may still keep extra distinctions; for
permitted nondeterministic choices, see
[finite relational witness](mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering).)

### Interacting state and effect laws

When operations change admissible state, parameterize transitions rather than
certifying values and mutations separately:

```text
T<I, J, A>  and  then : T<I, J, A> × (A -> T<J, K, B>) -> T<I, K, B>
```

Represent failure and recovery states explicitly; success indices never describe
failed or cancelled paths, and phantom indices alone do not prevent aliasing or
stale external authority.

## Co-Kleisli extension / context-consuming rules

Use when local rules consume structured context `f : W<A> → B` and callers
repeatedly rebuild that context across positions or passes:

```text
extract : W<A> -> A
extend  : (W<A> -> B) × W<A> -> W<B>
then(f, g)(w) = g(extend(f, w))
```

Pure total laws (making `extract` identity and `then` associative; structure
claim, not universality):

```text
extend(extract, w)        = w
extract(extend(f, w))     = f(w)
extend(g, extend(f, w))   = extend(v => g(extend(f, v)), w)
```

### Worked lowering: immutable focused views

Let `View<A>` hold a finite nonempty immutable vector `xs` and valid focus `i`
(handle empty input and out-of-range indices explicitly at the boundary rather
than inventing default elements):

```text
extract({xs, i})       = xs[i]
refocus({xs, i}, j)    = {xs, i: j}
extend(f, w)           = {xs: [f(refocus(w, j)) for j in indices(w.xs)], i: w.i}
```

Suppose `normalizeHere(w) = 2 * extract(w)` and
`validateHere(w) = all(x % 2 == 0 for x in w.xs)`. On `{xs: [1, 3], i: 0}`,
`then(normalizeHere, validateHere)` derives `[2, 6]` and returns `true`.
Two sharp falsifiers: updating only the center yields `[2, 3]` (`false`, stale
neighbors); refocusing by re-fetching a mutable source changed to `[2, 4]`
breaks `extend(extract, w) = w`.

Lower to an existing cursor/loop or staged immutable pass—keep a plain
environment `(E, A)` when no context-reconstruction obligation is removed.
Comonad laws never license extra reads, capability widening, effect duplication,
or parallelism. When explicit positions and composable refocusing witnesses
matter, use [directed-container lowering](mechanics/directed-containers.md#directed-container-lowering).
