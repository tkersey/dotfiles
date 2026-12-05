# Consilium CLI Transports

Non-interactive invocation patterns, last verified on `claude 2.1.332`,
`codex-cli 0.174.0`, and `agy 1.5.25`. Recheck `<cli> --help` after an upgrade;
an unsupported flag or setting is a hold, never a reason to weaken a boundary.

- Quote every path and value as a shell variable. Write each attempt's
  `$settings`, `$prompt`, and output files to fresh paths in a private scratch
  directory **outside** the worktree.
- A sandbox flag bounds model-run commands only. Hooks, MCP servers, plugins,
  and managed policy come from effective config: inspect it before dispatch and
  hold any seat whose model, effort, or filesystem/hook/MCP boundary cannot be
  established. Never edit shared config or add bypass flags to make a seat fit.
- Run `xhigh` calls asynchronously with generous notification timeouts
  (300–480 s), not polling loops. A wait timeout is not a failure.

```bash
repo=$(cd "$worktree" && pwd -P)   # physical absolute paths
git_dir=$(git -C "$repo" rev-parse --absolute-git-dir)
git_common=$(git -C "$repo" rev-parse --path-format=absolute --git-common-dir)
```

## Claude Code (`claude`)

Both passes use the hardened [`$cc`](../../cc/SKILL.md) envelope. Before
dispatch, inspect effective managed `env`, global and per-model
`maxEffortLevel` caps, and managed hooks, plugins, and MCP. Hold the seat if
policy lowers or changes the pinned effort, overrides the sandbox, or cannot be
established. Generate per-attempt settings with a JSON encoder (`jq` or `jaq`):

```bash
jq -n --arg repo "$repo" --arg git_dir "$git_dir" --arg git_common "$git_common" '
  {disableAllHooks: true, autoMemoryEnabled: false,
   sandbox: {enabled: true, failIfUnavailable: true,
     autoAllowBashIfSandboxed: false, allowUnsandboxedCommands: false,
     excludedCommands: [],
     filesystem: {disabled: false, denyWrite: [$repo, $git_dir, $git_common]}}}
' >"$settings"   # edit pass: denyWrite: [$git_dir, $git_common]

sid=$(uuidgen | tr '[:upper:]' '[:lower:]')
read_tools=(Read Grep Glob
  'Bash(git diff:*)' 'Bash(git show:*)' 'Bash(git log:*)' 'Bash(git ls-files:*)'
  'Bash(git ls-tree:*)' 'Bash(git cat-file:*)' 'Bash(git rev-parse:*)'
  'Bash(git rev-list:*)' 'Bash(git merge-base:*)' 'Bash(git status:*)'
  'Bash(git grep:*)' 'Bash(git blame:*)' 'Bash(git check-ignore:*)' 'Bash(wc:*)')

# Read-only review
(cd "$repo" && GIT_OPTIONAL_LOCKS=0 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor \
  GIT_CONFIG_VALUE_0=false CLAUDE_CODE_EFFORT_LEVEL="$effort" \
  CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 claude -p --session-id "$sid" \
  --model "$model" --effort "$effort" \
  --restricted --settings "$settings" --tools "Read,Grep,Glob,Bash" \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
  --permission-mode dontAsk --permission-prompts none --allowed-tools "${read_tools[@]}" \
  --disallowed-tools Edit Write NotebookEdit Skill Agent Task Workflow 'mcp__*' \
  --output-format json <"$prompt" >"$out" 2>"$diagnostics")
```

**Authorized edit pass** (`parallel` writer or `serial`): the same launch with
the edit-pass `denyWrite` and these three lines changed:

```bash
  --restricted --settings "$settings" --tools "Read,Edit,Write,Grep,Glob,Bash" \
  --permission-mode acceptEdits --permission-prompts none --allowed-tools "${read_tools[@]}" \
  --disallowed-tools NotebookEdit Skill Agent Task Workflow 'mcp__*' \
```

- `--restricted` stays on edit passes: it confines file tools to the worktree
  and ignores user and project settings and hooks. The allowlist approves only
  read-only Git (never `git -C` or `git -c` forms), and the sandbox keeps both
  Git directories unwritable, so the seat edits files but cannot commit.
