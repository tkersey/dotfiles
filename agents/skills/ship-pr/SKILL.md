---
name: ship-pr
description: >-
  Host alias for Ship where the name ship is reserved (e.g. Claude Code).
  Create, update, or promote a GitHub PR without merging, or handle Ship's
  explicit Actuating publication handoff. Use when the user asks to open or
  update a PR, open a draft, finalize it for review, or ship it. Follow the
  canonical Ship contract, including its read-only already-public routes.
  Use this alias only when the host's resolution selects it; never dispatch
  both as independent workflows.
---

# Ship PR

Alias of [Ship](../ship/SKILL.md) for hosts that reserve the name `ship`, such as
Claude Code, whose bundled `/ship` displaces a user skill of that name. Read that
file and follow it exactly, resolving its relative links from `../ship/`. Ship
remains the sole source of its contract; this alias adds nothing.
