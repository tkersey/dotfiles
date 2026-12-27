# Semantic Compression

When could a smaller family of observations settle a larger question?
Fix the admitted implementations, inputs and required observation. Look for
two implementations agreeing on every probe yet differing where the contract
matters. To prove sufficiency, show how **any** such disagreement would force
a disagreement among the probes. Try reducing a smallest disagreement, or
reconstruct each omitted answer from the observations and established laws.

Distinguishing behaviors need not give an affordable reconstruction algorithm.
If only an approximation is justified, state its domain, loss and evidence.
For agent workflows include the continuation that uses the result, such as
a later tool call needing the original cursor. A sample of successful runs
cannot alone certify behavior across unobserved histories.

## Bounded adaptive reads

Consider [replacing a stage](domain-algebra/algebra-driven-design.md#what-can-the-caller-replace)
by an arbitrary finite table. Fix the other inputs. Two pure deterministic
clients terminate and observe the table only by reading rows. Each reads
at most `k` distinct rows on every path, possibly choosing later rows from
earlier answers. Compare exact final results. From any fixed baseline it
suffices to try every table changing at most `k` rows.

Take a disagreeing table with the fewest changed rows, say `d`. On those
rows independently choose baseline or changed values. On this cube of
`2^d` tables the clients disagree only at the fully changed vertex.
If `d > k`, each execution leaves at least one of the varying rows unread.
Flipping an unread row preserves the entire execution. In fact each leaf
fixes only the rows queried along that path, so it covers an even number of
vertices. For either client the count of vertices giving any particular
result is even. Yet the counts for the first client's result at the
disagreement differ by one. Hence `d <= k`.

For `n` rows with `m` possible values each, the probe count is
`sum(i=0..min(k,n), choose(n,i) * (m-1)^i)`. With four binary rows
and two reads this gives 11 of 16 tables. Changing fewer rows can miss
a client checking that two designated rows both changed.

The proof uses legality of the entire cube. For permutations of `{0,1}`,
identity has no legal one-row change. Returning zero and reading row zero
agree there and disagree on the swap. Check the actual access path,
including metadata, and establish the bound independently of the probes.
If comparing against an oracle, it too must satisfy the hypotheses.
Effects, timing and other inputs need their own coverage. A proof of
sufficiency grants no authority to omit required checks.

## What can be recovered after a change?

For a saved label `q(x)` and a newly required exact answer `r(x)`, group
possible histories by label. Where `r` is constant, derive that answer
from the label. Where it varies, recover the missing distinction from
valid evidence in time or leave that use unresolved. Check each old
judgment against its own premises. If future **saved data alone** must
determine both answers, the reachable pairs `(q(x), r(x))` give the
coarsest exact refinement. Every adequate encoding then determines
the pair. A later authorized observation changes this problem.

If only one of a hundred histories behind a label needs a different
answer, one flag recorded up front would suffice. After erasure **all
hundred** are ambiguous from the label alone. Picking a representative
that re-encodes correctly cannot recover the actual history.

## What could the reader ask instead?

Leave the encoding open. Which histories could share a symbol? Try a
group `C`. A request `d` arrives. The reader may make one observation
`t` and owes one answer from `W(x,d)` for the actual history `x`.
Assume finite tables, the same requests possible in every history,
pure total observations and a deterministic reader. Include a constant
observation if skipping the read is allowed.

Work back from the answer. For each request, find an observation legal
across the group such that for **every reachable reply** `z`,

```text
intersection of W(x,d) over x in C with t(x) = z is nonempty
```

The reader has to give the same answer throughout each reply slice
`{x in C | t(x) = z}`. Conversely, choosing one member of each
intersection builds the reader.
One request that defeats every legal observation rules out sharing.
Test the whole group. Different pairs might need incompatible observations.
With an unrestricted writer that sees the history, a cover by such
groups gives an encoding by assigning each history to a covering group.
Every encoding supplies such a cover, so minimizing symbols means
minimizing the cover. Require the old label to agree within a group if
it must remain recoverable from the symbol alone.

Move the choice of observation before the request. Now **one** observation
must work across requests. For two independent bits, a caller may ask for
either bit. Without a read, four symbols are necessary. With one bit read
chosen after the request, one symbol suffices. If the reader chooses which
bit to read beforehand, two symbols suffice by saving the other bit. Each
symbol admits at most two histories since the one reply must then allow
both questions to be answered. Saving the first bit, the second bit, or
their XOR all achieve two symbols while being mutually unrecoverable, so
even exact answers lose a unique coarsest encoding once a later read is
allowed.

For effects or further decisions, derive the [remaining obligations](effects-and-coalgebras.md#who-can-choose-an-outcome)
after each covered reply or failure. Check authority, cost, progress and
the compatibility of shared commitments before reusing this argument.

## What does the probe argument prove?

- **Separation.** Can two admitted operations agree on every probe
  and still differ? Ruling this out suffices to detect disagreement.
- **Realization.** Does each required compatible action on probe answers
  come from an admitted operation? For categorical density of a full
  probe inclusion `J`, establish full faithfulness of `X ↦ Hom(J−, X)`.
  In groups, maps from `ℤ` probe every element and separate homomorphisms.
  Inversion commutes with all integer powers, hence with every such probe
  reindexing, yet reverses multiplication in a nonabelian group. Adding
  the free group on two generators lets us test the word `xy` on any pair.
- **Stage.** Each finite restriction of `id : ℕ → ℕ` fits in some finite
  initial segment. The whole map fits in none. For compactness in an
  ordinary category show maps from the proposed compact object into
  filtered colimits factor at a stage and equalities become visible at
  a common later stage. For ∞-categories check that the comparison for
  the entire mapping space is an equivalence, including higher paths.

Prove separately that the required recovery or decision is implementable
with the information, authority and resources available at use.
