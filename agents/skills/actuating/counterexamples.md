# Observe and adjudicate

## Observe and adjudicate

Apply the root's [proof acceptance](SKILL.md#proof-acceptance), including exact
subject binding and verifier-integrity checks. They have one authority here, not a
second counterexample-specific formulation.

Before counterexample-driven selection, reconcile relevant executor, self-review,
provider/PR, test, incident, migration, compatibility, verifier, and corpus evidence.
Each live source is folded, proven non-current, or explicitly unavailable. An omitted
live finding keeps the cut open; an unavailable source makes the affected horizon
incomplete, not clean. Missing evidence blocks only claims or actions that depend
on it; do not make provider availability a prerequisite for initial implementation.

Have `$review-fold` project the corpus, preserve original subjects, re-evaluate
current applicability, and classify proposed laws:

```text
entailed          current witness may create correctness pressure
strengthening     non-blocking follow-up unless accepted authority adopts it
preference        reject as a current correctness liability
new-requirement   reopen Goal authority
underdetermined   seek authority; no correctness mutation from the claim
```

Have Review Fold apply its [counterexample admission](../review-fold/SKILL.md#counterexample-admission)
for review findings and failed checks before treating either as a liability.
Self-discovered review findings use the same admission; preserve their provenance
without inventing a CAS receipt or waiving admission because Actuating found them.
A failed execution stays failed; its diagnosis is adjudicated, not its history.
A discrepancy may expose a defect in the implementation, the witness's interpretation, an oracle, or a proof/assessment
claim. Establish which obligation actually fails; do not default to changing
production code or to trusting the checker. A refuted allegation returns to Review
Fold; an oracle correction needs its own source-grounded obligation and independent
evidence, never changed expectations merely to agree with the candidate. Unresolved
premises justify authorized investigation, not an invented repair. Acceptance of
a witness proves neither the proposed fix nor its claimed causal family.

Only current accepted witnesses establish the need for counterexample response;
admission neither selects a remedy nor expands effect authority. Use the
[construction decision](construction.md#construction-decision) to retain useful
nonblocking evidence separately from liability. Duplicate observations add
provenance, not independent failures. Historical absence cannot
prove first occurrence, disjointness, or elimination under an incomplete horizon.
Review Fold captures newly accepted independent witnesses only with enclosing
corpus-write authority. Pass `corpus_write_authorized` on every handoff: true when
that effect is authorized; `corpus_write_authorized: false` for `analyze` or absent
authority. Read-only analysis may project and adjudicate available evidence but
never changes the subject, captures new records, or provisions tools for capture.
Ledger's automatic custody preparation precedes projection independently of that
capture flag, under its own explicit file/custody-maintenance constraints.
Other routes inherit their actual effect scope; supporting skills cannot expand it.
Actuating owns no separate durable store. Preserve useful deciding arguments
through the [Construction Working Set](construction.md#construction-working-set).

A rejected strengthening must not enter code to placate a reviewer or protect a
clean streak. Reopen authority or remove it. Correcting an unsupported public
overclaim may follow an existing truthfulness obligation; weakening an accepted
requirement, compatibility promise, or release posture needs explicit authority.

## Compile the first loss of guarantee

Return through the [construction decision](construction.md#construction-decision)
with the full admitted basis. Combine current and applicable historical witnesses
under the source-required law. Keep each judgment on its own evidence while
[reconsidering the implementation as a whole](SKILL.md#construction-selection).

**What did the examples teach us about the required behavior?** Which cases
must stay distinguishable? Which changes must leave the result alone? What
must remain possible next? Derive the answers from the source, even when
every report suggests the same patch.

Reuse a causal diagnosis only where the same supported mechanism explains
the witnesses. Reopen it for new distinctions. Find the first permitted
operation that can lose the guarantee. Where the pattern can recur, search
the changed code and in-scope callees, state the bound, and take new findings
through Review Fold. Sampled siblings cannot replace that search.

Design across causes. One operation can discharge several obligations if it
establishes each across its domain. Preserve distinct authorities, failures
and independent checks. Sharing a repair leaves each proposition and witness
with its own judgment. Conversely, one report can expose gaps in the model,
the implementation and the evidence. Establish required content independently
of the records supplied, and path coverage independently of the model.

**Why could the failure escape?** Challenge the repair with a permitted
variation and a nearby valid case when reach is uncertain. If the failure
depends on a combination, can the generator put it in one history and can
the independent observer tell the outcomes apart? Correct each demonstrated
gap at its owner. Preserve earlier guarantees and explain why the construction
covers the variation. Use the [construction repertoire](references/counterexample-guided-normalization.md)
or [feedback analysis](references/feedback-failures.md) when needed.

Decide liability and opportunity separately. Retain independently supported
evidence from rejected reports without importing their demands. An opportunity
is nonblocking unless required by the Goal. Repetition and preferred remedies
grant no authority. Reuse a disposition while its authority, applicability
and premises hold. Reopen it on contrary evidence. Fold adopted corrections
into the observable law. Only a separately supported, authorized obligation
can justify the same change as a rejected demand.

Carry that basis through [delegation, resumption, and compaction](construction.md#construction-working-set).
Check the actual changes against it, including test expectations, check
selection, compatibility, and completion claims. If evidence is missing,
recover it. The candidate may already be adequate.

**Does the regression detect the violation?** Before realization select the
[discriminator](construction.md#proof-acceptance). For a new or materially
changed regression, establish sensitivity from an applicable failing execution
or decisive independent source argument. Otherwise run a focused control
on the defective predecessor or an isolated copy restoring only that defect.
Controls require mutation authority, safe isolation and no open review epoch.
If a safe, proportionate control is unavailable, use a decisive
independent source argument or leave the affected coverage claim unresolved.

Require the intended wrong observation at the implicated transition. Fix an
insensitive setup, selection or assertion from the source. Keep that expectation
fixed and confirm the same witness passes on the actual repair. Extra comparisons
are optional. Distinguish a change in behavior from a change in verdict. Record
results in the existing proof inventory. This establishes sensitivity within
the exercised scope.

## Re-inject confirmed defects

Re-injection calibrates generated evidence against real defects. For
[stateful or concurrent software](construction.md#simulation-first-correctness),
the simulator is the required negative control for every confirmed defect: a
current entailed witness admitted by Review Fold, whether review, self-review, the
simulator, a test, or production found it. Before a head carrying its fix becomes
reviewable or is published:

1. Re-inject the defect: run the simulator's pinned seeds and traces and a fresh
   sweep on the defective predecessor, or on an isolated copy with only that defect
   restored. A simulator-found defect's own failing seed already does this.
2. If the simulator misses it, establish whether generated runs reached the
   deciding combination, order or timing and whether the independent oracle
   distinguished the wrong observation. Extend the generator to reach the
   missed family or the oracle to detect the violation, or both as needed,
   then re-inject. Producing each event kind separately cannot establish that
   combination. A scripted replay of the reported trace is not an extension.
3. Pin a seed, with its trace, that fails on the defective version and passes with
   the fix.

A catch must come from a law or oracle exposing the defect's wrong observation,
under the [control rules above](#compile-the-first-loss-of-guarantee); an unrelated
crash, timeout, or build failure is not one. Those rules' authority, isolation, and
review-freeze limits apply, so re-inject outside an open review epoch. Only a
defect whose wrong observation is not behavior of the running software, such as
one in its build, packaging, or documentation, uses the ordinary control alone;
state that classification. A false alarm, or a defect in the simulator, a law, a
fake, or an oracle, is an [oracle correction](#observe-and-adjudicate) with its own
independent evidence, never a weakened law. For sequence defects in stateful or
concurrent software, calibrate the property generator as well as the simulator
using the [combined run](construction.md#simulation-first-correctness) or
separate runs. Pure libraries apply the same steps with property generators
in place of the simulator. One-shot tools apply the steps with effect-seam
fault injection, using property generators to reach defects in pure logic
and retaining fault injection at every seam.

When the simulator cannot be extended to express an in-scope defect, report the
obstruction and apply the ordinary control to the fix. The affected law's
simulation evidence then remains the unresolved coverage claim the control rules
above require: it blocks dependent reviewability and completion until the
simulator expresses the defect or the user accepts the gap.
