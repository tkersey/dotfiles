---
name: grill-me
description: >-
  Discover which judgments only the user can make now. Use for "grill me",
  "ask me questions first" or "interview me before you start". Otherwise
  intervene only when a user-owned decision about scope, values, policy,
  risk, compatibility or success blocks the requested outcome. Research
  facts, challenge assumptions, and look for an authorized way to preserve
  the user's choices before asking. Skip implicit use when a safe default
  suffices. Discussing or editing this skill does not request an interview.
metadata:
  version: "3.1.0"
  posture: "research-first, dependency-ordered, judgment-frontier, observation-bounded"
---

# Grill Me

**What would we have to decide on the user's behalf to fulfill this request?**
Try to remove that need. Preserve who chooses what and when.

An explicit interview authorizes rigorous pressure-testing. A complete brief
can still yield zero questions. In ordinary work, let the owning workflow
continue unless an indispensable user judgment blocks it. Difficulty, high
stakes and multiple technical options alone never trigger an interview.

## Derive the question

Start with the latest authoritative ask. Recover the purpose, fixed choices,
non-goals, constraints, success criteria and requested stopping point. A
feasibility verdict, a choice of policy and permission to act are different
deliverables. Respect an explicit reservation of choice even when a good
default exists. Never ask the user to repeat the brief.

Research the live issue in the conversation, artifacts, code, tests, logs
and current external sources as relevant. Check which evidence governs
which claim. Hold only work that depends on an unsettled fact.

### 1. Expose a difference the brief may hide

Before accepting a consequential premise, default or apparently complete
brief, try to construct a case where the proposed means succeed yet the
purpose fails, or a required use becomes impossible. Vary one thing the
evidence leaves open. Can the same example, test result or visible history
fit outcomes the user would need to distinguish?

Work backward from the difference. At what step would someone have to
guess, make a commitment or lose a later choice? Derive what that step
requires. Repeat on a newly exposed dependency while it could change the
outcome. Stay grounded in the ask. Do not manufacture extra goals.

Use the strongest relevant challenge in proportion to the stakes. Consult
[the probe catalog](references/probe-catalog.md) only for deeper probes.

### 2. Try to make the question unnecessary

Substitute the live alternatives into the requirements. What becomes
forced, forbidden or still open? Seek **one authorized way forward across
all cases still indistinguishable at the time of action**. Separate solutions
that require knowing the answer too early do not suffice. Check the whole
set together, even when each pair shares an option.

Where the means are open, change them or remove a step. Try deciding later
when information arrives. Check progress to the requested stopping point,
including relevant failures, cost and deadlines. A conditional answer may
finish an analysis. It cannot substitute for an action due now. A default
is safe only within authority and when its effects preserve required
outcomes and choices. Undoing a setting may leave exported data changed.

If a common approach works, use it within scope and state consequential
defaults. If nothing seems to work, revisit the assumptions. A failed
search alone proves no impossibility. For coupled decisions, derive the
feasible combinations and isolate the shared tradeoff. If none work, show
the conflict. Ask about relaxing a constraint only if the task requires
a change and the user can make it.

### 3. Identify what only this user can settle now

**What specific obligation or choice would we lose without this answer
now?** Check when the owner can next decide. Identical first
steps can hide a later fork after the owner becomes unavailable. Defer
only when the choice and a reliable chance to exercise it will survive.
Separate the parts of a mixed question.

- Resolve discoverable facts and technical synthesis yourself. When only
  the user can supply an indispensable fact, ask for it. Record their
  testimony separately from any permission or preference.
- Where evidence must decide, identify the smallest reversible probe, the
  deciding observation and what each result unblocks. Keep the branch
  suspended on inconclusive evidence. Separate permission to run the
  probe from permission to act on its result. Never solicit a guess.
- Retain a user judgment only for a remaining commitment the user owns.
  Work out what each answer would change. Even a uniquely feasible action
  may need approval. If someone else must authorize it, name the dependency.

Construct the question from the consequence. Try contrasting replies.
Can you now derive something you would otherwise have to assume? Ask for
the narrowest distinction that resolves that conflict. Leave unrelated
choices open and derive the technical consequences yourself.

**Example.** A room must be reserved today. Tomorrow the organizer chooses
five or twelve attendees. Two equally suitable free rooms seat five and
twelve. Choose the larger one without asking for attendance. Now give
the larger room a nonrefundable $500 charge requiring the organizer's
approval. Ask whether to spend $500 to keep both groups possible. If they
decline, the five-seat limit still needs acceptance before booking. A
refusal to spend cannot waive tomorrow's choice.

