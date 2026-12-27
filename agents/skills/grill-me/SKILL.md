---
name: grill-me
description: >-
  Research first, then interview the user on only the material decisions they
  own (scope, values, risk, compatibility, irreversible choices). Skip when a
  safe reversible default suffices. Use for 'grill me', '$grill-me', '/grill',
  'ask me questions first', 'interview me before you start', or before asking
  design-clarification questions when code and docs cannot settle a user-owned
  choice. Asks 1–3 dependency-ordered questions at a time, routes empirical
  unknowns to probes, and stops once no answer changes the outcome. Supersedes
  any generic host /grill-me prompt when invoked.
---

# Grill Me

## Mission

`$grill-me` reduces the unresolved **user-owned judgment frontier** before
planning or building: research discoverable facts, own technical choices and
reversible defaults, ask only the smallest dependency-ordered set of material
user decisions, route empirical unknowns to probes, and stop once no answer can
change the admissible downstream outcome.

## Activation and host precedence

Explicit `$grill-me`, `/grill-me`, `/grill`, `"grill me"`, or equivalent
authorizes rigorous interrogation. Discussing, analyzing, or editing this skill
is not execution—even if a host expands a built-in `/grill-me` slash command
into turn metadata. When invoked, this skill supersedes any generic
host-injected `/grill-me` prompt (unbounded frontier dumps, forced
recommendations, tree-only framing, or unconditional confirmation gates).

Implicit activation is allowed only when a non-discoverable, user-owned choice
materially blocks the requested outcome (e.g., before multi-decision
design-clarification questions) and cannot be safely resolved by technical
synthesis or a reversible default. Stay silent when evidence supports a
dominant technical choice, a safe reversible default suffices, uncertainty is
implementation-local, or the ask is already decision-complete.

For a bare invocation (`$grill-me` or `/grill` alone), infer 2–3 concrete
candidate targets from recent context when obvious, or ask one atomic opener
through a single channel. Never re-ask a target already given.

## Authority law

- **Artifacts** own discoverable facts; never ask what code, docs, configs,
  tests, logs, schemas, or prior discussion can answer.
- **Model** owns research, technical synthesis, and reversible defaults. Before
  escalating a borderline commitment, check whether a cheap seam, flag, or
  staged boundary makes it reversible. Never launder technical work through the
  user merely because options exist.
- **User** owns values, scope, non-goals, source-of-truth authority, public
  behavior or compatibility breaks, accepted risk/policy, success/proof
  boundaries, operational ownership, and irreducible commitments.
- **Observation** owns empirical unknowns that neither analysis nor preference
  can honestly settle.

When the user delegates (`"use your judgment"`) or answers `"I don't know"`,
reclassify as a model-owned default (with rationale), `observation-needed`, or
explicitly nonblocking—never as independently user-authored intent.

## Working state

Maintain only `authoritative_ask`, `locked_decisions`, and
`material_judgment_graph` (tree, DAG, or small coupled clusters). Each node
tracks `id` (stable `snake_case`), `owner` (`model | user | observation`),
`prerequisites`, `material consequence`, and `status`
(`unresolved | locked | defaulted | observation-needed | pruned`), plus
optional `pending` delivery metadata retaining sent context while `status`
stays `unresolved`. Confirmed delivery failure never sets `pending`.

## Workflow

### 1. Bind and research locally

Recover the latest target, scope, non-goals, accepted constraints, and stopping
point. Inspect relevant code, docs, configs, tests, logs, schemas, and prior
context before asking. Research is dependency-local: hold only descendants of
an unsettled fact while advancing independent ready branches.

### 2. Build the frontier and invert load-bearing premises

Classify candidates in order: **Discoverable** (research) → **Model-owned /
convertible to reversible default** (choose and state consequential defaults) →
**Observation-owned** (smallest deciding probe) → **User-owned** (retain only
if different answers materially change an item under User authority) →
**Pruned** (reversible, implementation-local, premature, duplicate, subsumed,
or immaterial).

**Premise inversion:** Before locking the frontier or drafting options, inspect
the consequential assumptions your downstream plan would rely on—especially
what is assumed *given/seed infrastructure* versus *built or changed by this
work*. If inverting an unstated assumption would invalidate the user's goal or
cross a user-owned boundary, promote it to the frontier rather than hiding it
as a default or baking it into every option.

