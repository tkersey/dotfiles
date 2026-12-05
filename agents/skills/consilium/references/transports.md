# Consilium CLI Transports

Non-interactive invocation patterns, last verified on `claude 2.1.332`,
`codex-cli 0.174.0`, and `agy 1.5.25`. Recheck `<cli> --help` after an upgrade;
an unsupported flag or setting holds that attempt. Resolve a held primary
through the [failure table](#failure-classification) before changing quorum.

- Quote every path and value as a shell variable. Write each attempt's
  `$settings`, `$prompt`, and output files to fresh paths in a private scratch
  directory **outside** the worktree.
- A sandbox flag bounds model-run commands only. Hooks, MCP servers, plugins,
  and managed policy come from effective config: inspect it before dispatch and
  hold any seat whose model, effort, or filesystem/hook/MCP boundary cannot be
  established. Never edit shared config or add bypass flags to make a seat fit.
- Run `xhigh` calls asynchronously with generous notification timeouts
  (300–480 s for focused PR diffs; 600–900 s for large multi-document corpus
  audits, where clean completions of 625–712 s have been observed), not polling
  loops. A wait timeout is not a failure.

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
' >"$settings"   # edit pass: denyWrite: [$git_dir, $git_common, ($repo + "/.git")]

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
  and ignores user and project settings and hooks. The read-only Git allowlist
  (excluding `git -C` and `git -c`) with `--permission-prompts none` blocks
  mutating Git commands independently of the filesystem sandbox.
  A linked-worktree runtime may expose a write exception for `$git_dir`.
  Probe it if strict filesystem enforcement there is required.
- `CLAUDE_CODE_EFFORT_LEVEL` overrides `--effort` and survives `--restricted`.
- `--output-format json` buffers stdout until completion. Read `.session_id`,
  `.is_error`, `.subtype`, `.num_turns`, `.duration_ms`, `.permission_denials`,
  and `.result`; `keys(.modelUsage)` must name only the pinned model.
- If a wait timer fires while `$out` is still 0 bytes, check the mtime and size
  of `<config>/projects/*/$sid.jsonl` and keep observing. Never widen the
  envelope after a denial.
- **External read-only references:** for cross-repo or specification files
  outside `$repo`, pass each directory via `--add-dir`, list every added path
  (and its `.git` directory when it is a repo) in `sandbox.filesystem.denyWrite`,
  and instruct the seat to read by absolute path without `cd` (under `dontAsk`,
  `cd` into an added directory breaks subsequent Bash calls). Because
  `read_tools` excludes `git -C`, Claude cannot inspect non-checked-out commits
  in an added repository's object store (unlike Codex `-s read-only`); export
  needed commit diffs or `gh` outputs into a read-only scratch directory before
  dispatch so every seat sees the same facts.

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
  for hooks, plugins, `web_search`, `notify`, and MCP servers before dispatch,
  and hold the seat if its boundary cannot be established. Passing
  `-c 'mcp_servers={}'` merges TOML tables and does **not** disable configured
  user MCP servers; enabled bundled plugins can also expose plugin MCP servers
  (observed: `cua_repl`). To isolate a pass without editing shared config, pass
  `--disable plugins --disable remote_plugin --disable hooks --disable memories --disable multi_agent_v2 --ignore-rules -c 'web_search="disabled"' -c 'notify=[]'`
  plus `-c mcp_servers.<name>.enabled=false` for each enabled server reported by
  `codex mcp list --json`, and verify with the same disable flags that every
  entry reports `enabled: false` before dispatch.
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
(cd "$repo" && agy --model "$model" --effort "$effort" --sandbox \
  --disable-slash-commands --settings "$settings" --output-format json \
  -p "$(cat "$prompt")" </dev/null >"$out" 2>"$diagnostics")
```

- Run `agy models` before dispatch: `agy` exposes **effort-suffixed model IDs**
  (and not every model offers `xhigh`). Pass the verified model ID and omit or
  match `--effort`; never request an unsupported effort tier.
- Omit `--mode plan` for review. It prepends `/plan ` and injects planning-artifact
  instructions. With `--disable-slash-commands` it emits
  `warning: --mode plan has no effect while slash command expansion is disabled.`
- For an authorized edit, use `--mode accept-edits --sandbox --disable-slash-commands --settings "$settings"`.
  Never use `--mode auto`. Verify the OS sandbox on this host because
  `--sandbox` can silently have no effect when OS sandboxing is unavailable.
- `--disable-slash-commands` sends prompts beginning with `/` verbatim. Add
  `--print-timeout <duration>` for a hard per-pass wall-clock limit.

In each pass's JSON settings, set `enableTerminalSandbox: true`,
`allowNonWorkspaceAccess: false`, and `toolPermission: "request-review"`.
Encode each permission rule as a string with its paths expanded.

- **Both passes.** In `permissions.allow`, include `read_file("$repo")` and
  `read_file("$git_common")`. Allow both logical and physical worktree paths
  when they differ (e.g., `/tmp/project` and `/private/tmp/project`). Grant
  read access to external skill directories required by global `AGENTS.md`,
  or instruct the reviewer to read only inside the worktree. Allow explicit
  read-only command prefixes such as `command(git status)` and `command(git rev-parse)`.
- In `permissions.deny`, include `unsandboxed(*)`, `mcp(*)`, `read_url(*)`,
  `execute_url(*)`, `download_url(*)`, and `command(gh)`. Deny each mutating
  Git prefix literally, e.g., `command(git add)`, `command(git commit)`,
  `command(git push)`, `command(git reset)`, `command(git checkout)`,
  `command(git restore)`, `command(git clean)`, and `command(git stash)`.
  `command(regex:...)` matches per whitespace-separated token.
- **Review.** Also deny `write_file(*)` and the literal command prefixes for
  `rm`, `mv`, `cp`, `tee`, `touch`, `mkdir`, `chmod`, and `sed -i`
  (e.g., `command(sed -i)`). Read-only Git commands can write via `--output`.
  Always check `HEAD` and worktree status after the pass.
- **Edit.** Allow `write_file("$repo")` and deny `write_file("$git_dir")`,
  `write_file("$git_common")`, and `write_file("$repo/.git")`.

In 1.5.25 the first unmatched tool call aborts headless `agy -p` with exit 0,
`"status": "SUCCESS"`, an empty `response`, and nonempty `denied_actions`.
Require null or empty `.denied_actions` and a nonblank `.response` with a usable
verdict. The other JSON keys are `conversation_id`, `duration_seconds`,
`num_turns`, and `usage`. Read the resolved `model` from the session transcript.

## Failure classification

Use preflight evidence or the exited process's terminal output, including
`is_error`, `terminal_reason`, `api_error_status`, or a JSONL failure.
For a terminal availability failure, resolve the seat's caller-named fallback
before marking it `unavailable` or changing quorum. See [fallback resolution](../SKILL.md#availability-and-degraded-quorum).

| Evidence | Classification | Action |
| --- | --- | --- |
| Terminal HTTP 429, `rate_limit`, `usage limit`, `weekly limit`, `quota`, `credits exhausted` | Quota / cap reached | Resolve fallback immediately. |
| Binary missing, `Not logged in`, auth/token error, `model not found`, or unverified model, effort, or boundary | Ineligible configuration | Resolve fallback. Only the caller may name a substitute. |
| Disconnect, 5xx, crash, or enforced hard time limit, without a quota message | Transient failure | Retry once with fresh output paths. On exhaustion, resolve fallback. |
| Exit 0 with missing, blank, or unusable verdict, or nonempty `denied_actions` | Permission blocker if `denied_actions` is nonempty, otherwise invalid output | Preserve other valid verdicts. Retry once only if transient. Without a usable verdict, stop as `HALTED (blocked)`. |
| Sandbox denial or `permission_denials` blocking a required read | Permission blocker | Not quota. Fix only authorized flags or report the blocker. |
| Wait or notification timeout while the process may be alive | Not a failure | Keep observing the same process. |
| Non-fatal or recoverable JSONL `error` / warning item (e.g., unsupported service-tier notice) | Not a failure | Record it; the seat stays active. |
