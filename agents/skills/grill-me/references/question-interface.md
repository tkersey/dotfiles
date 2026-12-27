# Question Interface

Load this reference only after a candidate question passes the `$grill-me`
ownership, materiality, dependency, and observation checks.

## Preflight

Ask only when every check holds:

- The answer is unavailable from discoverable evidence.
- The user owns the decision (and no cheap seam converts it to a safe
  reversible default).
- Different answers materially change the admissible downstream outcome.
- Prerequisites are settled, or mutually constraining choices are grouped into
  one coupled posture question.
- Conversation can honestly settle it (not observation-owned).
- It covers one conceptual decision axis, with mutually exclusive options and
  any shared premise stated explicitly.
- It has not already been answered and no equivalent question is `pending`.
- Each option's downstream consequence can be stated clearly.

If an equivalent question is `pending`, do not send another. Otherwise
research, decide, default, defer to observation, or prune.

## Local context and no-echo rule

The user must immediately see why a question is next and what it controls. Use
the smallest natural-language bridge needed:

```text
Why this is next: <settled prerequisite or relevant evidence>; this decides <downstream consequence>.
```

Add continuity only when the relation to the prior answer is non-obvious. Do
not emit progress summaries or premature briefs mid-interview.

**No dual-channel double-asking:** When delivering a question through a native
question UI tool (synchronous or asynchronous), do **not** repeat or rephrase
the same question and options in chat prose. When yielding on a pending async
UI call with no independent work left, keep any chat text strictly absent or
limited to one short status bridge—never a second copy of the question.

## Choose the supported question channel

**The host's live tool schema and mode restrictions are authoritative.** Never
copy parameter names from another harness or invent unsupported fields.

Prefer the host's native question UI over plain text whenever an available
question tool is permitted and its schema can honestly represent the answer
space—including standalone grilling with no independent work left. Use plain
text only when no native tool is permitted or capable, the live tool explicitly
discourages UI for that shape, or a confirmed tool failure prevents delivery.

Keep the 1–3 total outstanding question budget across deliveries, respecting
any stricter host per-call or per-turn limit.

### Harness channel map (defer to live schemas)

- **Codex (`request_user_input_async` / `request_user_input`):**
  - Prefer `request_user_input_async` when permitted, whether independent work
    remains or the next action is to yield (independent work is not a
    prerequisite for async delivery). Make each `title` self-contained with
    context and consequences; omit `options` for free-text-only questions
    rather than fabricating choices. Immediate `{"accepted": true}` confirms
    delivery only; replies arrive asynchronously (e.g., via
    `<send_user_message_question_reply>` with item correlation).
  - Otherwise use `request_user_input` when permitted and bounded choices
    honestly fit (requires non-empty options with `label`/`description`;
    put consequences in `description`; keep `id` stable `snake_case` and
    `header` short).
- **Claude Code (`AskUserQuestion`):**
  - Synchronous UI (`question`, short `header`, `options` of
    `label`/`description`, `multiSelect`). Use 2–4 honest options per question;
    enable `multiSelect` only when non-exclusive choices genuinely apply.
- **Antigravity (`ask_question`):**
  - Synchronous UI (`question`, string `options`, `is_multi_select`). Follow
    the live tool's contract: use plain text for trivial yes/no questions or
    free-text-only questions rather than forcing synthetic options. Put
    consequences concisely in the option text or question stem.
- **Plain-text fallback (Pi, OpenCode, free-text-only without async support,
  trivial yes/no discouraged by UI, or confirmed tool failure):**
  - Ask concisely with local context and option consequences. Do not expose
    tool availability, internal IDs, or a protocol banner. Keep the conceptual
    ID internally if the decision must be clarified later.

### Shared UI hygiene

- **No duplicate escape hatch:** Do not add an `"Other"` or free-text
  placeholder option when the host UI already supplies free-text/`Other`.
- **Internal stable IDs:** Maintain a stable `snake_case` conceptual ID
  internally even when the live tool schema has no `id` field.
- **Recommendation markers:** Put a recommended option first and mark it using
  the **live tool's exact marker convention** (for example, Antigravity's
  `ask_question` expects a **prefix** `"(Recommended) "`, whereas Codex tools
  commonly use a **suffix** `" (Recommended)"`) **only** when evidence or
  already-locked priorities independently justify it. On genuinely normative or
  preference choices, omit the recommendation marker completely—even if the
  host tool's prompt defaults to marking option 1 recommended.

## Answer handling

- Treat only actual user responses as input: synchronous tool selections and
  notes (`user_note:` or custom free text), or later async reply messages/tags.
  Delivery acknowledgments, preselected first options, and silence settle
  nothing and never grant approval.
- Match delayed or partial replies using host correlation metadata or sent
  question context, never arrival order. Clarify only material ambiguity; do
  not guess or settle unrelated pending nodes.
- Strip any recommendation marker (prefix or suffix) before interpreting the
  selected option.
- Mine free-text notes for scope changes, hidden premises, dependencies,
  constraints, risks, and newly introduced decisions; split multi-decision
  replies in the graph before asking follow-ups.
- A missing answer stays `unresolved` only while still material.
- On `"I don't know"` or `"use your judgment"`, own and record the choice as a
  model-owned default with rationale, reclassify as `observation-needed`, or
  mark explicitly nonblocking—never record delegation as user-authored intent.

## Question quality contrasts

### Prerequisite before descendants

Prefer:

```text
Which compatibility posture should govern the public API?
```

over:

```text
Should we preserve compatibility, migrate consumers, update docs, add telemetry,
and decide the rollout window?
```

### Single axis with explicit shared premise

Prefer:

```text
For the first messaging integration, should the agent build the channel adapter
itself or run on a pre-built seed adapter?
```

over:

```text
Which channel should the generated assistant use first? [Telegram | Slack | iMessage]
```

when all three channel options silently presuppose a pre-built adapter. Lock
the ownership boundary first (or collapse coupled axes into coherent joint
postures), and never bundle unrelated proposals into one single-select question.
