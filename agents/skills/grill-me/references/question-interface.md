# Question Interface

Use this guide when a question survives the discovery step.

[Preflight](#before-sending) · [Context](#local-context) ·
[Channels](#choose-the-supported-question-channel) · [Fallback](#fallback) ·
[Replies](#answer-handling) · [Delivery](#ambiguous-delivery)

## Before sending

What would you have to assume without this answer now? What concrete
consequence would that assumption have?
If one authorized approach preserves the required outcomes and choices,
use it. If a narrower question removes the assumption, ask that instead.

- Can this user make the commitment or supply the indispensable missing fact?
  Ask a witness what was agreed. Ask an owner what they authorize.
- Would plausible replies change an outcome or permission before the next
  reliable chance to ask? Can the user decide on settled prerequisites?
- Have evidence, earlier answers, delegation or an outstanding question
  already covered this? If so, use the evidence or await the reply.

## Local context

Give the smallest fact or example that makes the choice real. Explain what
each answer permits, forecloses or leaves open. Omit internal state and
routine progress reports. Use the user's language.

If the released importer keeps the last value for a repeated label while the
manual says “ignore duplicates”, the consequence can make the question concrete.

> For `x=1, x=2`, should we preserve the released result of 2, or keep 1
> and accept a behavior change for existing imports?

Ask this only if the governing contract remains open. When the request is
to diagnose the discrepancy, report the two readings and their consequences.

## Choose the supported question channel

Follow the host's current tool contract and mode restrictions. Tool availability
alone does not authorize using it for approvals or blocking decisions.

Prefer the built-in question UI over a plain-text question. Use
`request_user_input_async` when permitted, whether independent authorized work
remains or the next action is to yield for the answer. Independent work is not a
prerequisite for async delivery. Otherwise use `request_user_input` when the
current mode permits it to carry the question and its schema can honestly
represent the answer space. Use plain text only when neither available tool can
carry the question under the host's current rules, or a confirmed tool failure
prevents delivery. Do not turn a missing answer into approval.

Keep the skill's small question budget across deliveries, not just within one
call. The live schema is authoritative; do not transfer fields between tools.

### Synchronous questions

For `request_user_input`, use the live question fields `id`, `header`, `question`,
and `options` containing `label`/`description` objects. Keep the conceptual id stable,
the header short, and the question atomic. State each option's consequence in its
description.

This Codex tool requires nonempty options; use two or three honest, mutually
exclusive choices. The interface supplies an Other/free-text escape alongside
those choices, so do not add a duplicate Other or placeholder option. That escape
does not make a free-text-only request with omitted or empty options valid.

### Asynchronous questions

For `request_user_input_async`, the `questions` entries use a `title` and optional
string `options`, not synchronous `id`, `header`, `question`, or option objects.
Keep conceptual ids internally. Make each title self-contained, including the
context needed to decide. Put consequences in the title or concise option strings.
Omit `options` for a free-text-only question rather than fabricating choices. When
async is not permitted for that question, consider the synchronous UI under its
mode and schema restrictions before using the plain-text fallback.

The immediate `{"accepted":true}` response acknowledges delivery, not the user's
decision. Replies arrive later as new user messages. Keep the question pending in
the existing judgment graph until reconciled under the skill's answer lifecycle.
A preselected first option is not a submitted answer.

In either channel, put a recommended option first and suffix it with
` (Recommended)` only when evidence or locked priorities independently justify it.

## Fallback

Ask the necessary question naturally, with enough context to explain what its
answer controls. Do not expose tool availability, internal IDs, or a protocol
banner. Keep the conceptual ID internally if the decision must be re-asked.

## Answer handling

- Interpret selected labels and `user_note:` text when
  supplied by the synchronous tool, or later user messages for async questions.
  The async tool result itself is not an answer.
- Use question context or host-provided correlation to match delayed replies.
  When a reply cannot be matched unambiguously, clarify only the material
  ambiguity. Do not guess or settle unrelated pending decisions.
- Strip ` (Recommended)` before interpreting the selected label.
- Mine notes for scope changes, dependencies, constraints, risks, and new decisions.
- A partial reply settles only the part it covers. A scoped yes leaves other
  uses undecided. A refusal of one option does not authorize another.
- “I don't know” can end a delivery without settling the issue. Seek
  independent evidence or a safe way forward. If a required commitment is
  still withheld, name what waits and what would reopen it. Never turn
  uncertainty into delegation.
- Own choices explicitly delegated to you within the stated scope. Keep
  any separate authorization requirements intact.
- Split new independent commitments. When choices constrain each other,
  derive the feasible alternatives before asking.

## Ambiguous delivery

If delivery is uncertain, recover the original event's status if the host
allows. Hold dependent work and avoid a duplicate. Only confirmed failure
permits another attempt at the same delivery.

When replies may arrive without correlation, use distinct answer labels
or ask separately. If “yes” could refer to multiple pending questions,
settle none by inference. Clarify just the referent within the outstanding
limit. At capacity, use a supported replacement that retires the affected
deliveries and preserves their unresolved decisions. Otherwise yield with
the ambiguity visible.
