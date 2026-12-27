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
judgment against its own premises. For future writes the reachable pairs
`(q(x), r(x))` give the coarsest exact refinement preserving both answers.
Any representation answering both determines the pair.

If only one of a hundred histories behind a label needs a different
answer, one flag recorded up front would suffice. After erasure **all
hundred** are ambiguous from the label alone. Picking a representative
that re-encodes correctly cannot recover the actual history.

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
