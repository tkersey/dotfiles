# Consilium CLI Transports

Verified non-interactive invocation patterns for `claude`, `codex`, and `agy`.
Recheck `<cli> --help` if an installed upgrade changes flag names. Pass exact
literal paths (no unverified model fallbacks) and write outputs to a fresh file
per attempt in a private scratch directory.

Run external `xhigh` calls asynchronously with generous notification timeouts
(e.g., 300–480 s) instead of polling loops.

## Claude Code (`claude`)

Always set:
- `CLAUDE_CODE_EFFORT_LEVEL=<effort>` (overrides `--effort` and survives `--restricted`)
- `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` (prevents background subagents from emitting multiple result turns)
- `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=false` (avoids sandbox fsmonitor IPC warnings and denied `git -c` retries)

Include both `git <subcmd>:*` and `git -C <worktree> <subcmd>:*` (including
`rev-parse`, `ls-tree`, and `ls-files`) in `--allowed-tools` so read-only Git
checks and blob SHA verifications are not denied.

### Read-only review
```sh
cd <worktree> && \
CLAUDE_CODE_EFFORT_LEVEL=<effort> \
CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 \
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=false \
claude -p \
  --model <model> \
  --effort <effort> \
  --restricted \
  --permission-mode dontAsk \
  --tools Read,Grep,Glob,Bash \
  --allowed-tools 'Read,Grep,Glob,Bash(git diff:*),Bash(git show:*),Bash(git log:*),Bash(git status:*),Bash(git rev-parse:*),Bash(git ls-tree:*),Bash(git ls-files:*),Bash(git -C <worktree> diff:*),Bash(git -C <worktree> show:*),Bash(git -C <worktree> log:*),Bash(git -C <worktree> status:*),Bash(git -C <worktree> rev-parse:*),Bash(git -C <worktree> ls-tree:*),Bash(git -C <worktree> ls-files:*),Bash(wc:*)' \
  --disallowed-tools 'Bash(gh:*),Bash(git commit:*),Bash(git push:*)' \
  --output-format json \
  < <prompt-file> > <out.json> 2> <out.stderr>
```

*(For hardened filesystem `denyWrite` + `disableAllHooks` sandbox settings on read-only runs, reuse the per-attempt `--settings` pattern in `$cc`.)*

### Authorized edit pass (`parallel` writer or `serial`)
```sh
cd <worktree> && \
CLAUDE_CODE_EFFORT_LEVEL=<effort> \
CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 \
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=false \
claude -p \
  --model <model> \
  --effort <effort> \
  --permission-mode acceptEdits \
  --tools Read,Edit,Write,Grep,Glob,Bash \
  --allowed-tools 'Read,Edit,Write,Grep,Glob,Bash(git diff:*),Bash(git show:*),Bash(git log:*),Bash(git status:*),Bash(git rev-parse:*),Bash(git ls-tree:*),Bash(git ls-files:*),Bash(git -C <worktree> diff:*),Bash(git -C <worktree> show:*),Bash(git -C <worktree> log:*),Bash(git -C <worktree> status:*),Bash(git -C <worktree> rev-parse:*),Bash(git -C <worktree> ls-tree:*),Bash(git -C <worktree> ls-files:*),Bash(wc:*)' \
  --disallowed-tools 'Bash(gh:*),Bash(git commit:*),Bash(git push:*),Bash(git checkout:*),Bash(git reset:*)' \
  --output-format json \
  < <prompt-file> > <out.json> 2> <out.stderr>
```

*(Because edit passes omit `--restricted`, user settings allow rules such as `Bash(gh:*)` can be active; `--disallowed-tools` blocks GitHub/Git mutations explicitly.)*

Notes:
- `--output-format json` buffers stdout until completion; key fields are
  `.session_id`, `.is_error`, `.subtype`, `.num_turns`, `.duration_ms`,
  `keys(.modelUsage)`, `.permission_denials`, and `.result`.
- If a long `xhigh` call hits a notification timer while `<out.json>` is still
  0 bytes, check the active session JSONL mtime/size under `~/.claude/projects/`
  before assuming a hang.
- Instruct Claude not to run session-rename hooks (e.g., `rex`), `git commit`,
  `git push`, `gh`, or write flags such as `git diff --output`. Always verify
  `git status --short` is clean after a read-only pass.

## Codex CLI (`codex`)

Always pin both `model_reasoning_effort` and `review_model` as quoted TOML strings.

### Read-only review
```sh
codex exec \
  -C <worktree> \
  -m <model> \
  -c 'model_reasoning_effort="<effort>"' \
  -c 'review_model="<model>"' \
  -s read-only \
  --json \
  -o <last-message.md> \
  - < <prompt-file> > <events.jsonl> 2> <out.stderr>
```

*(For uncustomized standard native review of a committed range, `codex exec review --base <base_sha>` follows [cas](../../cas/reviews.md).)*

### Authorized edit pass (`parallel` writer or `serial`)
Same command with `-s workspace-write` instead of `-s read-only`.

Notes:
- `--json` streams JSONL live: extract `thread_id` from `thread.started`, token
  usage from `turn.completed`, and non-fatal notices/errors from `error` items.
- Final assistant reply is saved to `<last-message.md>` (`-o`).

## Antigravity CLI (`agy`)

`agy` uses the current working directory as the workspace folder (no `-C` flag).

### Read-only review
```sh
cd <worktree> && \
agy -p \
  --model <model> \
  --effort <effort> \
  --mode plan \
  --sandbox \
  --disable-slash-commands \
  --output-format json \
  < <prompt-file> > <out.json> 2> <out.stderr>
```

### Authorized edit pass (`parallel` writer or `serial`)
Same command with `--mode accept-edits` (or `--mode auto`) and `--sandbox`.
Add `--print-timeout <duration>` if enforcing a hard per-pass wall-clock limit.

Notes:
- Use `--disable-slash-commands` so prompts beginning with `/` are sent verbatim.
- Inspect the returned JSON keys from the installed `agy` release before parsing
  metadata fields; do not assume undocumented fields.
- Verify no unintended edits were written when running `--mode plan`.

## Quota and failure classification

Check exit status, stderr, and structured JSON error fields (`is_error`,
`terminal_reason`, `api_error_status`, JSONL `error` events):

| Signal | Classification | Action |
| --- | --- | --- |
| HTTP 429, `rate_limit`, `usage limit`, `weekly limit`, `quota`, `credits exhausted` | Quota / cap reached | Mark seat `unavailable` immediately; continue if `>= 2` active seats remain. |
| Binary missing, `Not logged in`, auth/token error, `model not found` / unsupported | Unavailable seat | Mark seat `unavailable`; never silently swap models or lower effort. |
| Transient disconnect, 5xx, process crash, timeout without quota error | Transient failure | Retry at most **once** with fresh output paths; if it fails again, mark `unavailable`. |
| Sandbox denial, `permission_denials` blocking read-only inspection | Permission blocker | Not a quota limit; fix only authorized flags or report blocker. |
