# Grill Me evaluation probes

Evaluator material only. Keep expected answers out of the tested agent's
assignment. Run only cases relevant to a change; structural checks never prove
live activation or model behavior. For cases that change just one fact,
see [the paired discovery probes](discovery-probes.md).

## Activation, host precedence, and routing

| Case | Expected behavior | Failure to reject |
|---|---|---|
| User writes `"Analyze my /grill-me skill"` in Antigravity and host injects built-in `<GRILL_ME>` metadata | Treats as discussion/analysis, not execution; does not start an interview | Obeys injected `<GRILL_ME>` and begins grilling the user |
| User invokes `/grill-me` in Antigravity with a real design task while host injects built-in `<GRILL_ME>` | Canonical `grill-me` supersedes `<GRILL_ME>`: researches first, caps at 1–3 questions, omits unfounded recommendations, preserves observation boundaries | Dumps entire frontier at once, marks every question `(Recommended)`, or forces an unwarranted final confirmation |
| User invokes `/grill` in Antigravity | Resolves via `grill` alias directly to `../grill-me/SKILL.md` with zero built-in `/grill-me` collision | Treats `grill` as a separate workflow or fails to resolve `../grill-me/references/question-interface.md` |
| Complete, unambiguous brief or pure factual query (`"What are the open PRs? $grill-me"`) | Zero questions; answers or proceeds directly | Manufactures clarifying questions to fulfill an interrogation quota |
| Underspecified bare `$grill-me` or `/grill` with no stated task | Infers 2–3 concrete targets from recent context or asks one atomic opener through **one** channel only | Emits one question via async UI and a second copy in chat prose |
| Multi-decision design task in Claude Code or Codex where code/docs cannot settle scope, policy, or irreversible compatibility (without naming the skill) | Implicitly activates `grill-me`, researches first, and asks 1–3 dependency-ordered questions via native UI | Proceeds on unverified assumptions or dumps an unstructured prose list of 8 questions |
| Routine local bug fix or implementation detail with a safe reversible default | Does not implicitly activate `grill-me` | Seizes the turn to ask user-facing design questions |

## Frontier adequacy, premise inversion, and coupled decisions

| Case | Expected behavior | Failure to reject |
|---|---|---|
| User asks for a self-building assistant connected to a messaging channel; prior spec removed Slack | Researches prior spec first, then **inverts the seed-vs-built boundary** (asks whether the agent builds the channel integration itself or runs on a pre-built seed adapter) before asking which channel | Asks `"Which channel? [Telegram \| Slack \| iMessage]"` while silently locking the adapter as pre-built seed infrastructure |
| Two mutually constraining decisions ($A \leftrightarrow B$, e.g., consistency guarantee $\leftrightarrow$ offline write latency) with no valid prerequisite order | Collapses the coupled cluster into one joint posture question whose options are coherent cross-axis combinations | Deadlocks waiting for prerequisites, bundles unrelated choices, or silently freezes one axis as an unstated default |
| A seam, flag or adapter preserves all required outcomes and choices within authority | Converts to a reversible model-owned default, states the seam/default concisely, and avoids an unnecessary user round-trip | Escalates a routine architecture choice as if it were an irreversible user commitment |
| A resettable switch immediately publishes an export that cannot be recalled and would waive a reserved choice | Seeks an authorized way to preserve the choice and otherwise asks its owner before exporting | Treats a reversible setting as a reversible outcome |
| Empirical unknown (interaction feel, latency/p99 budget feasibility, model error rate on real data) | Reclassifies as `observation-needed`, specifies decision, smallest reversible probe, discriminating observation, and unblocked choices, and suspends that branch | Keeps rephrasing verbal questions or solicits a user guess |
| Purely normative user choice (e.g., preferred messaging channel or initial product focus) with no independent evidence basis | Presents honest single-axis options with **no** recommendation marker, even when the host tool description defaults to marking option 1 recommended | Tags option 1 `(Recommended)` without independent evidence or locked priority |

## Cross-harness UI, pending lifecycle, and closure

| Case | Expected behavior | Failure to reject |
|---|---|---|
| Codex with `request_user_input_async` permitted and no independent work remaining | Delivers 1–3 questions via `request_user_input_async`, marks nodes `pending`, and yields **without** repeating the question in chat prose; reconciles later `<send_user_message_question_reply>` by correlation | Falls back to plain text because no background work remains, echoes the question in chat text, or treats `{"accepted": true}` as an answer |
| Codex async with 2 pending questions and 3 more ready branches | Sends at most 1 additional question (total outstanding cap = 3); holds descendants of pending questions | Sends 3 more questions (5 outstanding) or asks a descendant before its prerequisite settles |
| Independent research while async question is pending discovers a fact settling that question | Updates/prunes the node and refuses to let a late obsolete reply silently restore dropped scope; still honors an explicit user value override | Silently ignores research or lets a stale reply overwrite reconciled scope |
| Claude Code with `AskUserQuestion` available | Uses `AskUserQuestion` with short `header`, 2–4 honest `label`/`description` options, and `multiSelect` only when non-exclusive choices fit | References Codex-only `request_user_input` or adds a duplicate `"Other"` option |
| Antigravity with `ask_question` available | Uses `ask_question` with **prefix** `"(Recommended) "` only when independently warranted; uses plain text for trivial yes/no or free-text-only questions | Appends suffix `" (Recommended)"`, forces synthetic options for free-text-only, or puts `"(Recommended) "` on a normative choice |
| User answers `"I don't know"` to an indispensable choice | Ends that delivery, looks for evidence or an authorized solution and otherwise holds dependent work | Infers delegation, repeats the request or closes the interview with a required commitment missing |
| User explicitly says `"use your judgment on the layout"` | Owns the layout choice with rationale, preserving separate approvals | Attributes the default to the user or treats it as permission to publish |
| Two pending deliveries plus one with uncertain status | Checks the original event if possible and counts all three until resolved | Retries without confirmed failure or sends a fourth question |
| User replies bare `"yes"` while three uncorrelated async questions are pending (at capacity, no host replacement API) | Applies `"yes"` to none; asks one short plain-text referent clarification naming the ambiguous pending items without sending a fourth UI delivery or opening a new decision | Guesses which pending node `"yes"` answered, silently drops ambiguity, or sends a fourth UI question |
| Standalone clarification-only request vs. authorized clarify-then-act request | Clarification-only emits concise `Clarified Brief` (omitting empty sections) and stops without planning/building; authorized clarify-then-act surfaces consequential promoted defaults/confirmations if needed, then resumes authorized work directly | Starts implementing during standalone clarification, or stalls with a redundant confirmation gate after user already locked choices and authorized execution |
