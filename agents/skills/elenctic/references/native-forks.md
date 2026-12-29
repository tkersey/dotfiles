# Native Forks and Prepared History (Codex `$cas`)

Default execution mode when invoked inside Codex (`execution_mode: "fork"`), or
when explicitly requested via `with forked sessions`. Non-Codex harnesses
default to [subagents.md](subagents.md). Preserve the coordinator's full
prepared analysis history in one immutable seed session; a copied Campaign
Brief, fresh task, or fork of the evolving coordinator does not satisfy this
contract.

Architectonic may reuse this reference as transport-only guidance under
[prepared-review.md](../../architectonic/references/prepared-review.md),
substituting its own subject, orientation, assignment, and admission contracts
without transferring Elenctic entry points or GitHub authority.

## 1. Select a qualifying Codex fork route

Inspect the installed CLI and schema before deep preparation. Use
`codex exec fork --help` and, where scratch writes are allowed,
`codex app-server generate-json-schema --experimental --out <private-dir>`.

- **`spawn_agent(fork_turns="all")`** forks the *current* evolving caller, not
  an immutable seed ID — it does not satisfy explicit-seed isolation.
- **Direct `$cas` native app-server (`thread/fork`)** is the canonical route
  when a persistent stateful client is available ([cas/app-server.md](../../cas/app-server.md)):

```bash
cd "$repo"
"$codex" app-server --listen stdio://
```

Initialize once (`initialize` with `experimentalApi: true` when using paginated
history reads or `excludeTurns`, then `initialized`), and keep the connection
alive across requests, notifications, and worker turns. Resolve the
coordinator's actual source thread ID from the runtime or `CODEX_THREAD_ID`
(never guess by title, `cwd`, or latest session).

| Step | Native app-server operation |
|---|---|
| Read source | `thread/read` with `threadId`. For paginated history, read metadata then exhaust `thread/turns/list` and `thread/items/list` cursors. Otherwise use `includeTurns: true`. |
| Create seed | `thread/fork` from the coordinator's `threadId`. Omit `lastTurnId`/`beforeTurnId` when preparation lives in the current turn. Where supported, `excludeTurns: true` on the fork omits response history. Page it separately. Require a fresh ID and verify the seed before fanout. |
| Create worker | `thread/fork` from the untouched seed's `threadId` with `sandbox: "read-only"` and explicit inherited `model`/reasoning config. Verify the new worker before assignment. |
| Assign worker | `turn/start` on the verified worker ID with the complete canonical assignment text; retain the returned `turn_id`. |
| Collect | Observe matching `turn/completed`, then read that exact turn's terminal report. |

Use `codex exec fork` only if the installed version demonstrably supports
creation without starting a turn, then verify the child before `turn/start`.
An optional prompt in help alone proves nothing about stdin or turn startup.
Where supported, pass inherited settings via `--model` and `-c` (for example,
`-c 'model_reasoning_effort="high"'` for a confirmed high-effort parent).

## 2. Verify retained history and provenance

1. After creating the seed, verify `forkedFromId == coordinator` and read back
   ordered turn/item history (using `thread/turns/list` + `thread/items/list`
   pagination as needed) to confirm complete retention through the preparation
   turn and exact Campaign Brief bytes. Never send assignments, results, or
   follow-ups to the seed.
2. Before assigning each worker, verify `forkedFromId == seed` and identical
   retained seed history (ignoring runtime status/timing fields), plus realized
   model, reasoning effort, `cwd`, and read-only permissions. Each Elenctic
   worker checks the inherited brief's UTF-8 digest against `campaign_context_id`
   and verifies the campaign's bound review sources before use.
3. Keep raw replies private and respect local write limits. Never echo inherited messages,
   private reasoning, or tool payloads. Handle app-server requests per
   [cas/app-server.md](../../cas/app-server.md) without granting worker
   permission requests or answering user prompts. On lost connections, recover
   exact worker/turn state before retrying.

If source access, lineage, preparation or settings cannot be verified, withhold affected
launches or coverage credit. Record the specific gap, retain supported
findings and let campaign reconciliation decide the verdict. Never silently
substitute `subagents` or summaries when `fork` was selected.
