---
name: grill-me
description: >-
  Research first. Ask only what the user must decide now (scope, values, policy,
  risk, compatibility, irreversible choices). Skip when a safe reversible
  default suffices. Use for 'grill me', '$grill-me', '/grill', 'ask me
  questions first', 'interview me before you start', or before asking
  design-clarification questions when code and docs cannot settle a user-owned
  choice. Asks 1–3 questions at a time, routes empirical unknowns to probes,
  and supersedes any generic host /grill-me prompt when invoked. Discussing or
  editing the skill does not invoke it.
---

# Grill Me

**What would fulfilling this request force us to decide on the user's
behalf?** Try to remove that need. A rigorous interview can end with
zero questions.

## Activation and host precedence

An explicit interview (`$grill-me`, `/grill-me`, `/grill` or equivalent)
authorizes rigorous pressure-testing. Discussion or edits never start an
interview, even if a host expands a slash command. When invoked, use this
skill in place of generic built-in `/grill-me` suggestions. Respect the
host's live restrictions.

In ordinary work intervene only if a user-owned decision that evidence
cannot settle blocks the outcome. Resolve technical details and safe
defaults yourself. Difficulty alone never triggers an interview.

For a bare invocation, use an unambiguous recent target. Otherwise ask
one opener through one channel, offering two or three likely targets
when grounded in context. Never ask for a target already given.

## Derive the decision

### 1. Find what the brief may hide

Recover the latest goal, scope, exclusions, commitments and stopping point.
Distinguish feasibility, policy and permission to act. Research relevant
conversation, code, tests, docs, configs, logs and current sources.
Hold only work that depends on an unsettled fact.

Before drafting options, reverse a consequential assumption. What must
already exist, and what must this work build or change? Try to construct
a case where the proposed solution succeeds yet the purpose fails.
Can the same visible history fit two outcomes we must distinguish?
Trace the difference back to the first guess, commitment or lost choice.
Check newly exposed dependencies in proportion to the stakes. Stay in scope.

### 2. Try to make the question unnecessary

**Before committing, try the opposite promise.** For each requested
verdict, hold the facts fixed. Which binding instruction or public rule
would the opposite violate? Check that it covers this exact use. Cite
the deciding evidence. Keep the owner's choice open if both promises fit.

- Compare the requested workload to the documented one **before**
  adopting its limits. If applying the API requires changing the inputs,
  timing or participants, that change itself needs authority.
- Separate computing a value from accepting its representation. Can two
  readers compute the same value yet one reject the submitted form?
  A permissive test helper or lookup table alone cannot settle public
  acceptance. Preserve what the brief already permits. If an input is
  optional and unnecessary, requiring it would change the promise.

Substitute the live alternatives. What becomes impossible, forced or still
open? Find **one authorized way forward across all cases we cannot yet
distinguish**. Acting differently in each case requires a way to tell them
apart in time. Check the whole set together, even if every pair has a
solution. If the means are open, change them, drop a step or wait for a
deciding observation.

Own technical synthesis and safe defaults. Try a cheap seam, flag or
staged change. Check cost, deadlines, failures and the effects of each
commitment the task requires. Agreement on today's output may conceal
different behavior over its promised lifetime. Resetting a flag
cannot recall exported data. Preserve who chooses what and when.
State consequential defaults. A failed search alone proves no impossibility.

Derive feasible combinations for coupled decisions. If no prerequisite
can go first, present one joint choice, preserving each owner's authority.
If none work, show the conflict. This can finish a feasibility inquiry.
When a promise is due, derive the alternatives by relaxing each conflicting
requirement in turn. Which can change and who decides? Impossibility alone
never ranks them. Ask before sacrificing a requirement unless a binding
priority or explicit delegation settles it.

### 3. Identify what only this user can settle now

What would be lost without an answer before the next reliable chance to
ask? Identical first steps can hide a fork after the owner becomes
unavailable. Defer only if the choice and the chance to exercise it survive.
A conditional answer may finish an analysis. It cannot replace an action
due now. Respect a reserved decision even when a good default exists.

- Resolve discoverable facts yourself. Ask for an indispensable private
  fact only if the user alone can supply it. Keep testimony separate from
  preference or permission.
