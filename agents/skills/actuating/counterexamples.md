# Counterexamples

## Observe and adjudicate

Apply [proof acceptance](construction.md#proof-acceptance) on the exact
subject. Before counterexample-driven selection, reconcile relevant live
evidence (executor reviews, self-review, provider/PR, tests, incidents,
verifiers, and corpus) as folded, non-current, or unavailable. An omitted live
finding keeps the cut open; an unavailable source makes its dependent horizon
incomplete, not clean, without blocking unrelated authorized work or initial
implementation.

Have `$review-fold` project the corpus, preserve original subjects, check
current applicability, and classify proposed laws via
[counterexample admission](../review-fold/SKILL.md#counterexample-admission):

```text
entailed          current witness may create correctness pressure
strengthening     non-blocking follow-up unless accepted authority adopts it
preference        reject as a current correctness liability
new-requirement   reopen Goal authority
underdetermined   seek authority; no correctness mutation from the claim
```

Route self-discovered findings through the same admission without fabricating
executor provenance. A failed execution stays failed; adjudicate whether the
defect lies in the implementation, witness interpretation, oracle, or claim
(never change test expectations merely to agree with the candidate). Pass
`corpus_write_authorized: true` when corpus capture is authorized and
`corpus_write_authorized: false` for `analyze` or absent authority. Rejected
strengthenings must never enter code to placate a reviewer.

## Compile the first loss of guarantee

Return through the [construction decision](construction.md#construction-decision)
with the full admitted basis, combining current and applicable historical
witnesses while reconsidering the whole implementation. Derive required
distinctions and continuations from the accepted source even when every report
proposes the same local patch.

Find the earliest decision after which the promised use can no longer be
guaranteed. Replay the same visible history with a different covered reply,
failure or later caller. Pair the failure with the nearest required use a
tempting fix would exclude. Rebuild the operation that must preserve both
and observe the distinction where the caller relies on it. Where the
pattern can recur, search changed code and in-scope callees, state the bound,
and take new findings through `$review-fold`. Design across causes—one
operation may discharge several obligations while keeping each proposition,
witness, and independent oracle distinct. For feedback loops, delayed effects,
or rule-evasion mismatches, apply
[systemic premises](../first-principles/references/systemic-premises.md).

Separate liability from opportunity: retain useful evidence from rejected
reports without importing their demands. Carry the admitted basis through
[delegation, resumption, and compaction](construction.md#construction-working-set)
and check all deltas—including tests, compatibility, and claims—against it.

**Regression sensitivity control:** For a new or materially changed regression,
establish sensitivity from an applicable failing execution or decisive
independent source argument; otherwise run a focused negative control on the
defective predecessor (or an isolated defect-restoring copy outside the target
worktree) outside an open review epoch with mutation authority, leaving no
untracked probe or scratch files in the repository. Confirm the intended wrong
observation at the implicated transition fails before the fix and passes on the
repair.

## Re-inject confirmed defects

Re-injection calibrates generated verification against real escaped defects
(every current entailed runtime witness admitted by `$review-fold`, regardless
of who found it). Apply according to the software's
[simulation tier](construction.md#simulation-first-correctness) before local
completion, review entry or publication of a fix. Reuse applicable evidence
across those boundaries.

1. **Re-inject:** Run pinned seeds and traces and a fresh sweep on the
   defective predecessor or an isolated defect-restoring copy outside the target
   worktree, outside an open review epoch. Use the applicable simulator, property
   generator, and effect-seam fault injection required by the tier. For confirmed
   sequence defects in stateful or concurrent software, both the real-code
   simulator and property generator must catch the defect. A generator's own
   failing seed establishes its catch when the evidence remains applicable.
2. **Calibrate if missed:** Determine whether the generator missed the deciding
   combination/order/timing or the independent oracle missed the wrong
   observation. Extend the generator or oracle (not a scripted replay of the
   single trace) and re-inject until the law/oracle catches the defect's actual
   wrong observation (an unrelated crash, timeout, or build error is not a
   catch).
3. **Pin:** Pin a seed and trace (or property witness) that fails on the
   defective version. Replay each required pinned witness on the exact repair
   and run a fresh sweep in each required simulator or property generator.
   Require both the replay and the sweeps to pass, including the applicable
   [event-kind coverage](construction.md#simulation-first-correctness).

Build/packaging/documentation defects whose wrong observation is not runtime
behavior use ordinary controls alone (state that classification). False alarms
or simulator/fake/oracle bugs are oracle corrections requiring independent
evidence, never weakened laws. If a required simulator or property generator
cannot express an in-scope defect within the authorized scope, report the
obstruction and apply the ordinary control. The affected coverage claim remains
unresolved until the required harness expresses the defect or the user accepts
the gap.
