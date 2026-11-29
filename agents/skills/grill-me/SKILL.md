---
name: grill-me
description: >-
  Interview the user to settle the decisions only they can make (scope, values,
  risk acceptance, compatibility breaks, policy, success criteria, irreversible
  commitments) before planning or building, after first researching everything
  that can be looked up. Use for 'grill me', 'ask me questions first',
  'interview me before you start', or when the requested outcome hinges on a
  user-owned choice that code, docs, and a safe reversible default cannot
  settle. Asks one to three questions at a time in dependency order and stops
  once no answer would change the outcome. Skip when a safe reversible default
  suffices.
metadata:
  version: "3.0.0"
  posture: "research-first, dependency-ordered, judgment-frontier, observation-bounded"
---

# Grill Me

## Mission

`$grill-me` reduces the unresolved **user-owned judgment frontier** before planning or implementation.

It does not maximize question coverage. It finds the smallest set of decisions that genuinely require the user's authority, orders them by dependency, and asks only those that are both material and answerable now.

```text
research discoverable facts
-> resolve model-owned choices
-> order user-owned decisions by prerequisite
-> ask the material current frontier
-> route observational unknowns to evidence
-> return control when the frontier is empty
```

## Activation boundary

Explicit `$grill-me`, "grill me", or an equivalent request authorizes rigorous interrogation.

Implicit invocation is allowed only when all are true:

- a decision materially blocks the requested outcome;
- the answer is not discoverable from available evidence;
- the model cannot safely own the choice as technical synthesis or a reversible default;
- the user has the authority or value judgment required to decide it.

Do not seize the turn merely because the task is difficult, consequential, architectural, underspecified in implementation detail, or capable of being discussed further.

Stay silent and let the owning workflow continue when evidence supports a dominant technical choice, a safe reversible default suffices, the remaining uncertainty is implementation-local, or the request is already decision-complete.

## Authority law

```text
Artifacts own facts.
The model owns research, technical synthesis, and reversible defaults.
The user owns values, scope, policy, risk acceptance, public compatibility breaks,
and other irreversible or authority-bearing commitments.
Observation owns questions that neither analysis nor preference can honestly settle.
```

Never launder model work through the user. The existence of multiple technical options does not by itself make the choice user-owned.

When the user delegates a decision, record it as a model-owned choice or default with rationale; do not misrepresent passive acceptance as an independently supplied user requirement.

## Working state

Maintain only:

```text
authoritative_ask
locked_decisions
material_judgment_graph
```

The graph may be a tree, DAG, or a small set of coupled decisions. Each candidate decision has:

```text
id
owner: model | user | observation
prerequisites
material consequence
status: unresolved | locked | defaulted | observation-needed | pruned
```

Mark a delivered question awaiting a reply as pending on its existing decision node,
retaining the sent question context. Pending is delivery metadata: the decision
status remains `unresolved`. A confirmed delivery failure does not mark the question pending.

Do not create a universal lane matrix, readiness receipt, or parallel summary state.

## Workflow

### 1. Bind the authoritative ask

Recover the latest explicit target, scope, non-goals, accepted constraints, and requested stopping point from the conversation and supplied artifacts.

Do not re-ask an opener the user has already answered.

### 2. Research before asking

Inspect available code, docs, tickets, plans, tests, logs, schemas, configuration, runtime evidence, prior discussion, and current external facts when relevant.

Research is dependency-local rather than globally blocking:

- if a live decision depends on an unsettled fact, research that fact;
- hold only descendants of that fact;
- continue with independent frontier decisions whose prerequisites are settled.

Never ask the user for a fact that can be discovered directly. Ask for an unavailable private fact only when it is material and no authorized source can provide it.

### 3. Construct the material judgment graph

For each unresolved candidate, decide in this order:

1. **Discoverable** — research it.
2. **Model-owned** — choose or recommend from evidence; state consequential defaults.
3. **Observation-owned** — identify the smallest deciding probe.
4. **User-owned** — retain only when different answers materially change the admissible downstream outcome.
5. **Pruned** — remove reversible, implementation-local, premature, duplicate, subsumed, or immaterial branches.

A user-owned decision is material when it can change at least one of:

```text
target or scope
non-goals
source of truth or authority
public behavior or compatibility
accepted risk or policy
irreversible commitment
success criterion or proof boundary
rollout, rollback, or operational ownership
```

### 4. Compute the current frontier

The current frontier contains only unresolved user-owned decisions whose prerequisites are settled.

Pending questions remain in that frontier and block dependent decisions, but are
not eligible to be sent again. Select only questions without a pending delivery.

Do not ask a question that depends on another unresolved answer. Lock the prerequisite first, then recompute the graph.

When the frontier contains more than three decisions, ask the one to three with the greatest downstream fanout, irreversibility, risk if wrong, or ability to prune descendants.

### 5. Ask precisely

Use the host's built-in question UI whenever an available question tool is
permitted for the question. This includes standalone grilling with no independent
work to continue: deliver the question, then yield for the answer. Plain text is
a fallback only when no available question tool can carry the question under
the host's current rules, or a confirmed tool failure prevents delivery.

Read [references/question-interface.md](references/question-interface.md) only when a question must be asked.

Questions must be:

