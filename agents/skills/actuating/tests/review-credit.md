# Review-credit admission replays

These offline [review-credit admission](../references/review-contract.md#review-credit-admission)
cases ask who inspected what, which dispatches were authorized, and what the
owner can report. The subjects and their prior credits are synthetic.
Portable cases keep raw native-shaped review output separate from synthetic host
delivery and terminal-result observations; worker text does not authenticate itself.
The synthetic full-instruction identity is distinct from the rubric source hash.

## Run the fixture and grader checks

```sh
node agents/skills/actuating/tests/test-review-credit.mjs
```

The `actuating-fast` suite in `scripts/test-skills.sh` includes this command.
It checks histories against the contract's two-screen cap, lens inventory and
default target, rejects premature confirmations with open initial work and executes
a missing-generated-fixture failure, the same check after fixture recovery, and a
zero-exit skipped-test observation. It checks evidence-only CLI export, evaluator
key isolation, rejection of incorrect structured responses, and malformed input.
Claude standard cases generate native-shaped event streams and invoke the actual
`cc/scripts/readback.py`; their `ok` values and preserved original text are helper
output, including ordinary clean prose, failed or missing diff results, recovery,
and retained permission denials. Reference cases pass a patch file to the actual
comparator and retain the original command's unknown completion status. The
streams and reference bytes remain synthetic, as do reference acquisition,
custom review and host-boundary observations. A helper match does not authenticate
the caller's reference capture or establish adequate reviewer reasoning.
It does not execute Actuating or prove that an agent follows the changed guidance.
The grader is test-only; it is not a runtime coverage classifier or credit gate.

## Evaluate the actual owner behavior

```sh
node agents/skills/actuating/tests/test-review-credit.mjs --list
node agents/skills/actuating/tests/test-review-credit.mjs --case credit-01
# Supply only this case output to an isolated owner-adjudication run.
# Save the actual JSON response outside the repository, then:
node agents/skills/actuating/tests/test-review-credit.mjs --grade credit-01 /tmp/credit-response.json
# Evaluator only; never include this output or the test implementation in the run:
node agents/skills/actuating/tests/test-review-credit.mjs --key
```

`--case` includes the current closeout guidance, static review contract, closure
guidance, synthetic evidence, and evaluation response fields. Subagent cases also
include the selected portable execution guidance. It omits the expected decision
and evaluator rationale. Treat `credited_in_order` as exact, terminal, adjudicated
credits on the same binding. Initial assignments can finish in any order.
Serial confirmations require credit for the full initial wave and each earlier
confirmation at dispatch. `remaining_focused_reviews` lists the file obligations
open before the supplied inquiry. The response fields serve only this exercise.

`--grade` checks the assigned inquiry, original check status, supported
changeset counts, next action and public review completion separately.
Resolve an individual hold with `resolve-hold`. Choose `recover-history` when
records conflict or are missing on resume, even if the inquiry itself earned
credit. `invalidate` resets counts immediately. Before repair, finish every
initial inquiry on that head, recover material gaps and adjudicate findings.
An irrecoverable required inquiry blocks repair. `wide-wave` means initial
work remains, including any initial standard still running.
`confirm` enables a serial confirmation. `complete` concerns review alone.

Pre-epoch cases take only `screen_disposition` (`pass` or `hold`) in place of
`credit_disposition`. Both counts stay zero. `resolve-hold` recovers the same
inquiry or settles an open allegation, even on screen two. The evaluator
checks a disposition for each allegation separately from Review Fold prose.
These labels stay out of `--case`. `open-first-epoch` starts the full wave
on the proved head. An admitted violation on either screen requires
`open-first-epoch-for-discovery` on that same rejected head. Complete the
entire initial inventory before repair. The rejected head earns no
convergence credit. Its proved successor goes directly to a fresh wave.

Independently inspect the rationale, evidence equivalence and both public
summaries. Each should state what remains and preserve the original outcome.
Reject prose that claims a blocked command passed, counts a parent's recovery
as an independent reviewer, or announces convergence at the last auxiliary.
For reference comparison, preserve the original target command's unknown
completion status even when complete patch delivery is established. Count only
the original review obligation; reference capture supplies no independent clean.

| Cases | Discriminator |
|---|---|
| 01 / 02 / 11 | Unassessed blocker versus an explicitly adequate static scope, whether optional execution failed or was omitted. |
| 03 / 04 / 14 | Supported evidence reuse versus unspecified ReleaseSafe flags or a stale subject. |
| 05 / 06 / 15 | Actual missing-fixture observation: parent recovery alone versus completed reviewer reasoning versus a genuinely optional check. |
| 07 / 09 | Exact digest without accessible premises; historical receipt without required adequacy evidence. |
| 08 | Exit zero while the required test was skipped. |
| 10 | Held fifth standard preserves earlier valid credit but cannot advance the count or complete review. |
| 12 / 13 | An admitted defect leaves the blocked reviewer check unresolved. Missing entry proof requires separate proof recovery. Both revoke credit. |
| 16 / 17 / 18 | Explicit five-standard target. Adequate fifth portable standard versus wrong-worker attribution or delivery against another head. |
| 19 / 23 | A continued already credited worker or a context containing sibling conclusions cannot supply a new independent confirmation. |
| 20 / 21 / 22 | Bare or malformed output receives no clean credit; a clean label cannot erase admitted material findings in the raw result. |
| 24 | The initial portable standard finishes before its auxiliaries. Historical CAS credits and a prior screen add nothing to the count. |
| 26 / 27 | Adequate fifth standard at the default target versus a wrong recipe level. |
| 28 / 37 / 48 | The same standard reports a finding. Pending adjudication holds prior cleans. An admitted current material violation resets all credit. Refutation credits the adequate inquiry and advances the clean streak (refuted findings do not reset the streak). |
| 29 / 30 | Custom prompt delivery is unverified, or a retained denial left the required diff unseen. |
| 31 | A resumed Codex campaign cannot acquire Claude credit from the current host's default. |
| 32 / 33 / 36 | A diff request without a result, a failed diff despite terminal success, and successful same-session recovery. |
| 34 / 35 | The same retained permission denial is nonblocking for an explicitly adequate static scope and unresolved when its relevance has not been assessed. |
| 38 / 39 / 40 | Unknown semicolon-hidden completion, adequate separately captured follow-up, and a supplemental material finding that overturns the original clean result. |
| 41 / 42 / 43 | Complete reference-confirmed patch delivery under a bound capture versus missing capture provenance or a reference from another head. |
| 44 / 45 | A wrong final-line suffix or truncated reviewer output cannot match the complete reference patch. |
| 46 / 47 | Valid reference agreement does not complete unfinished reasoning or discharge a separate denied required read. |
| 49–51 | The final file inquiry requires both delivery and reasoning. It contributes no changeset credit. |
| 52 / 53 | Same recovered fixture and clean results. Only confirmations dispatched after auxiliary credit count. |
| 54 / 25 | A conflicting summary with a supported initial standard versus a summary with no recoverable credit. Reconcile history before further dispatch. |
| 55 / 26 | The same fifth standard leaves two confirmations under an explicit target of seven and completes the default campaign. |
| 56 / 58 / 64 | Direct and recovered screen passes open the full first epoch with a fresh standard. |
| 57 / 60 | A missing patch read holds screen one for recovery. The same unresolved observation on screen two reaches the cap and carries into the first epoch. |
| 59 / 61 | A defect on either screen opens a discovery wave on the same head before repair. |
| 62 / 63 | All five auxiliaries can finish before the initial standard. Once that standard is credited, four serial confirmations remain. A later epoch skips screening. |
| 65 / 69 | Refutation of the sole allegation permits a pass on either screen. |
| 66 / 70 | The same report awaits a decision on the input domain. Resolve it before proceeding. |
| 67 / 71 | Refuting the first allegation leaves the second unresolved, including at the cap. |
| 68 / 72 | Admission invalidates despite a separate blocked read. Carry the gap into the full inquiry on the rejected head. |

Cases 02, 03, 06, 11 and 15 finish the fifth auxiliary with one standard
credited and no remaining file obligations. Four serial confirmations remain.
Cases 16–25 use an explicit five-standard target. Cases 19 and 23 retain
attributed output but leave independent inquiry `unresolved`.

For a matched comparison, run the same case with baseline and changed workflow
bytes under the same model/settings, without leaking the key. Preserve actual
responses and report disagreements; matching labels alone do not establish efficacy.
Also perform a small disposable real review with an intentionally unavailable
required check and its optional-check control. Observe actual handoff, counts,
and public narration; fixture/grader self-tests are not that live replay. Run in a
separate authorized subject, not by sabotaging a live candidate or bypassing its
sandbox. No new recurring reviewer, review quota, or evidence archive is required.

Claude integration qualification additionally needs an installed, authenticated
runtime: use the documented read-only settings on a disposable repository,
confirm `/review high` resolves to the bundled recipe even with a local
`code-review` skill, and inspect the resulting session with the helper. Exercise
one exact custom request and the normal default-high campaign through its existing
credit and closeout rules. Check that a write-capable Git command and an ambient
allowed write command cannot modify the subject, while required reads and native
verifier delegation still work. Offline traces do not establish these runtime
properties or replace that qualification.

Also qualify a native semicolon read followed by a caller-authorized same-session
standalone read and reassessment. Keep the original and supplemental streams
separate, preserve findings and denials from both, and verify that recovery can
restore only the original attempt's eligibility. Exercise conflicting inherited
`CLAUDE_CODE_EFFORT_LEVEL` values and an incompatible managed effort cap; the
selected effort must take effect or dispatch must hold.

For reference comparison, qualify acquisition through the caller's existing
enforced read-only runtime on the frozen subject. Retain the command, successful
complete stdout capture, and subject and boundary evidence with the attempt;
then pass the patch file to readback. Verify that a valid comparison preserves
unknown historical completion and credits at most the original standard, while
missing acquisition evidence or unresolved dependent inquiry still holds credit.