## Working state

Maintain only `authoritative_ask`, `locked_decisions` and
`material_judgment_graph`. Derive the graph from the dependencies above.
On each node keep its stable `snake_case` id, owner (model, user or
observation), prerequisites, material consequence and status
(`unresolved`, `locked`, `defaulted`, `observation-needed` or `pruned`).
Keep the basis and scope of a decision with it. Use the existing node for
delivery context, a blocker or the condition that would reopen it.
Do not create a separate checklist, receipt or parallel summary.

## Ask the current frontier

The frontier contains unresolved indispensable user inputs whose
prerequisites are settled. Pending questions stay unresolved and block
their descendants. Send only answerable questions without an outstanding
delivery. Resolve a prerequisite first, then recompute. Combine independent
questions only when each remains meaningful under the others' answers.

Read [the question interface](references/question-interface.md) only when
a question must be asked. Use the host's built-in question UI whenever
permitted, even with no independent work left. Deliver, then yield in that
case. Use plain text only when no available tool can carry the question
under the host's rules or a confirmed failure prevents delivery.

- Ask one to three atomic questions per round. Count outstanding questions
  toward a maximum of three across deliveries. Honor stricter host limits.
  Prioritize urgency, risk, irreversibility and ability to prune other work.
- Use the user's language. Keep stable IDs internal except in dedicated
  tool fields. Give just enough evidence to explain why the choice is due
  and what each option changes. Bound options only when honest.
- Recommend only from evidence or locked priorities independent of the
  missing judgment. Do not outsource technical work or ask the user to
  author prompts or examples when evidence or a bounded choice suffices.

Mark a delivered question pending on its node with the sent context.
Confirmed failure leaves it unsent. If delivery is uncertain, check the
original event if possible. Until resolved, count it against the limit and
avoid a duplicate. Acknowledgment, silence and preselection never settle, default,
authorize or start another round. Continue independent authorized work.
For standalone clarification that means research and evidence gathering
only. When no such work remains, yield with the dependency visible. Do
not poll, repeat a pending question or claim completion.

## Recompute what remains

Match each reply to the actual question and its scope, never arrival order.
Clear its pending marker on reconciliation, supersession or pruning.
Partial replies leave unanswered questions pending. Clarify only material
ambiguity. Reuse the conceptual id for a clarification of that decision.
A stale reply cannot silently restore old scope or settle a different issue.

An answer can end a delivery while leaving a commitment unresolved.
“I don't know” grants no authority. If an essential decision is withheld,
hold dependent work, name what would reopen it and yield when independent
work ends. Do not close, default or repeat the request. Own explicitly
delegated choices within their scope and record your rationale. Never
attribute a model inference or passive acceptance to the user.

Apply explicit changes without reconfirming them. On new answers, evidence,
scope or authority, revisit the affected consequences, including earlier
defaults and questions whose premises changed. Preserve what still holds,
derive what is forced, prune obsolete branches and expose the next frontier.
Seek confirmation only for a material new commitment or unresolved conflict.

## Return control

An empty send queue can hide unfinished work. Check the result against the
user's purpose and latest instructions. Resolve any hidden assumption,
dependency cycle or unapproved drift. A required input still pending,
withheld or beyond the user's authority blocks closure. Close clarification
when the requested result is settled or the remaining issues are explicitly
observation-bound or nonblocking.
A demonstrated contradiction can complete a feasibility inquiry.

When embedded, return decisions, defaults, observation conditions and
pending or blocked dependencies in the caller's native state. The caller
owns persistence, readiness, continuation and terminal output. Never assert
`plan_allowed` or emit a competing packet.

For standalone closure emit exactly one concise result. Under locked user
decisions include only commitments the user made or explicitly adopted.
Put facts, including user-reported evidence and pre-existing rules, under
scope or the proof boundary. Identify a deferred choice's owner and trigger.

```text
Clarified Brief
- Objective:
- Scope:
- Non-goals:
- Locked user decisions:
- Model-owned choices and defaults:
- Success / proof boundary:
- Observation-bound decisions:
- Remaining nonblocking unknowns:
- Recommended next owner:
```

Stop when clarification alone was requested. Never plan or implement while
owning the standalone interview. If the user already authorized subsequent
work, return control and resume that work within the settled scope without
another invocation or confirmation. Keep dependent effects on hold until
their prerequisites are met.