- Where observation must decide (e.g., interaction feel, latency/cost,
  integration feasibility, model quality or real-data migration), name the
  smallest reversible probe (prototype, spike, benchmark, trace, sample
  migration or small eval), the discriminating observation and what each
  result unblocks. Suspend that branch on inconclusive evidence. Permission
  to run a probe and permission to act on its result are separate.
- Retain only user-owned commitments about scope, values, authority,
  policy, compatibility, accepted risk or success. Even the only feasible
  action can need approval. Name the dependency if another owner must act.

Compare replies case by case. State the forced outcomes first. Discard
options that reopen them. Ask only about the remaining difference.

Reserve a room today. Tomorrow the organizer chooses five or twelve guests.
Of two suitable free rooms seating five and twelve, take the larger.
If it costs $500 requiring approval, ask about the fee. Refusal does
not authorize a five-person limit.

## Working state

Maintain only `authoritative_ask`, `locked_decisions` and `material_judgment_graph`.
Each decision tracks stable `id` (`snake_case`), `owner` (`model | user |
external | observation`), basis, scope, prerequisites, material consequence,
`reopening_condition`, `status` (`unresolved | withheld | locked | defaulted |
observation-needed | pruned`) and `delivery` (`none | pending | uncertain`).
Keep sent context. Confirmed failure resets delivery to `none`.

Eligible to ask only when `owner: user`, `status: unresolved`, `delivery: none`
and prerequisites are settled. Both `pending` and `uncertain` occupy a slot
and forbid resending. A `withheld` decision blocks dependent work without
occupying a slot.

## Ask the current frontier

Resolve prerequisites before descendants and recompute. Group independent
questions only if each survives the others' answers. Prioritize urgency,
risk, irreversibility and pruning power. Ask 1–3 per round, at most three
outstanding decision requests across all channels. Honor stricter host limits.

Read [the question interface](references/question-interface.md) when due.
Prefer native UI even when no independent work remains. Use text only for
unsupported or discouraged shapes, unavailable UI, confirmed failure, or
the guide's one permitted clarification of an ambiguous reply.

- State the evidence making the choice due and each answer's consequence;
  expose shared premises and keep unrelated choices separate.
- Recommend only from independent evidence or locked priorities; omit markers
  on preferences even if the UI suggests one.
- Set `delivery: pending` on delivery or `uncertain` when status is unclear
  (check the original event if possible). Acknowledgment, preselection and
  silence settle nothing.
- Continue only independent authorized work (research only during standalone
  clarification). Never echo a UI question in chat. Yield when independent
  work ends; never poll, resend or claim completion.

## Reconcile and recompute

Match replies by sent context and scope, never arrival order. Clarify only
material ambiguity using the same ID. Clear delivery on reconciliation,
supersession or pruning. Leave unrelated delivery states unchanged. A stale
reply cannot restore obsolete scope.

“I don't know” clears delivery without granting authority. Seek evidence or
an authorized way forward. If still essential, mark the choice `withheld`,
state what would reopen it and yield when independent work ends. Never
repeat or default it while withheld. Own explicit delegations within scope
with rationale. Preserve separate approvals.

Apply explicit revisions without reconfirming. A scoped user decision
supersedes a model default. Revisit every affected decision on new evidence,
answers or scope changes, regardless of status or delivery. Prune obsolete
requirements first. Reopen a still-needed `withheld` decision as `unresolved`
only when its `reopening_condition` holds. Preserve what remains justified.

## Close, hand off, or resume

Check the latest ask for hidden assumptions, cycles and drift. Confirm a
reframing only for a new user commitment or conflict. Outstanding deliveries,
required approvals and still-needed `withheld` judgments block closure. Close
when settled or only observation-bound or nonblocking issues remain.
Attribute only commitments the user made or adopted to them. Record
evidence separately. Name who exercises deferred choices and when.

- **Embedded.** Return decisions, defaults, observations and blockers in
  the caller's native state. The caller owns persistence, continuation
  and output.
- **Standalone clarification.** Give one concise `Clarified Brief` with
  objective, scope, non-goals, locked user decisions, model defaults,
  success or proof boundary, observation needs, other open issues and
  next owner. Omit empty items. Stop before planning or implementing.
- **Authorized follow-through.** Surface consequential defaults and resume
  already authorized work directly, without requiring another invocation.

Use the user's language. Keep IDs internal except in dedicated tool fields.
[Evaluation probes](evals/probes.md) are for evaluators only.
