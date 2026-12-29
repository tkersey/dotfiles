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

Inspect the installed `codex` CLI and app-server schema before deep preparation
(never assume old version quirks; verify current behavior via `codex --version`,
`codex exec fork --help`, or `codex app-server generate-json-schema`).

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
| Read source | `thread/read` (with `includeTurns: true`, or `excludeTurns: true` followed by `thread/turns/list` + `thread/items/list` for paginated threads). |
| Create seed | `thread/fork` from the coordinator's `threadId` (omitting `lastTurnId`/`beforeTurnId` when preparation lives in the current in-progress turn); require a fresh ID with `forkedFromId == coordinator`. |
| Create worker | `thread/fork` from the untouched seed's `threadId` with `sandbox: "read-only"` and explicit inherited `model`/reasoning config; require `forkedFromId == seed`. |
| Assign worker | `turn/start` on the verified worker ID with the complete canonical assignment text; retain the returned `turn_id`. |
| Collect | Observe matching `turn/completed`, then read that exact turn's terminal report. |

**`codex exec fork <seed-id>`** (with explicit `--model`, `--effort`, `--json`,
`-o <file>`) may be used for worker launches from an already-verified immutable
seed (or no-prompt seed creation) **only** when readback verifies that the
forked thread retains the full prepared history, parent edge, model/effort, and
read-only permissions.

## 2. Verify retained history and provenance

1. After creating the seed, verify `forkedFromId == coordinator` and read back
   ordered turn/item history (using `thread/turns/list` + `thread/items/list`
   pagination as needed) to confirm complete retention through the preparation
   turn and exact Campaign Brief bytes. Never send assignments, results, or
   follow-ups to the seed.
2. Before assigning each worker, verify `forkedFromId == seed` and identical
   retained seed history (ignoring runtime status/timing fields), plus realized
   model, reasoning effort, `cwd`, and read-only permissions.
3. Preserve raw replies in private scratch; never echo raw inherited messages,
   private reasoning, or tool payloads. Handle app-server requests per
   [cas/app-server.md](../../cas/app-server.md) without granting worker
   permission requests or answering user prompts. On lost connections, recover
   exact worker/turn state before retrying.

If the source thread is inaccessible, no qualifying persistent fork route
exists, or preparation is missing from the seed, withhold worker launch and
report `INCOMPLETE` naming the exact transport failure — never silently
substitute `subagents` or summaries when `fork` was selected.