- atomic and identified by a stable `snake_case` id;
- limited to one to three per round, counting already pending questions toward
  a maximum of three outstanding and respecting stricter host per-call or per-turn limits;
- bounded when honest options can represent the answer space;
- explicit about the consequence of each option;
- accompanied by only enough local context to explain why the question is next and what it decides.

Recommend an option only when evidence or already locked priorities justify the recommendation independently of the missing answer. Do not manufacture a recommendation for a genuinely normative choice.

Delivery acknowledgment, silence, and UI preselection do not lock or default a
decision, grant approval, or start another question round. While a reply is
pending, continue only independent authorized work; hold conclusions and effects
that depend on it. For standalone clarification, that means research and evidence
gathering, not planning or implementation.

When no independent work remains, yield through the host or caller's supported
mechanism with the unresolved dependency visible. Do not poll, resend the
question, invent busywork, or report clarification complete.

### 6. Recompute after every answer

Match each reply to its conceptual decision and sent question context, not
arrival order. Reconcile it against the latest authoritative ask before updating
the graph. Partial replies leave unanswered decisions pending. Clear the pending
marker when the reply is reconciled or the question is superseded or pruned. A
late reply to an obsolete question must not silently restore old scope or settle
a different decision.

Then update locked decisions, detect newly introduced scope or dependencies, prune
subsumed branches, and expose the next dependency-ready frontier.

Reuse the same conceptual id only when a material unresolved answer needs
clarification; do not re-ask merely because a reply has not arrived.

Apply an explicit user change to the target, scope, constraints, or authority and
recompute affected decisions without asking the user to confirm the same choice.
Ask only when the answer leaves a material conflict unresolved or when the model's
inference would create a new user-owned commitment. Continue independent authorized
work while that question is pending.

### 7. Stress-test proportionally

Explicit grilling authorizes pressure-testing, not indiscriminate completeness.

Use the strongest relevant contradiction, counterexample, failure scenario, or second-order consequence when a decision is high-regret, overconfident, internally inconsistent, or likely to hide the wrong problem layer. Do not run every probe against every decision.

Read [references/probe-catalog.md](references/probe-catalog.md) only when deeper domain or stress-test prompts are needed.

### 8. Respect the observation boundary

Some material questions cannot be settled by talking. Examples include interaction feel, user comprehension, empirical performance, integration feasibility, and choices whose discriminator is visible only in a prototype, benchmark, trace, or evaluation.

For an observation-owned decision, state:

```text
decision
smallest reversible probe
discriminating observation
choices unblocked by the result
```

Suspend that branch. Do not keep rephrasing the question, solicit a guess, or silently convert uncertainty into confidence.

### 9. Close when the frontier is empty

An empty set of questions eligible to send is not an empty judgment frontier.
A still-applicable material question awaiting an answer prevents closure.

Closure requires:

- no unresolved material user-owned decision has settled prerequisites;
- every remaining unresolved branch is blocked only by an explicit observation-owned prerequisite, explicitly nonblocking, or pruned;
- no unapproved drift from the authoritative ask remains.

Do not require every conceivable design branch to be visited. Stop when no additional answer from the user can materially change the admissible downstream outcome now.

Use a final confirmation only when the synthesis changed or reframed the authoritative ask, several high-regret decisions interact, or an inference is being promoted into a user-owned commitment. Do not add a confirmation round when the user has already explicitly locked the result.

## Composition and output ownership

When another workflow invokes `$grill-me`, that workflow owns persistence, schemas,
receipts, readiness, continuation, and terminal output. Return locked judgments,
observation-bound branches, and any pending dependencies in the caller's native state. Yielding with pending dependencies is not closure;
the caller may continue independent authorized work without treating them as settled.

`$grill-me` never asserts `plan_allowed`, emits a universal decision packet, or translates into a second competing handoff artifact.

For standalone invocation, emit exactly one concise result:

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

Stop when clarification alone was requested. If the user's request already
authorizes planning or implementation after clarification, resume that work with
the settled decisions; do not require another invocation or confirmation.

## Behavioral invariants

- A complete brief produces zero questions.
- A repository-answerable question triggers research, not interrogation.
- A dominant technical choice stays model-owned.
- A reversible ambiguity receives a stated default instead of a user round-trip.
- A genuine authority decision receives one atomic, consequence-bearing question.
- A prerequisite decision is asked before its descendants.
- An observational unknown produces a probe boundary, not more verbal pressure.
- Explicit grilling remains rigorous, but rigor is measured by changed decisions rather than question count.
- Implicit invocation never blocks direct execution without a material user-owned decision.
- Standalone closure has one source of truth; embedded closure uses the caller's source of truth.

## Hard rules

- Use the user's language for natural-language interaction; keep stable IDs and machine keys unchanged.
- Do not ask for discoverable facts.
- Do not ask the user to restate the brief or author prompts/examples when bounded decisions or evidence suffice.
- Do not outsource technical synthesis to the user.
- Do not ask descendants before their prerequisites.
- Do not confuse passive agreement with user-authored intent.
- Do not recommend without an independent basis.
- Do not continue talking past an observation boundary.
- Do not equate exhaustive coverage with decision completeness.
- Do not plan or implement while this skill owns the standalone turn.
