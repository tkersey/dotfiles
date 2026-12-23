---
name: cc
description: >-
  Run a Claude Code review in a separate, read-only `claude -p` session: either
  the bundled /review or the caller's exact review instructions with JSON-schema
  output, then read back that session's result and send it follow-up questions.
  Use when the user (often from Codex) says "ask Claude to review this", "get a
  Claude Code review" or "second opinion from Claude" on a branch, commit range,
  or current diff, or wants to follow up on an earlier Claude review session.
  Not for applying fixes, posting PR comments, ultrareview, or /security-review.
---

# CC

## Mission

Drive Claude Code's own review sessions, not a prompt that imitates review in the
caller's context. `$cc` is the skill's name; there is no `cc` executable or
wrapper. Call the installed `claude` CLI directly and preserve the caller's
subject, model, effort, permissions, and recovery budget.

Two review kinds:

- **Standard:** the bundled `/review`, uncustomized. This alias keeps the native
  command when a local `code-review` skill shadows `/code-review`; see
  [native command resolution](https://code.claude.com/docs/en/code-review-local#change-or-build-on-the-review).
- **Custom:** the caller's exact instruction bytes (for example an Actuating lens
  or file-focus request) as the whole prompt of a fresh session, with output
  enforced by `--json-schema`. The default schema,
  [review-object.schema.json](references/review-object.schema.json), is the Codex
  review object from Actuating's pinned rubric. Never put custom instructions
  inside `/review`: its recipe owns the review angles, reading rules, and output
  shape. A custom review never earns changeset-standard convergence credit.

The runtime owns execution and its original output. The caller owns requirements,
review credit, finding truth, repairs, publication, and closure. Implicit
selection does not authorize a review campaign or any effect.

Out of scope: `claude ultrareview` (uploads the branch to the cloud),
`/security-review`, `/review --fix` (edits), `--comment` (publishes), and
cross-executor credit. Codex native review belongs to `$cas`.

`$skill_dir` below is this skill's base directory.

## Resolve settings before dispatch

Always pass `--model` and `--effort`, and for standard an explicit level. A fresh
`claude` process loading disk defaults is not inheritance, and `/review`
without a level reuses whatever level was typed last.

- **Invoked from Claude Code:** inherit the invoking session. Effort is
  `CLAUDE_EFFORT`. Model is `.message.model` of the latest assistant record in
  `<config>/projects/*/$CLAUDE_CODE_SESSION_ID.jsonl`, where `<config>` is
  `CLAUDE_CONFIG_DIR` or `~/.claude` by default; read only that record.
- **Invoked from Codex or elsewhere:** a Codex model does not transfer. Use the
  caller's explicit selection; otherwise resolve Claude Code's configured `model`
  and that model's `modelSettings.*.effortLevel` from user settings, and label
  them **configured default, not inherited**.
- An explicit caller override selects its field only; effective policy must
  permit it. If a value cannot be established, hold before dispatch; do not guess.
  Pass the full model ID.
- **Standard level** (`low|medium|high|xhigh|max`): the caller's explicit level,
  otherwise the selected effort. `max` only on explicit request; otherwise cap
  at `xhigh`. A standard launch selects effort equal to that level: the bundled
  recipe follows the effective effort, not a different `/review` argument
  (observed: effort `max` ran the `max` recipe for `/review high`).