- `CLAUDE_CODE_EFFORT_LEVEL` overrides `--effort` and survives `--restricted`.
- `--output-format json` buffers stdout until completion. Read `.session_id`,
  `.is_error`, `.subtype`, `.num_turns`, `.duration_ms`, `.permission_denials`,
  and `.result`; `keys(.modelUsage)` must name only the pinned model.
- If a wait timer fires while `$out` is still 0 bytes, check the mtime and size
  of `<config>/projects/*/$sid.jsonl` and keep observing. Never widen the
  envelope after a denial.

## Codex CLI (`codex`)

```bash
reasoning_override=$(uv run --no-project python -c \
  'import json,sys; print("model_reasoning_effort=" + json.dumps(sys.argv[1]))' "$effort")

codex exec --cd "$repo" --model "$model" -c "$reasoning_override" \
  -s read-only --json --output-last-message "$report" \
  - <"$prompt" >"$events" 2>"$diagnostics"
```

- `-s` is **mandatory** on every pass: `read-only` for review,
  `workspace-write` for an authorized edit pass. Shared config may default to
  `danger-full-access`; never inherit it.
- `-s` governs model-generated shell commands only. Inspect effective config
  for hooks and MCP servers before dispatch, and hold the seat if its boundary
  cannot be established.
- Encode every dynamic `-c` value with a JSON/TOML encoder as
  [`$cas`](../../cas/reviews.md) does, never by interpolating shell text.
- `review_model` is inert for plain `codex exec`. Pin it only for
  `codex exec review --base "$base_sha"`, which follows `$cas`.
- `--json` streams JSONL: `thread_id` from `thread.started`, token usage from
  `turn.completed`, and possibly non-fatal `error` items. The final reply is in
  `$report`.

## Antigravity CLI (`agy`)

`agy` uses the current directory as its workspace (no `-C` flag), and `-p`
takes the prompt as its **argument**, so every other flag comes first. A bare
`-p` fails with `flag needs an argument: -p`, and `-p --model …` sends
`--model` as the prompt.

```bash
(cd "$repo" && agy --model "$model" --effort "$effort" --mode plan --sandbox \
  --disable-slash-commands --output-format json \
  -p "$(cat "$prompt")" </dev/null >"$out" 2>"$diagnostics")
```

- Run `agy models` before dispatch: `agy` exposes **effort-suffixed model IDs**
  (and not every model offers `xhigh`). Pass the verified model ID and omit or
  match `--effort`; never request an unsupported effort tier.
- Review uses `--mode plan`; an authorized edit pass uses `--mode accept-edits`.
  Never use `--mode auto`.
- `--sandbox` can be a silent no-op when OS sandboxing is unavailable, and
  `--mode plan` is not a filesystem boundary. Hold the seat if the required
  boundary cannot be established on this host.
- `--disable-slash-commands` sends prompts beginning with `/` verbatim. Add
  `--print-timeout <duration>` for a hard per-pass wall-clock limit.
- Inspect the JSON keys the installed release returns before parsing metadata.

## Failure classification

Classify a seat only from **terminal** evidence, after its process has exited:
a nonzero exit, a terminal `is_error` / `terminal_reason` /
`api_error_status`, or the run's terminal JSONL failure.

| Evidence | Classification | Action |
| --- | --- | --- |
| Terminal HTTP 429, `rate_limit`, `usage limit`, `weekly limit`, `quota`, `credits exhausted` | Quota / cap reached | Mark `unavailable` immediately; no retry loop. |
| Binary missing, `Not logged in`, auth/token error, `model not found`, or a model, effort, or boundary that cannot be established | Unavailable seat | Mark `unavailable`; never swap models or lower effort. |
| Disconnect, 5xx, crash, or enforced hard time limit, without a quota message | Transient failure | Retry at most **once** with fresh output paths, then mark `unavailable`. |
| Sandbox denial or `permission_denials` blocking a required read | Permission blocker | Not quota. Fix only authorized flags or report the blocker. |
| Wait or notification timeout while the process may be alive | Not a failure | Keep observing the same process. |
| Non-fatal or recoverable JSONL `error` / warning item (e.g., unsupported service-tier notice) | Not a failure | Record it; the seat stays active. |
