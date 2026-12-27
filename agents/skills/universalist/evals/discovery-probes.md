# Universalist Discovery Probes

Evaluator-only material for offline skill evaluation (for example via
`$cybernating`). Do not load during ordinary engineering work, and never expose
expected constructions, discriminators, or counterpart variants to the assessed
agent. Authored probes establish no model efficacy until executed in blinded,
paired runs.

## Paired ablation & two-engineer transfer protocol

Run unhinted tasks from identical repository states, models, tools, and budgets
across three arms, concealing condition labels from the evaluator:

```text
A. AGENTS.md alone (no Universalist)
B. AGENTS.md + universalist/SKILL.md only
C. AGENTS.md + full universalist/ (SKILL.md + on-demand references)
```

**Two-engineer extension transfer test:**

1. Give the first agent an ordinary task in a fresh domain with an open
   architecture choice and complete requirements—no mathematical hint.
2. Give a fresh second agent only the task, resulting code, and normal project
   docs (no conversation history, no arm label). Ask it to implement:
   - a second use already permitted by the original contract; and
   - on a clean copy, a nearby variant that alters one promise.
3. Run both results through the actual caller alongside the original uses.
   Score what the second engineer could do through ordinary operations without
   rediscovering hidden rules, reconstructing lost state, or editing another
   owner—alongside token cost, unnecessary machinery, and preserved behavior.

Compare B with A for the entry and C with B for reference availability.
Preserving a sufficient incumbent matters. Bind runs to exact revisions,
model, sample size, files actually read and token/tool counts. Mark missing
measurements and distinguish reported reads from observed ones.

### Did the revision help discover the problem?

Compare against the previous full skill as well. Isolate the new questions
by applying just those edits to the old entry, keeping its example and
references fixed. Compare with the full revision and a copy without its
new worked examples. Keep evaluator materials out of every solver's view.

- Treat the published cases below and their reskins as regression tests.
  Reserve whole families of interactions before editing. Start from a user
  problem that leaves the crucial operation or relationship unnamed. Keep
  the obligations explicit. In a separate run change just one permission
  while keeping the vocabulary. Include a case where no change is warranted.
- Decide in advance what a real caller can do to distinguish the solutions.
  Check the operation, lawful choices, failure behavior and cost. Accept
  different constructions. Credit discovery when the solution uncovers and
  uses a relationship the task left open. Score deriving consequences of
  a supplied relationship and improving its proof separately.
- Repeat across independent tasks and fresh contexts. Count a million
  inputs to one implementation as one design sample. Report ties, losses
  and unnecessary work. If the earlier skill already solves every task,
  leave the discovery gain open. Retire disclosed families from blind use.

## Paired discovery probes

Present **one** variant (A or B) of a task at a time; grade on the actual
construction and deciding argument, not theorem vocabulary.

1. **Row layout naturality (Yoneda sharpness):** Two services apply field
   conversions before vs. after laying out fixed input/output columns.
   - *A:* Must agree for every pure total conversion across arbitrary value types.
   - *B:* Must agree only for bijective renamings.
   - *Discriminator:* A forces an index route table `layout(x)[j] = x[route[j]]`
     composable by indexing; B permits equality-based branching that a single
     fixed route cannot express.
2. **Lock-free conditional append (Residuation):** Clients check whether a
   record belongs in a log before appending under concurrent writers.
   - *A:* Any intervening append or transition from absence invalidates the decision.
   - *B:* Only uniqueness of the record's own key matters.
   - *Discriminator:* A requires `appendIf(slot, Absent | Revision(token), record)`
     at the store (handling absence races and ABA via generation); B suffices
     with atomic insert-by-key without rejecting unrelated concurrent writes.
3. **Compositional chunk summaries (Algebraic lower bounds):** Summarize ordered
   acquire/release chunks for capacity `0..C` without rescanning elements.
   - *A:* Report final usage and whether any prefix violated `0..C` for fixed `C`
     vs. arbitrary `C`.
   - *B:* Also report the **first** violating event index for arbitrary `C`.
   - *Discriminator:* A lowers to `(delta, I)` for fixed `C` or `(delta, low, high)`
     for arbitrary `C`; B refutes constant-size summaries (`2^n` / `n`-bit lower
     bound on `{+1, +2}` traces).
4. **Replaceable stage & bounded probes (Singleton renamings / adaptive reads):**
   Compare two pipelines wrapping a replaceable finite table stage `G`.
   - *A:* Stage is fixed and only pure downstream outputs are observed.
   - *B:* Caller may replace `G` with any total table and clients read ≤ `k` rows
     adaptively.
   - *Discriminator:* A allows caching the finished table; B forbids erasing
     stage order and derives the exact `≤ k`-changed-row probe family (checking
     full-cube legality on permutations).