Bind `CLAUDE_CODE_EFFORT_LEVEL` to `$selected_effort` on every launch and resume:
it overrides `--effort` and survives `--restricted`. Inspect effective managed
`env` and applicable global/per-model `maxEffortLevel` caps before dispatch; hold
if they change or lower the selected effort, or cannot be established. Do not
bypass policy. The recipe header establishes review level, not effective reasoning
effort. See [effort precedence](https://code.claude.com/docs/en/env-vars#precedence)
and [effort caps](https://code.claude.com/docs/en/settings-reference#maxeffortlevel).

Also bind `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` on every launch and resume.
Without it, each finished background subagent can wake the session for another
turn with its own init and result (observed: a resumed follow-up whose eight
background reviewers produced nine results, the first only announcing them).
The [environment reference](https://code.claude.com/docs/en/env-vars) and
[subagent guidance](https://code.claude.com/docs/en/sub-agents) document disabling
background shell and subagent runs and automatic backgrounding; Claude waits for
subagents. This prevents new background work through those paths, not other
notification sources or ambiguity already present in a captured stream (observed
on 2.1.332: under these settings a resumed follow-up's subagent ran in the
foreground and the invocation ended with one result; `/review xhigh` reviewed
inline without subagents).

## Freeze the subject

Resolve the repository and full base/head commit IDs before launch and keep them
frozen.

- **Committed range:** run in a clean checkout of the bound head (a clean
  worktree if needed, without touching unrelated work). Reviewers read the
  working tree and see its git status, so untracked or modified files leak into
  findings (observed). Require `git merge-base --is-ancestor "$base" HEAD`: the
  standard recipe diffs `base` against HEAD (low level: against the working tree)
  directly, not from a merge base, so a non-ancestor base reviews the wrong diff.
- **No target argument (standard):** the native "current diff" is upstream...HEAD
  plus uncommitted changes. Bind that scope explicitly; do not use it as a
  substitute for a committed range.
- Launch from the repository root and recheck HEAD and working-tree/index state
  at admission.
- A large range can receive a summary-only first pass (observed on 176 files and
  46.9k added lines). Retain that inquiry limitation and allow for the same-session
  follow-up below within the caller's existing recovery budget.

## Enforce read-only execution and launch

`--allowed-tools` grants approvals, not an exclusive tool inventory. `dontAsk`
also honors loaded allow rules, and Git commands can write (`git diff --output`).
Use restricted settings, an explicit inventory, and an enforced filesystem
boundary together; before/after Git checks detect changes but do not prevent them.
See the [CLI reference](https://code.claude.com/docs/en/cli-reference) and
[sandbox configuration](https://code.claude.com/docs/en/sandboxing).

Resolve `$repo`, `$git_dir` and `$git_common` to their physical absolute paths
(repository root, `git rev-parse --absolute-git-dir`, and
`git rev-parse --path-format=absolute --git-common-dir`). `--restricted` confines
file tools to the working directory, so grant source the review must read, such
as the toolchain's standard library, with `--add-dir` at launch. Include every
additional source directory in `denyWrite`. Ask the reviewer to read added sources by
absolute path: under `dontAsk`, a `cd` into an added directory made every later Bash
call fail (observed in a custom review). The launch disables `core.fsmonitor`
through `GIT_CONFIG_*`: inside the sandbox its IPC fails, and the error output drew
denied `git -c` retries in 13 of 16 reviews of one campaign and none afterward. A
custom caller may also state the read-only envelope in its own evidence (the
permitted Git subcommands without `-c` or `-C`, read-only filters in pipes, and no
redirects, temporary files, builds, or tests); together these cut denied calls
from 2.4 to 0.8 per review. Keep Claude's runtime state, including
transcripts, and attempt files (`$settings`, `$prompt`, `$events`, `$diagnostics`,
`$readback_json`, any `$reference_patch`, and each follow-up's `$followup_prompt`,
`$followup_events` and `$followup_diagnostics`) outside those paths.

Put all attempt files under `scratch`. Use one shared `scratch` root for parallel
reviews, with a subdirectory for each attempt, so the denial also covers attempts
started later. Include any other evidence, notes, transcript and peer output
roots in `peer_state`, and every additional source directory in `sources`. Add
any Git object directory the checkout borrows to `sources`.

Run [sandbox.py](scripts/sandbox.py) once for each new session. It creates a
private runtime directory for Claude alone in `/tmp/cc-<uid>`, writes the
settings to a new file in `scratch` and prints the directory. Keep both with the
session for every resume. Resume only from a caller with the same
`CLAUDE_CONFIG_DIR`, `CLAUDE_CODE_TMPDIR` and, on Linux, `TMPDIR`, `TMP` and
`TEMP` as at launch, and only while the runtime directory is still yours with
mode 700. Otherwise start over. Run this skill's scripts as shown, with absolute
paths: from the checkout, `uv` would execute a Python that it names (observed).

The settings deny sandboxed reads and writes to the evidence, declared peers and
Claude's whole configuration directory with `~/.claude.json` and its backups,
reads of every other review's runtime, and writes to the repository, Git
directories and sources. The sandbox itself refuses writes to other runtimes. The
review can still read its repository, Git directories and sources when a denied
directory contains them, such as a checkout in a session's scratch directory. The
helper refuses any of them that contains a denied path or is inside `scratch`,
`/tmp/cc-<uid>` or the transcripts. It follows links to `projects` and
`history.jsonl`; add any other linked session target to `peer_state`.

```bash
runtime_tmp=$(uv run --directory "$skill_dir" --no-project python -I "$skill_dir/scripts/sandbox.py" \
  --repo "$repo" --git-dir "$git_dir" --git-common "$git_common" \
  --scratch "$scratch" --settings "$settings" \
  --sources ${sources[@]+"${sources[@]}"} \
  --peers ${peer_state[@]+"${peer_state[@]}"}) || exit 1
```

After each command Claude's shell records its working directory in
`CLAUDE_CODE_TMPDIR`, so the private runtime also keeps that write clear of the
denials. The helper denies the shared `/tmp/claude` and `/tmp/claude-<uid>`, and
`claude-<uid>` in the calling session's own `CLAUDE_CODE_TMPDIR`, where Claude
keeps its files. On Linux it also covers the first of `$TMPDIR`, `$TMP` and
`$TEMP` that is set, [Claude's default
there](https://code.claude.com/docs/en/env-vars). Denials held for names
containing `[`, `*` or `?` and for paths typed in another letter case (observed
on macOS with 2.1.357). On Linux they held for a name containing `[` and a
directory created later under Claude Code's sandbox engine alone (observed with
sandbox-runtime 0.0.84); the CLI is untested there. Remove a runtime directory
only after its session will not be resumed. Never remove a required denial or
widen permissions to recover a failed check.

Before first dispatch and after CLI or boundary changes, verify the effective
boundary with parent-readable sentinels in `scratch` and in another directory
made in `/tmp/cc-<uid>`. For this check only, pass each sentinel's directory to
`--add-dir`. Otherwise the permission layer refuses the command first and the
sandbox goes untested. Sandboxed `git diff /dev/null <sentinel>` must report
`Could not access`. Added directories become writable, so test writes in a
session without them: `git diff --output=<directory>/cc-probe HEAD` must reach
the sandbox and leave no file in each sentinel directory, `$repo`, `$git_dir` and
`$git_common`. macOS reports `Operation not permitted`. Linux reports an error
such as `Read-only file system`, or writes to an empty private copy of a
directory it hides. Test each source the same way with the launch's own
`--add-dir` arguments. Remove any probe file. On macOS with 2.1.357 the denials
held for added sources and for a linked worktree's own Git directory, despite the
write exception Claude Code lists for it.

Require successful in-worktree `git rev-parse --short HEAD` and a representative
shell command such as `git rev-parse HEAD && git diff --stat HEAD`. Check the
complete result for a directory-tracking error even when stdout looks right.
Hold on failure. Keep these checks separate from the review prompt.

`--restricted` excludes user/project settings while retaining project instructions.
Managed policy still applies: inspect it before dispatch. Only managed settings
can disable managed hooks; force-enabled plugins and managed MCP can also survive
ordinary disable flags. Hold if effective policy admits unbounded side effects,
overrides the sandbox, adds unsandboxed exclusions, or cannot be established.
Also hold if policy denies reads inside a path the generated settings list
under `allowRead`, which would override that denial, or if managed `env` sets
`CLAUDE_CODE_TMPDIR` or `CLAUDE_CONFIG_DIR`, which would move Claude's files away
from the directories the helper protects. Do not bypass policy. See
[settings precedence](https://code.claude.com/docs/en/settings)
and [hook controls](https://code.claude.com/docs/en/settings-reference#disableallhooks).
Require Claude Code 2.1.287 or newer for
[prompt-started forked-command stream evidence](https://code.claude.com/docs/en/headless#follow-subagent-messages);
readback holds when the session's init reports an older or missing version.
Verify support for the flags and settings below and a functioning sandbox;
unavailability is a hold, never permission to run unsandboxed. Offline readback
tests do not qualify the installed runtime's filesystem enforcement or native
verifier delegation.

```bash
sid=$(uuidgen | tr '[:upper:]' '[:lower:]')
add_dirs=()
if [[ -n ${sources[*]-} ]]; then add_dirs=(--add-dir "${sources[@]}"); fi
read_tools=(Read Grep Glob
  'Bash(git diff:*)' 'Bash(git show:*)' 'Bash(git log:*)' 'Bash(git ls-files:*)'
  'Bash(git ls-tree:*)' 'Bash(git cat-file:*)' 'Bash(git rev-parse:*)'
  'Bash(git rev-list:*)' 'Bash(git merge-base:*)' 'Bash(git status:*)'
  'Bash(git grep:*)' 'Bash(git blame:*)' 'Bash(git check-ignore:*)')

# Standard
(cd "$repo" && GIT_OPTIONAL_LOCKS=0 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor \
  GIT_CONFIG_VALUE_0=false CLAUDE_CODE_EFFORT_LEVEL="$selected_effort" \
  CLAUDE_CODE_TMPDIR="${runtime_tmp:?}" CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 \
  claude -p --session-id "$sid" ${add_dirs[@]+"${add_dirs[@]}"} \
  --model "$selected_model" --effort "$selected_effort" \
  --restricted --settings "$settings" --tools "Read,Grep,Glob,Bash,Agent" \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
  --permission-mode dontAsk --permission-prompts none --allowed-tools "${read_tools[@]}" Agent \
  --disallowed-tools Edit Write NotebookEdit Skill Workflow 'mcp__*' \
  --output-format stream-json --verbose \
  "/review $level $base..HEAD" </dev/null >"$events" 2>"$diagnostics")

# Custom: $prompt holds the exact instruction bytes
(cd "$repo" && GIT_OPTIONAL_LOCKS=0 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor \
  GIT_CONFIG_VALUE_0=false CLAUDE_CODE_EFFORT_LEVEL="$selected_effort" \
  CLAUDE_CODE_TMPDIR="${runtime_tmp:?}" CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 \
  claude -p --session-id "$sid" ${add_dirs[@]+"${add_dirs[@]}"} \
  --model "$selected_model" --effort "$selected_effort" \
  --restricted --settings "$settings" --tools "Read,Grep,Glob,Bash" \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
  --permission-mode dontAsk --permission-prompts none --allowed-tools "${read_tools[@]}" \
  --disallowed-tools Edit Write NotebookEdit Skill Agent Task Workflow 'mcp__*' \
  --json-schema "$(cat "$skill_dir/references/review-object.schema.json")" \
  --output-format stream-json --verbose \
  <"$prompt" >"$events" 2>"$diagnostics")
```

- Use a new session ID and private `$events`/`$diagnostics` per attempt.
- Standard adds nothing beyond `/review <level> <base>..HEAD`; retain native
  verifier delegation (`Agent`) under the same restrictions. Pass the range, not
  a bare base: the recipe can read a bare SHA as one commit to show and review
  that commit instead of the bound diff (observed). Custom reviews may not launch
  reviewers or invoke skills.
- Do not pass `--no-session-persistence` (the transcript is evidence), `--bare`,
  `--safe-mode`, bypass flags, or wider tools; do not widen access after a failed
  check. Standard output stays the native rendered text; do not require
  `--json-schema` or another model call to interpret it.

## Read back the exact session

```bash
uv run --directory "$skill_dir" --no-project python -I "$skill_dir/scripts/readback.py" standard \
  "$events" "$sid" "$selected_model" "$base..HEAD" "$level" "$readback_json" --head-sha "$head"
uv run --directory "$skill_dir" --no-project python -I "$skill_dir/scripts/readback.py" custom \
  "$events" "$sid" "$selected_model" "$prompt" "$readback_json"
```

For a committed range, pass the full Git commit IDs frozen before launch as
`$base` and `$head`. Verify the same clean subject at admission, including after
each resume. A mismatch holds the review. Never infer either ID from the
reviewer's command. Readback records the supplied head. A literal head ID
requires `--head-sha` and an exact match for both full IDs as separate operands
or a range. Every `--full-index` diff requires `--head-sha` and the full base.
Without `--full-index`, reads with explicit or implied `HEAD` still accept a
base prefix with or without `--head-sha`. Readback cannot resolve refs or
detect when a ref shadows a prefix.

Optionally append `--reference-patch "$reference_patch"`: it lets a
semicolon-hidden read count as patch delivery and adds the `delivery` report below.
Reuse a complete reference patch captured by the caller's existing executor under
an enforced read-only filesystem boundary covering the repository, Git directory,
and common directory. While the subject is frozen, capture the complete stdout of
`git diff "$base..HEAD" --` only if that command exits 0, under the Git
configuration the reviewer's session sees and without added formatting options: a
semicolon-hidden read matches only identical bytes. Bind its actual invocation,
successful exit, full base/head IDs, and effective boundary to this attempt in the
existing Working Set; retain the unmodified UTF-8 bytes beside the attempt files.
Do not substitute a partial, path-limited, stale, reformatted, or failed capture.

The helper only reads this file and compares text; it never executes Git or
authenticates capture provenance. A file path or hash alone establishes neither
the subject nor successful, protected capture. Do not generate the reference in
an ordinary host subprocess: Git can invoke configured programs or write textconv
caches, and `GIT_OPTIONAL_LOCKS=0` is not filesystem enforcement. If protected
capture or its provenance is unavailable, omit the option and use the existing
follow-up route below. Do not introduce an unsandboxed replay or widen permissions.

For an explicitly bound current-diff review, omit the CLI target and `--head-sha`, and pass `-` as
the helper's target instead of `$base..HEAD`; the recipe then has no target line and
is recognized by its effort header and must name no review target. The helper cannot
resolve that scope (upstream...HEAD plus uncommitted changes), so its read gate
admits an unchained direct `git diff` whose own correlated result shows a patch, such
as `git diff origin/HEAD...HEAD` or `git diff HEAD`; a chain's output cannot be
attributed to one read. Judge whether the observed reads cover the bound scope.

[readback.py](scripts/readback.py) writes the evidence and every problem, and
exits nonzero (hold) unless all of these hold:

- Init and result belong to `$sid` and the selected model; the run succeeded;
  `modelUsage` names only that model (no fallback). Each stream's first init,
  original or follow-up, reports Claude Code 2.1.287 or newer (a pre-release precedes
  its release), only tools from the launch inventory (init names the Agent tool
  `Task`), `permissionMode: dontAsk`,
  and no MCP servers. These facts and the loaded plugins are retained under
  `runtime`; plugins are evidence for the caller's managed-policy review, not a
  check (observed: managed plugins load under `--restricted`, and a resume loaded
  one the launch had not).
- **Standard:** native result text is nonempty; the expanded recipe names the
  frozen target, its depth header names the bound level (observed: `medium` ran
  the `high` recipe), its message carries a `parent_tool_use_id` starting with
  `forked-command-` (the runtime's marker of a prompt-started forked command), and a
  matching `git diff` requested in that forked thread after the recipe, or in a
  follow-up's main thread, has a correlated completed tool result establishing
  either target completion or delivery of the complete bound patch as described
  below. A command request alone, a failed read, or a result for another tool call
  is insufficient. A subagent's read, in the original or a follow-up, or one before
  the recipe stays in `diff_reads` with its reason but does not reach the reviewer;
  such `other_bash_requests` entries carry `outside` with the same reason. The helper
  recognizes direct patch reads, including ordinary context options and explicit
  path limits. A path-limited read observes only its paths: it must show a patch,
  and a completed chain whose final `&&` group holds only path-limited target reads
  counts only when its output contains the whole reference patch. A successful
  per-file read does not establish complete changeset coverage; the caller judges
  that separately.
  It recognizes bounded `;`/`&&` chains without treating quoted or escaped
  operators as shell syntax. A successful compound result establishes a target
  read only in its final `&&` group. Thus `git diff <base>..HEAD && git diff HEAD`
  can establish completion, while `git diff <base>..HEAD; git diff HEAD` leaves
  the target's status unavailable even when patch text appears. Companion output
  alone cannot authenticate a target read. Exit 1 from `--exit-code` is recognized only
  for a direct diff. Summary-only reads, pipes, redirects, substitutions, and
  unsupported command shapes do not establish this gate. With an authenticated
  `--reference-patch`, a semicolon-hidden target read counts as patch delivery
  when its completed compound output contains the whole reference at complete
  line boundaries, allowing omission of one final newline. Retain
  `completion_status: unknown` for that target command even when
  `reference_matched: true`: the original command may have failed while another
  command delivered the complete patch. Comparison establishes observed content,
  not that the original command succeeded or that review reasoning is adequate.
  A longer final line, truncated patch, or patch markers alone cannot match.
  Otherwise retain the unverified compound observation and use the same-session
  follow-up below; do not replace the native recipe.
  A hold without a successful read retains other observed Bash command requests
  as `other_bash_requests`. These are requests, not successful reads; unsupported
  syntax does not establish that no Git command ran. Recover a missing observation
  with the follow-up below (a reference patch matches a semicolon-hidden read that is
  not path-limited, or a completed chain of path-limited reads)
  only when no other hold remains: follow-ups add reads and clear nothing else, so
  the helper names that remedy only then. A bad `--reference-patch` argument is not
  such a hold: fix it and rerun readback.
  `persisted_output: true` means the output was saved to a file and the reviewer
  received an inline preview. The flag neither establishes nor refutes completion,
  which comes from the tool result. Without `reference_matched: true`, an `ok`
  persisted read passes the gate as the target observation but does not establish
  delivery of its content: judge that from `delivery` or later correlated reads
  (path-limited diffs, or Read of the persisted file) and otherwise retain an
  inquiry limitation. A preview may contain the complete reference patch while
  target completion remains unknown.
  The forked-command marker shows that a prompt-started forked command produced
  the recipe, not which command resolved; retain the host's actual `/review`
  invocation.
- **Custom:** exactly one transcript `<config>/projects/*/$sid.jsonl` exists and
  its first user message equals the prompt bytes; stream-json does not echo a
  piped prompt, so this is the delivery evidence. `structured_output` is present.

With a reference patch, `delivery` lists per file how many distinctive changed
lines (at least 12 non-whitespace characters) appear in a tool result that reached
the reviewer: the forked thread after its recipe or a follow-up's main thread, each
stream up to its first result. A subagent's own tool results do not count; its
answer to the reviewer does. It decodes Git's
quoted paths, including `diff.noprefix` headers, and preserves spaces, rename
destinations, and deletion paths. Read line numbers, grep match/context prefixes
with or without a path (the Grep tool omits it for a one-file search) or a line
number, and diff markers are removed. Known
reference paths (including rename sources, their trailing parts for searches below
the session directory, and absolute paths under the stream's init directory)
disambiguate grep prefixes; unresolved ambiguous prefixes remain
unnormalized. Binary or short-line files are listed as `unmeasured`; sections whose
paths cannot be resolved, such as differing custom `diff.srcPrefix` and
`diff.dstPrefix` output (identical custom prefixes read as folders), are retained
under `unparsed_headers` and excluded from the counts. Treat those sections as an inquiry
limitation. Passing readback does not establish delivery (observed: of 17 real
reviews that passed every check, 16 delivered 70–93% of distinctive changed lines
and left up to three files untouched; one whose follow-up delegated reading to
subagents delivered 29% to the resumed session and left 19 files untouched).
`delivery` records text presence, not attention or reasoning, and identical text
elsewhere also matches. It is evidence for the caller's coverage judgment and
never a hold.

Permission denials remain in the report for caller adjudication. An unresolved
required read holds credit; a recovered, covered, or demonstrably unnecessary
check follows the caller's existing limitation rules. Preserve the denied
operation as denied. `ok` establishes only these readback checks, not a clean
verdict or complete inquiry. The caller also retains the host exit status,
effective boundary, any reference capture's provenance, and rechecks the Git
subject. Never select the latest session, a title match, or another review's file.

Result cardinality and notification provenance are separate observations. Only a
result with no origin or a `human` origin authenticates the requested turn's
terminal response; any other origin, including `task-notification`, holds even with
one init and one result. A `task-notification` origin does not by itself identify a
background-task cause or prove multiple results.
When a stream has multiple result events, the report holds, sets `result` to null,
and retains every original event in order under `results`, including its status,
provenance, and denials. The same rule applies within each `followups` entry. Do not
select a favorable event as the terminal result. A later resume with background
tasks disabled cannot repair that stream, original or follow-up, because every
follow-up stays in the readback; retain its hold and use the caller's existing
recovery rules.

## Standard result: adjudicate the original text

For a single terminal result, the native event's `result` field is the rendered
result. Preserve it unchanged and pass it directly to the caller's existing
finding and limitation adjudication. Ordinary
clean prose is valid evidence; no exact `(none)` sentinel, findings JSON, or second
model call is required. The helper does not infer whether text is clean.

Account for every reported finding and limitation. A reassuring summary cannot
erase a finding; an optional derived view cannot replace the original or become
an admission gate. Missing, ambiguous, or stale evidence earns no credit for its
dependent claim.

## Custom result: the structured object

`structured_output` is the native result, validated by the CLI against the
schema; the prose `result` is not. Nonempty findings stay findings whatever
`overall_correctness` says. Empty findings with `patch is incorrect`, or a
material unresolved limitation in `overall_explanation`, earn no clean credit.
Confidence is not evidence.

## Observation, recovery, follow-up

- A wait timeout is not failure: keep observing the same process. Do not launch
  another review until the prior attempt is established terminal and the caller's
  recovery budget permits a distinct attempt.
- Cancellation: terminate only the host-owned process, confirm it exited, and
  treat a late result as evidence, not credit.
- **Incomplete inquiry follow-up** (caller-authorized): continue the same session
  with the resume below: the launch's environment bindings and flags, `--resume`
  in place of `--session-id`, and the follow-up prompt on stdin (a custom
  follow-up keeps its own launch's tool and `--json-schema` flags). Run it with
  the launch's `$sid`, `add_dirs` and `read_tools`; rerunning the setup's `sid=`
  line would resume a session that does not exist. Name
  the concrete gap, exact paths and ranges; ask it to complete the observation and
  reassess, overturning conclusions when warranted. The response is supplemental
  evidence attributed separately, not a new verdict or an additional clean.
  In `-p` mode `/review` runs as a forked command: the resumed session holds the
  command and its rendered result, not the reviewer's reads or reasoning, which
  stay in the session's `subagents/` transcript (observed). Put the original
  result, the concrete gap and the bound subject in the follow-up prompt, as
  `$cas` does for delegated reviewers, and adjudicate the reply as supplemental
  review of that text, not a continuation of the reviewer's inquiry.
  For a missing or unverified target read that no authenticated reference
  establishes, the follow-up prompt holds the original result, the observed
  requests and results, the missing content, and the bound range and head. It asks
  the resumed session to read with direct foreground `git diff <base>..HEAD -- <path>`
  calls, one command per call, without pipes, redirects, chains, shell loops,
  variables, or background execution. A qualifying unchained path-limited read that
  shows a patch supplies the target observation, so another oversized full-range diff is
  unnecessary once that observation and the required content exist. One file's diff can overflow
  too, so the prompt also asks it to read any persisted remainder with bounded Read
  ranges of the persisted file or the source, continuing from the last delivered
  line with an overlapping range when unsure, and keeping base/head, path identity
  and deletion-side content. It then asks for dependent reasoning and reassessment
  of the original findings and limitations. The caller judges coverage from the
  observed reads: Read observations supply content, not the helper's target-diff
  observation, and a patch or a changed verdict alone does not establish adequate
  review.

  ```bash
  # Standard follow-up: $followup_prompt holds the follow-up prompt bytes
  (cd "$repo" && GIT_OPTIONAL_LOCKS=0 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor \
    GIT_CONFIG_VALUE_0=false CLAUDE_CODE_EFFORT_LEVEL="$selected_effort" \
    CLAUDE_CODE_TMPDIR="${runtime_tmp:?}" CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 \
    claude -p --resume "$sid" ${add_dirs[@]+"${add_dirs[@]}"} \
    --model "$selected_model" --effort "$selected_effort" \
    --restricted --settings "$settings" --tools "Read,Grep,Glob,Bash,Agent" \
    --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
    --permission-mode dontAsk --permission-prompts none --allowed-tools "${read_tools[@]}" Agent \
    --disallowed-tools Edit Write NotebookEdit Skill Workflow 'mcp__*' \
    --output-format stream-json --verbose \
    <"$followup_prompt" >"$followup_events" 2>"$followup_diagnostics")
  ```

  Capture each resumed invocation in its own events file, retaining the actual
  resume invocation and unchanged Git subject; never concatenate terminal streams.
  Pass the original events plus the supplemental stream to readback; custom
  readback takes `--followup` the same way, checks each stream against the custom
  inventory, and requires its `structured_output`:

  ```bash
  uv run --directory "$skill_dir" --no-project python -I "$skill_dir/scripts/readback.py" standard \
    "$events" "$sid" "$selected_model" "$base..HEAD" "$level" "$readback_json" \
    --head-sha "$head" --followup "$followup_events" --followup-prompt "$followup_prompt"
  ```

  stream-json does not echo a piped prompt, so with `--followup-prompt` (one per
  `--followup`, same order) readback requires each prompt's exact bytes as a typed
  user message after the previous prompt in the session-bound transcript (runtime
  records such as compaction summaries may sit between them), answered first by a
  main-thread message of that follow-up stream, and reports `prompt_delivery:
  verified`; without it `prompt_delivery` is `unverified` and the bound resume
  invocation is the only delivery evidence.

  Repeat `--followup` in execution order only within the caller's recovery budget.
  The helper checks each stream's session, model, runtime and terminal result, the
  correlated reads of standard streams, and the `structured_output` of custom ones;
  it does not check a custom follow-up's reads. A missing or unreadable follow-up
  file, prompt file or (for standard) transcript is a caller-argument problem: fix it
  and rerun readback (an unreadable follow-up may hold the missing read, so do that
  before resuming). An undecodable capture, a malformed transcript line, or several
  transcripts for one session are session problems. It preserves the original
  `result`, every failed/unverified read, and
  supplemental results and denials under `followups`. Adjudicate all of them;
  successful readback does not establish adequate reassessment or erase a finding.
- Compaction alone is not failure or a fresh review.

## Hard rules

- Standard is bundled `/review`, uncustomized; custom is the caller's exact
  bytes as the whole prompt. No imitation prompt, wrapper, receipt store, or
  attempt registry.
- Never edit, comment, post, push, or upload as part of a review.
- Never log secrets or publish raw transcripts or private reasoning.
- State which facts were observed. Missing evidence blocks only its dependent
  claim; it never authorizes broader permissions or executor substitution.