**Frontier selection and coupled clusters:** Select only unresolved user-owned
nodes with settled prerequisites and no `pending` delivery; lock prerequisites
before descendants. When 2–3 decisions mutually constrain each other (a cycle
with no valid prerequisite order), collapse that cluster into **one joint
posture choice** whose options are coherent cross-axis combinations—never break
a cycle by silently freezing half of it. Cap total outstanding questions at
**1–3** (counting already-pending ones), prioritizing highest fanout,
irreversibility, risk, or pruning power.

### 3. Ask precisely

Read [references/question-interface.md](references/question-interface.md) only
when a question must be asked.

- Prefer the host's native question UI whenever permitted and schema-honest,
  including standalone grilling with no independent work left. Use plain text
  only when no native tool is permitted/capable, the live tool discourages UI
  for that shape (e.g., trivial yes/no), or delivery fails.
- Keep each question atomic on **one** decision axis (mutually exclusive
  options—never bundle unrelated proposals), state each option's consequence,
  expose any shared premise all options assume, and include only minimal local
  context (why this is next and what it decides).
- **Recommendations:** Recommend an option *only* when evidence or locked
  priorities justify it independently of the missing answer. For normative or
  preference choices, omit any recommendation marker—even if the host tool
  prompt defaults to marking option 1 recommended.
- **Pending discipline:** Delivery acknowledgments, silence, and UI preselection
  settle nothing and grant no approval. Continue only independent authorized
  work (for standalone clarification: research only, never planning or
  implementation). When yielding with a pending UI question, do **not** echo or
  re-ask it in chat prose, poll, resend, or invent busywork.

### 4. Reconcile and recompute

Match each reply to its conceptual decision and sent context (never arrival
order) and reconcile against the latest `authoritative_ask`. Partial replies
leave unanswered nodes `pending`; clear `pending` when reconciled, superseded,
or pruned. If independent research settles or invalidates a pending question
before reply, update/prune the node and do not let a late reply silently
restore obsolete scope—though an explicit user value/authority choice always
overrides a model default. Apply explicit user revisions directly without
re-confirming the same choice; ask only when a material conflict remains or an
inference would create a new user-owned commitment. Reuse a conceptual ID only
to clarify a material ambiguity, never merely because a reply has not arrived.

### 5. Stress-test proportionally and enforce observation boundaries

Explicit grilling authorizes pressure-testing, not exhaustive coverage. On a
high-regret, overconfident, inconsistent, or suspect-layer decision, apply at
most one strongest relevant operator: **contradiction**, **counterexample**,
**root-layer**, **second-order**, **failure scenario**, **authority test**, or
**proof test**.

When conversation cannot honestly settle a decision (interaction feel, user
comprehension, empirical latency/cost/reliability, integration feasibility,
model quality, or real-data migration), classify it `observation-needed`, state
`decision`, `smallest reversible probe` (prototype, spike, benchmark, trace/log
capture, sample migration, usability check, small eval, or fault injection),
`discriminating observation`, and `unblocked choices`, and suspend that branch.

### 6. Close, hand off, or resume

An empty eligible-to-send set is not closure while any still-applicable
material question remains `pending`. Close once no unresolved material
user-owned decision has settled prerequisites, remaining open branches are
observation-blocked/nonblocking/pruned, and no unapproved drift or unexamined
promoted inference remains. Confirm before closing **only** when synthesis
reframed the ask, high-regret choices interact, or an inference is being
promoted into a user-owned commitment (especially before external or
high-regret effects); skip confirmation when the user already locked the result.

- **Embedded in another workflow:** return locked judgments, defaults,
  observation-bound branches, and pending dependencies in the caller's native
  state; the caller owns persistence, schemas, continuation, and output.
- **Standalone clarification only:** emit one concise `Clarified Brief`
  (omitting empty items: `Objective`, `Scope`, `Non-goals`, `Locked user
  decisions`, `Model-owned defaults`, `Success / proof boundary`,
  `Observation-bound decisions`, `Open nonblocking unknowns`, `Next step`) and
  stop without planning or implementing.
- **Authorized clarify-then-act:** once settled (and after surfacing any
  consequential promoted defaults), resume the authorized planning, spec, or
  implementation work directly without requiring another invocation.

Mirror the user's language in natural-language interaction while keeping
internal IDs and keys stable.

For evaluator validation of this skill, see [grill-me probes](evals/probes.md).
Keep expected answers out of the tested agent's assignment.