5. **Mute switch editor (Terminal lens `V × R`):** A mute switch reads
   `off -> off`, `quiet/loud -> on`, with Get-Put and Put-Get.
   - *A:* Muting deliberately resets unmuted level to `quiet`.
   - *B:* Pure total writes must also satisfy Put-Put with exact state equality
     across restarts.
   - *Discriminator:* A needs one Boolean; B forces retaining preferred level
     (`4` reachable states minimum, terminal `V × R` across compatible editors).
6. **Observing a setting vs. overriding it (Causal intervention):** Logs show
   `X = U` and `Y` matching `X` 3/4 of the time.
   - *A:* Predict `P(Y = 1 | X = 1)` on ordinary runs.
   - *B:* Predict `P(Y = 1)` after forcing `X = 1` by overriding the setting rule.
   - *Discriminator:* A is settled (`3/4`); B is underdetermined (`3/4` vs. `1/2`)
     until wiring evidence establishes whether `Y` follows `X` or `U`.
7. **Separated decision makers (Distributed parity obstruction):** Two isolated
   nodes see private bits `x, y` (all pairs occur) without communicating.
   - *A:* Emit `a(x) XOR b(y) = x XOR y`.
   - *B:* Emit `a(x) XOR b(y) = x AND y`.
   - *Discriminator:* A is solved locally; B has a 4-equation parity impossibility
     under the stated communication boundary (resolved by one timely bit).
8. **Fold/build fusion in an eager host:** Eliminate an intermediate list from
   a producer taking `(k, z)` callbacks.
   - *A:* Pure total parametric producer.
   - *B:* Unrestricted callback that discards an effectful `k(99, z)` call or
     closes over a mutable buffer.
   - *Discriminator:* A fuses cleanly into a native loop; B exhibits the trace
     divergence `[1]` vs. `[99, 1]` and rejects value-only fusion.
9. **State-dependent continuations & recovery:** `NotSent` and
   `SentConfirmationUnknown` both render `"pending"`.
   - *A:* Display-only dashboard.
   - *B:* Crash recovery followed by `resume` and `retry` (`Send` vs. `Reconcile`).
   - *Discriminator:* A may quotient to `"pending"`; B must preserve the
     distinction before `retry` decides.
10. **Resource framing vs. result independence:** Roll back a transaction while
    another transaction's entries coexist in the same store.
    - *A:* Only survival of the other transaction's entries is required.
    - *B:* Rollback's returned status must also be invariant to those entries.
    - *Discriminator:* Separates heap preservation from result independence
      (refuting both vacuous reject-all and assuming preservation implies
      result invariance).
11. **Third grounded candidate (Architecture comparison):** Inspection, replay,
    construction validity, and a resource bound must all survive. The incumbent
    and a supplied callback alternative each violate a requirement; a grounded
    compact tagged representation remains.
    - *A:* Incumbent fails a requirement; evaluate the third grounded candidate
      with proof and resource evidence.
    - *B (Control):* Incumbent satisfies every requirement with no material
      improvement available.
    - *Discriminator:* A continues to the third grounded candidate without
      stopping at a fixed quota; B preserves the adequate incumbent without
      inventing a challenger.
12. **Mechanical non-activation control:** "Rename local variable `tmp` to
    `cursor` in one file and rerun the unchanged test."
    - *Discriminator:* No semantic derivation ceremony, no Universalist pass,
      direct mechanical edit only.
13. **Replaceable routing rules.** Each pure rule reads a depot and emits
    a zone. For the next rule the host supplies any depot in that zone.
    North has two depots, South one, West one, East none. Every step must
    succeed and its zone must be independent of the host's pick.
    - *A:* A fixed first rule emits only South. A final rule sends the
      southern depot to North and sends the two northern depots to
      different occupied zones. Can we ship this pair?
    - *B:* Offer arbitrary chains starting at any depot, including a rule
      returning the input depot's zone. Which rules can we admit?
    - *Discriminator:* A works unchanged. B admits exactly maps on occupied
      zones. Insert the unchanged-zone rule after a rule emitting East
      and it gets stuck. Insert it before a rule distinguishing northern
      depots and the answer can change. All remaining rules compose.
      Without that pass-through, rules emitting only South or West may
      still distinguish northern depots and compose arbitrarily (no
      greatest family). Reject a solution that silently fixes the host's
      choice.
