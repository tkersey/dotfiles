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

Recover the latest purpose, scope, non-goals, fixed choices, success
criteria and stopping point. A feasibility verdict, a policy and permission
to act are different requests. Research relevant conversation, code, tests,
docs, configurations, logs and current sources. Check which evidence
governs each claim. Hold only work that depends on an unsettled fact.

Before drafting options, reverse a consequential assumption. What must
already exist, and what must this work build or change? Try to construct
a case where the proposed solution succeeds yet the purpose fails.
Can the same visible history fit two outcomes we must distinguish?
Trace the difference back to the first guess, commitment or lost choice.
Check any newly exposed dependency that could change the result.

Use the strongest relevant challenge in proportion to the stakes. Look
for a contradiction, counterexample, wrong problem layer, downstream
effect, failure, missing authority or insufficient proof. Stay within the
actual brief. Avoid inventing extra goals.

### 2. Try to make the question unnecessary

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

For mutually constraining decisions, derive the feasible combinations.
Use a common solution if it preserves every obligation. If no prerequisite
can go first, treat the remaining combinations as one decision. If none
work, show the conflict. This may complete a feasibility inquiry. Ask to
relax a constraint only if needed and within the user's authority.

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

Try contrasting replies. Ask for the narrowest distinction that changes
what we can do. Derive the consequences yourself.

**Example.** A room must be reserved today. Tomorrow the organizer chooses
five or twelve guests. Of two suitable free rooms seating five and twelve,
choose the larger without asking. Now give it a nonrefundable $500 fee
requiring approval. Ask about the fee. Refusal does not authorize a
five-person limit.

## Working state

Maintain only `authoritative_ask`, `locked_decisions`, and
`material_judgment_graph` (tree, DAG, or coupled clusters). Each node tracks
`id` (`snake_case`), `owner` (`model | user | external | observation`),
`basis/scope`, `prerequisites`, `material consequence`, `reopening_condition`,
`status` (`unresolved | withheld | locked | defaulted | observation-needed |
pruned`), and `delivery` (`none | pending | uncertain`, keeping sent context;
confirmed failure resets to `none`).

Eligible to ask: `owner: user`, `status: unresolved`, `delivery: none`, settled
prerequisites. `pending` and `uncertain` both count toward the three-outstanding
cap and block re-sending. `withheld` (`delivery: none`) never re-asks until
`reopening_condition` fires and still blocks dependent work and closure.

## Ask the current frontier

Select eligible nodes, locking prerequisites before descendants and recomputing.
Ask independent questions together only if each still matters under the others'
answers. Send 1–3 per round, at most three outstanding across deliveries
(honoring stricter host limits), prioritizing urgency, risk, irreversibility
and pruning power.

Read [the question interface](references/question-interface.md) only when due.
Use the host's native UI whenever permitted and schema-honest, even with no
independent work left; use plain text only when no native tool is
permitted/capable, host guidance discourages UI for that shape (e.g., trivial
yes/no), or delivery fails.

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

Match replies by sent context and scope, never arrival order. Reset `delivery`
to `none` on reconciliation, supersession or pruning; unanswered nodes stay
`pending` while material. Clarify only material ambiguity using the same ID. A
stale reply cannot restore obsolete scope.

“I don't know” clears `delivery` (`none`) without granting authority: seek
evidence or an authorized way forward, and if the commitment stays `withheld`,
hold dependent work, state its `reopening_condition` and yield. Own explicitly
delegated choices within scope with rationale; preserve separate approvals.

Apply explicit revisions without reconfirming; a user decision supersedes a
model default within its scope. On new evidence, answers or scope changes,
revisit affected inferences, defaults and pending questions, retiring any whose
premise no longer holds.

## Close, hand off, or resume

An empty send queue can hide an unresolved prerequisite. Check the result
against the latest ask, resolving hidden assumptions, cycles and drift; confirm
reframings or interacting choices only when they imply a new user commitment or
conflict. Outstanding deliveries, required approvals and `withheld` judgments
block closure. Close when the requested result is settled or remaining branches
are observation-bound or nonblocking; attribute only user-made commitments,
record evidence separately and name who exercises any deferred choice and when.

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

For evaluator validation of this skill, see [grill-me probes](evals/probes.md).
Keep expected answers out of the tested agent's assignment.
