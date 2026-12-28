# Question Interface

Use this guide after deriving what has to be asked.

## Preflight

What would we have to assume without this answer now? Test the possible
replies. Each should change an outcome or permission, or supply a fact
only this user can provide. If a common authorized approach preserves
every required result and later choice, take it. Keep empirical questions
with the deciding observation.

Ask only on settled prerequisites, with no equivalent delivery outstanding.
Offer mutually exclusive alternatives for a single choice. For a coupled
choice, show feasible combinations and the consequence of each. Leave
unrelated decisions open.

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
limited to one short status bridge. The one clarification allowed below
may identify the subject of a reply without repeating the original ask.

## Choose the supported question channel

**The host's live tool schema and mode restrictions are authoritative.** Never
copy parameter names from another harness or invent unsupported fields.

Prefer the host's native question UI over plain text whenever an available
question tool is permitted and its schema can honestly represent the answer
space—including standalone grilling with no independent work left. Use plain
text only when no native tool is permitted or capable, the live tool explicitly
discourages UI for that shape, a confirmed tool failure prevents delivery,
or the at-capacity exception below applies.

Limit outstanding decision requests to three across UI and text, including
uncertain deliveries. Always honor stricter host limits.

### Harness channel map (defer to live schemas)

- **Codex (`request_user_input_async` / `request_user_input`):**
  - Prefer `request_user_input_async` when permitted, whether independent work
    remains or the next action is to yield (independent work is not a
    prerequisite for async delivery). Give each entry in `questions` a
    self-contained `title` and optional string `options`. Include context
    and consequences. Omit `options` for free-text-only questions.
    Immediate `{"accepted": true}` confirms
    delivery only; replies arrive asynchronously (e.g., via
    `<send_user_message_question_reply>` with item correlation).
  - Otherwise use `request_user_input` when permitted and bounded choices
    honestly fit. Supply nonempty options within the host's live limits.
    Give each `question` a stable `snake_case` `id` and short `header`. Use
    `label` and `description` for each option, including its consequences.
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
- A partial reply settles only what it covers. A scoped yes leaves other
  uses undecided. Refusal of one option never approves another.
- “I don't know” clears delivery (`none`) without settling the decision. Look
  for evidence or an authorized way forward. If an essential choice remains
  `withheld`, name what waits and its `reopening_condition`. Do not repeat it,
  default it, or assume consent.
- “Use your judgment” delegates only the stated choice. Record your default
  with rationale and preserve any separate approval requirements.

## Ambiguous delivery

If delivery is uncertain, recover the original event's status if the host
allows. Count the question toward the outstanding limit and hold dependent
work. Retry only after confirmed failure.

When replies may lack correlation, use distinct labels or ask separately.
If a reply could refer to several items, apply it to none. Keep the reply,
its candidate items, their original terms and whether clarification was sent.
Clarify only the referent. Do not repeat an outstanding clarification. Pruning
or settling one candidate never assigns a retained unmatched reply to a
remaining candidate. Require explicit identification. Drop the reply if
it identifies a retired item or refers to obsolete terms, even when the
decision ID is unchanged.

At capacity, prefer a supported replacement that retires the affected
deliveries and preserves the unresolved decisions. Without replacement,
one short text clarification may identify the subject of the existing
reply. It requests no new decision and uses no extra decision slot.
Name only the ambiguous items, keep their deliveries open and yield.
If the host counts this clarification against a full limit or forbids
text, state the ambiguity if permitted and wait. Never infer consent.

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
