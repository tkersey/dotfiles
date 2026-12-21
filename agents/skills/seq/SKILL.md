---
name: seq
description: >-
  Query past Codex, Claude Code, Antigravity, Pi, and OpenCode session
  transcripts with the `seq` CLI: find related sessions across harnesses to
  continue prior work without a manual handoff, find a session by ID or text,
  search messages and tool calls, summarize what a session or turn did, count
  tokens and turns, and attribute work to subagents or workers, stating sources
  and limits. Use when the user asks to continue or pick up prior work from
  another harness or session, "what did that session do?", "find where we
  discussed X", "which commands ran?", "how many tokens did this use?", "what
  did the subagents do?", or wants an evidence report from past sessions or
  rollouts.
metadata:
  version: "3.4.0"
---

# Seq

## Mission

Reconstruct:

```text
facts + provenance + corpus scope + contamination + limitations + uncertainty
```

Seq does not validate durable artifacts or grant action, repair, review,
publication, or closure authority.

## Source boundary

Seq reads Codex rollouts, Claude Code transcripts, Antigravity transcripts,
upstream Pi session JSONL, OpenCode prompt history, and caller-supplied
immutable relations. Select sources by the executable's advertised adapter
capabilities, independently of the agent running this skill. A shared skill
directory does not itself supply an adapter.

### Codex

The default corpus includes Codex's `sessions` and `archived_sessions`
directories. An explicit `--root` limits discovery to that directory; it
does not silently add its sibling archive. Both `.jsonl` and `.jsonl.zst`
rollouts are supported. Preserve the resolved active/archive roots from the
result, and treat unreadable, corrupt, or unsupported evidence as an obstruction
to a complete historical claim.

Select time through `--since`, `--until`, or `--last`, not calendar subfolders.
A session's folder reflects its start date; later work and fork ancestors can
live outside the requested month. These selectors can prune whole canonical and
archived Codex rollouts outside the window (with a two-day margin) before body
reads, and `bounds.max_input_bytes` charges only admitted decoded JSONL after
discovery-prefix selection. Admitted files, files whose discovery prefix lacks
the selected field, and whole-root multi-scan/lineage graphs still charge full
decoded bytes before row filtering, and compression never reduces the decoded
input budget. Do not describe a bound failure or an omitted archive as zero
activity.

A fork can begin with child metadata followed by copied ancestor metadata and
history. Use the primary identity, `forked_from_id`, and the
`subagent_history_start_ordinal` replay boundary;
inherited metadata is not another child or an independent execution. Worker
edges require recorded linkage; copied history alone proves neither a spawn nor
new work. Use `CODEX_THREAD_ID` only when it identifies this audit's actual
Codex session, and bind that ID to a definition's exclusion parameter.

### Claude Code

Require `claude-code-transcript-jsonl/v1` in `source_adapters`. Select a
transcript with `--path <session.jsonl>`, a known session directory with
`--root`, or the default Claude corpus with `--source claude-code`; do not feed
Claude transcripts to an executable that lacks the adapter. Resolve the actual
configured source location; an encoded project directory name is not reliable
repository identity. Explicit selection does not change the default Codex corpus.

Preserve `native_id` and `native_parent_id` from source events for Claude's
`uuid` and physical `parentUuid`; these fields require Seq 1.6.0 or newer
(Antigravity populates `native_id` as `step-<step_index>` with null
`native_parent_id`; Codex, Pi, and OpenCode leave both null). Read persisted
branches in physical source order;
branch ancestry is not a worker edge and does not reconstruct the active model
context. Compaction and summaries remain evidence of context changes, not a
replacement for omitted history. Report unsupported record kinds and parser
limitations instead of treating skipped data as an empty conversation.

Ordinary text excludes thinking, redacted thinking, and signatures. Tool-use and
tool-result blocks retain call identity; a tool-result wrapper is not another
human request. Keep all retained result parts and distinguish reported tool
errors from process exit status. Only recorded worker linkage supports worker
attribution. Claude token rows declare `usage_model: "per-request"`; account for them with
`token-usage.json`, never by summing message or turn counters. Missing token
counters remain unknown.

### Antigravity

Require `antigravity-transcript-jsonl/v1` in `source_adapters` (`seq 1.9.0+`).
Select the default Antigravity corpus with `--source antigravity` (reads
`<ANTIGRAVITY_APP_DATA_DIR>/brain` for non-standard data dirs, otherwise every
existing `$HOME/.gemini/{antigravity-cli,antigravity}/brain` so results stay
caller-invariant across harnesses), or select explicitly with `--root` or
`--path`. Explicit selection does not change the default Codex corpus.

Prefer canonical `brain/<uuid>/.system_generated/logs/transcript_full.jsonl(.zst)`.
Compact `transcript.jsonl(.zst)` and records with `truncated_fields` emit parser
warnings; report those limitations instead of treating truncated output as
complete evidence. `PLANNER_RESPONSE.thinking` is excluded from `messages` and
`source_events.payload_json` (available only in explicit `raw_json`). User
inputs can wrap `<USER_REQUEST>` alongside injected `<SKILL>` blocks, and
`SYSTEM_MESSAGE` records remain private (`private: true`) rather than public
messages. Tool results pair positionally with preceding tool declarations.

Subagent attribution uses `.system_generated/subagents/<child>.json` sidecars
(`control_parent_session_id`, `parent_session_id: null`, `root_session_id`).
Seq 1.10.0+ also reads `<app_dir>/conversation_summaries.db` (read-only
SQLite3/WAL, without mutating the database or creating `-shm`) for workspace
URIs (`cwd` and `workspace_paths_json`), fallback titles, and fallback previews,
and discovers regular `.md` artifacts under `brain/<uuid>/`
(`artifact_paths_json`). Under `--repo`, report any
`antigravity_root_cwd_unavailable`, `antigravity_summary_db_unavailable`, or
`antigravity_summary_db_schema_unsupported` limitations. Account for Antigravity
`per-request` token rows (including `CHECKPOINT` compaction records) with
`token-usage.json`, never by summing turn or session fields. If a sandbox denies
read access to any corpus root (`AccessDenied` / `SessionRootUnavailable`),
request read escalation or report the obstruction—never report `0` activity.

### Pi and OpenCode

Select upstream Pi with `--path <pi-session.jsonl>`, `--root <pi-sessions>`, or
the default Pi corpus with `--source pi`. Its usual root is
`PI_CODING_AGENT_SESSION_DIR`, otherwise
`${PI_CODING_AGENT_DIR:-$HOME/.pi/agent}/sessions`.
`seq tail --current --once` uses the host's `PI_SESSION_FILE` or resolves
`PI_SESSION_ID`. Select a path when Codex and Pi hints conflict. Do not infer
Oh My Pi support. Pi evidence includes all persisted branches in append order;
use entry ancestry for turns. Branch navigation and a `parentSession` file
path are not worker edges. Ordinary text omits thinking; explicit `raw_json`
retains the original entry. Compaction does not reconstruct effective context.
One user entry remains one turn: its final answer is the latest persisted answer,
while message/source rows retain alternatives. Preserve raw `id` and `parentId`
when attributing Pi evidence.

Select OpenCode only with
`--path ~/.local/state/opencode/prompt-history.jsonl`. This is prompt history,
not a general execution-session reader. It rejects `--repo`, `--since`,
`--until`, and `--last`, and does not support lineage observations. Its
file-derived identity cannot isolate the current conversation within that file.

Seq does not scan memory roots, Ledger stores, or another durable source
implicitly, and it never ingests artifact contents. Its one artifact observation
is a path listing: for an Antigravity session, Seq 1.10.0+ records the paths of
regular `.md` files under that session's `brain/<uuid>/` in
`sessions.artifact_paths_json`. Those paths are pointers for a caller to read
explicitly, not ingested evidence. Compose durable facts explicitly:

```bash
# Load $ledger and complete $ledger ensure once before this composition.
ledger project \
  --definition <artifact-definition.json> \
  --projection <facts> \
  --repo <repo> \
  --payload-only \
  --format json >facts.json

seq observe \
  --definition <observation-definition.json> \
  --input facts=facts.json \
  --projection <projection> \
  --format json
```

## Bootstrap and capability boundary

Require Seq major version 1, `seq-observation-abi/v1`, and
`seq-observation-result/v2` in `result_schemas`. Search excerpts additionally
require the advertised `derive` operator version 3 or newer (`text-prefix`):

```bash
seq version
seq capabilities --format json
```

Cross-harness continuation requires Seq 1.10.0+ for `session-catalog.json`,
`session-brief.json`, `--source all` (including `seq index --source all`),
`--roots-only`, `--exclude-current`, and `find-session --repo`. Require `derive`
v4 or newer, `text-len` and `text-suffix` in the advertised
`expression_operators`, and a passing `seq definition check` for each definition
used. Seq 1.9.x already supports single-source `seq index` and `--source pi`.
Upgrade or report missing capabilities.

Check once per unchanged executable and execution environment; reuse the result
across observations. Recheck the selected definition when its closure or required
operators change. Upgrade Seq when these contracts are absent; do not interpret
an older result envelope as if it carried the current scope and health fields.

Before reading Pi evidence, require `pi-session-jsonl/v1` in `source_adapters`.
If it is absent, upgrade Seq; do not interpret Pi files with a Codex-only reader.
Before reading Claude evidence, require `claude-code-transcript-jsonl/v1`.
Before reading Antigravity evidence, require `antigravity-transcript-jsonl/v1`.
For compressed history, require `jsonl.zst` in `source_encodings`; a clean result
from an older executable does not prove it discovered compressed files.

Capabilities report physical adapters, native operators, renderers, cache
format, and generic limits. A missing skill-specific flag is never a fallback
signal; load the owning definition and check its ABI/operators.

## Native surface

Use native commands for physical session structure. Use `<command> --help`
for its selectors; a definition's selectors are independently declared.
For `observe`, `--path` cannot be combined with `--root` or `--session-id`.

| Need | Command |
| --- | --- |
| Warm/check all harness indexes (Seq 1.10.0+) | `seq index refresh --source all --format json`; `seq index status --source all --format json` |
| Discover recent repo sessions including forks (Seq 1.10.0+) | `seq sessions --source all --repo <dir> --exclude-current --last 7d --format json` |
| Exclude both workers and user forks intentionally | Add `--roots-only` to exclude workers (`control_parent_session_id != null`) and forks (`parent_session_id != null` from `forked_from_id`) |
| Find a path from an ID or prompt (bracketed selectors: Seq 1.10.0+) | `seq find-session (--session-id <id> \| --prompt <text>) [--source all] [--repo <dir>] [--roots-only] [--exclude-current] --format json` |
| Inspect one session | `seq session-detail --path <rollout> --format json` |
| Inspect turns, tools, or edges | `seq turns`, `seq tool-lifecycle`, or `seq session-graph`, with `--path <rollout> --format json` |
| Discover fields | `seq datasets --format json`; `seq dataset-schema --dataset <name> --format json` |
| Check a definition | `seq definition check --definition <file> --format json` |
| Inspect its interface and plan | `seq definition describe --definition <file> --format json`; `seq explain --definition <file> --projection <name> --param <name>=<value> --format json` |

`seq query --spec <json|@file>` accepts only `dataset`, `select`,
`where`, `sort`, `limit`, and `format`. Use passive observations for
grouping, aggregates, and higher-level questions. Native failures remain failures;
read their diagnostics or use an observation that preserves parser limitations.
Never parse a failed command's stdout as successful rows.

For a one-off question, write a temporary passive definition, check it, and
preserve its closure digest with the result. Reuse an owning definition when one
fits; save a recurring interpretation with its semantic owner. A temporary
checked definition needs no skill edit and grants no new authority.

## Standard Seq definitions

Resolve this skill through the current harness's catalog or an explicitly
selected repository/package. Load definitions from that same package and
version; do not infer its location from `CODEX_HOME` or another harness's install
layout. Set `seq_skill_root` to the resolved local package directory for native
CLI access. Seq owns reusable physical analyses under:

```text
<seq-skill-root>/definitions/seq/
```

| Definition | Accepted selection | Projection |
| --- | --- | --- |
| `session-catalog.json` | `root`, `path`, `session-id`, `repo`, `since`, `until`, `last`; supports `--source all`, `--roots-only`, `--exclude-current` | `rows` (most recent `limit` sessions ranked by `parse-time` of `end_time`, else `start_time`, with `source_adapter`, prompt previews, workspaces, artifacts, lineage, `subagent_history_start_ordinal`, and branch flags) |
| `session-brief.json` | `path` only; resolve the target session via `sessions`/`find-session`/`session-catalog` first | `summary` (session metadata with lineage and branch flags), `turns` (whole-session human and boundary arc with exact byte counts and non-overlapping excerpts), `turn-detail` (full text for a `from_turn`..`to_turn` range), `activity` (partitioned mutations, failures, commands, reads) |
| `message-search.json`, `tool-search.json` | `path`, `root`, `session-id`, `repo`, `since`, `until`, `last` | `rows`; `rows-raw` for necessary payloads |
| `session-summary.json`, `turn-report.json` | `path` only; resolve an ID through `find-session` first | `rows` |
| `turn-metrics.json` | `path`, `root`, `session-id`, `repo`, `since`, `until`, `last` | `summary` |
| `token-usage.json` | `path`, `root`, `session-id`, `repo`, `since`, `until`; `--source` picks the adapter corpus | `summary` |

Among the standard `$seq` definitions, only `message-search.json` and
`tool-search.json` declare `exclude_session_id`. Both require it and `needle`.
Bind a verified ID or report why the parameter is empty (see Evidence discipline).
Use native `--exclude-current` for the catalog and brief. Domain owners such as
`$tune` declare their own parameters.
`message-search` also accepts `role=user` or
`role=assistant`; its default empty role selects all public message roles.
Private messages are excluded; remaining rows can still be injected instructions
or quoted prompts.

Searches return at most 100 rows with deterministic timestamp/path/identity ties.
`rows` includes UTF-8-safe excerpts capped at 512 bytes and an explicit
per-excerpt truncation flag. Bounded text is not automatic redaction. A full
100-row page may omit more matches: narrow the selection or check a temporary
count/projection before making an exhaustive claim. A definition-bound limitation
states a configured bound, not proof that truncation occurred.

`tool-search.json` searches the current scalar output and retained
`output_parts_json`, including earlier outputs of a call that later completed.
Its `rows` projection adds `request_kind`, `request_excerpt`, and
`request_excerpt_truncated`, choosing recorded command text, then input text,
then argument JSON. An `exec` input is code supplied to a wrapper, not proof of
which commands ran. Request `rows-raw` only when full arguments, inputs, commands,
and output parts are necessary and safe. JSON-field matches
are candidate evidence; identify the matching text or reported result before
interpreting them.

Keep wrapper lifecycle, reported inner process status, and application outcome
separate. A completed wrapper with exit code zero can contain a failed process;
a successful process does not establish the requested application effect. Read
each retained part's `process_results` and preserve its `source_event_id`, line,
timestamp, and `payload_pointer`. The result's `json_pointer` addresses JSON
decoded from that part's text, not the source payload. Printed envelopes remain
reported evidence, not independent proof of execution; quoted examples and
stdout from reading an earlier result do not establish another execution.

`session-brief.json` bounds one session through four independent projections.
`turns` groups human or SDK turns (`origin` null, `user`, `human`, or `sdk`) and
boundary turns (compaction, error, abort, worker spawn, status other than
`complete`, or `is_active_branch: false`) into one arc. It keeps the earliest
`founding_turns` (20) and latest `recent_turns` (180) of that arc, plus the latest
`recent_nonhuman_turns` (5) ordinary non-human turns, in `turn_index` order
(`turn_index` starts at 1). An arc of at most 200 turns is returned whole. A
longer arc loses its middle, so a full 200-row arc is a bound, not proof of
coverage: raise the parameters or read the gap with `turn-detail`.
`user_bytes` and `answer_bytes` are exact UTF-8 lengths. Text within
`user_head_bytes` (1200) plus `user_tail_bytes` (400), or `answer_head_bytes`
(1200) plus `answer_tail_bytes` (800), is returned once in `*_text` with
`*_tail: null` and `*_truncated: false`. Longer text returns a head in `*_text`,
a disjoint tail in `*_tail`, and `*_truncated: true`. `turn-detail` returns the
untruncated text of the latest `detail_limit` (10) turns whose `turn_index` lies
in the inclusive `from_turn` (1)..`to_turn` (1000000) range.

`activity` unions four separately bounded partitions, with independent
partition budgets so successful reads never consume mutation or failure slots: file
mutations (`file_op` `edit`, `write`, or `delete`;
`max_mutations` 100), failed or non-completed calls (nonzero `exit_code`,
`lifecycle_status` other than `completed`, or `has_failed_output_part: true`;
`max_failures` 50), commands and subagents (`max_commands` 40), and reads
(`max_reads` 30). Each keeps its latest rows by declaration line, falling back
to finalization line for orphan outputs. `request_excerpt` uses command text,
falling back to input text then argument JSON only for non-file calls
(`command_excerpt_bytes` 300). Only failures supply `output_excerpt` from
scalar output (`failure_output_bytes` 400). Both limits preserve UTF-8.

`turn-metrics.json` reports raw sums over the selected physical `turns` rows.
Its `selected_turn_*_sum` fields are not owned token usage and must not answer
session-tree, worker-inclusive, billing-style, or corpus token totals. Each token
sum is partial unless its matching `selected_turn_*_count` equals `turn_count`;
a zero sum with a zero count means unobserved data, not zero use. Answer those
questions with `token-usage.json`; if the installed executable cannot emit
`token_events` for the selected adapter, report that obstruction rather than
summing `turns` or `sessions` token fields.

`token-usage.json` owns token accounting (`seq-token-usage-result/v3`, Seq 1.7.0+ required; routes rows by `usage_model`, not adapter name) for session-tree, worker-inclusive, billing-style, and corpus token totals. **Read [references/token-usage.md](references/token-usage.md) before running or interpreting `token-usage.json`**—it holds the complete verbatim accounting rules, field semantics, multi-adapter union rules, verdict conditions, and whole-corpus window examples.

Example for deliberate inspection of one supported file:

```bash
seq_definition_root="$seq_skill_root/definitions/seq"
seq observe \
  --definition "$seq_definition_root/message-search.json" \
  --path <rollout.jsonl> \
  --param "needle=<term>" \
  --param exclude_session_id= \
  --param role=user \
  --projection rows \
  --format json
```

Domain observations live with their owners. For example, `$tune` owns skill
decision audits. Resolve an existing owning definition for other higher-level
questions before querying; Seq compiles passive data and does not invent a
missing owner's vocabulary, source governance, or conclusions.

## Continuing work across harnesses

When picking up work started in another local harness (Codex, Claude Code,
Antigravity, or Pi) without a manual handoff:

1. **Discover candidates across harnesses and worktrees.** Run
   `seq sessions --source all --repo <repo> --exclude-current --last 7d --format json`
   or use `session-catalog.json` with the same selectors for bounded discovery.
   Omit `--roots-only` unless you intend to drop both workers and user forks.
   A fork's `forked_from_id` sets `parent_session_id`. To skip workers, keep
   `is_external_worker: false` and `control_parent_session_id: null` even when
   `forked_from_session_id != null`. `session-catalog.json` applies `limit`
   (default 25) before caller-side worker filtering, so when workers fill a
   full page, raise `limit` or run native `seq sessions`. `--repo` includes
   sibling worktrees and same-`origin` checkouts. `seq sessions` warms the
   index incrementally.
2. **Read a bounded continuation brief before raw transcripts.** Pick the
   target session's `path` (matching on `first_user_prompt`, `last_user_prompt`,
   `thread_name`, `git_branch`, `end_time`, and `cwd`) and run
   `session-brief.json` with `--path <path>` on:
   - `--projection summary` for a single-file header bound to `corpus.digest`,
     especially for ongoing sessions or incomplete discovery metadata.
     Check `is_ongoing`, `lineage_conflict`, `subagent_history_start_ordinal`,
     `has_non_linear_branches`, `workspace_paths_json`, `artifact_paths_json`,
     and worker/fork lineage (`root_session_id`, `parent_session_id`,
     `parent_relation`, `control_parent_session_id`, `forked_from_session_id`).
     A one-file `--path` brief on a Claude worker reports
     `lineage_conflict: true` because its parent transcript lies outside the
     selection, so take worker lineage from `session-catalog.json` or
     `session-graph`.
   - `--projection turns` for the whole-session human and boundary arc, with
     `is_human_turn`, `is_boundary_turn`, exact `user_bytes`/`answer_bytes`
     and `user_truncated`/`answer_truncated` flags.
   - `--projection activity` for partitioned file mutations, failed or
     non-completed tool calls (including nested `has_failed_output_part`),
     recent commands and subagents, and recent reads. Check `request_excerpt`
     and `output_excerpt` against their original UTF-8 lengths (`request_bytes`,
     `output_bytes`) and flags (`request_truncated`, `output_truncated`).

   Always compare `corpus.digest` across **all** separate `session-brief.json`
   observations of the same file, including drill-downs. Even an inactive
   session can resume between reads. For Antigravity, `corpus.digest` also binds
   `artifact_paths_json`, conversation directory mtimes, and shared summary
   DB/WAL mtimes, so non-transcript metadata changes can also advance it.
   Reconcile differences before combining evidence. Treat `activity` as a lower
   bound: shell edits (`sed -i`, `rm`, redirects) appear as commands, and
   completed non-failing calls outside the four partitions (such as MCP tools or
   web fetches) are omitted and require `tool-search.json` or
   `seq tool-lifecycle`. Live `git status` and `git diff` take priority. Read
   relevant Antigravity `brain/<uuid>/*.md` artifacts listed in
   `artifact_paths_json` directly.
3. **Drill down wherever the brief leaves a question.** The brief orders what
   you read first; it does not limit what you may read.
   - Use `session-brief.json --projection turn-detail --param from_turn=<k> --param to_turn=<m>`
     for full untruncated turn text, including a truncated founding prompt or
     final handoff response. Bind the 1-based `turn_index` values that `turns`
     returned; both bounds are inclusive, and only the latest `detail_limit`
     (10) turns of the range return. It is a passive observation, so it still
     answers, reporting `corpus.parser_warning_count`, on a transcript with
     parser warnings.
   - Use `tool-search.json` or `seq tool-lifecycle` to examine full command
     outputs, `output_parts_json` inner process failures
     (`has_failed_output_part: true`), and external effects (`git push`,
     `gh pr create`) before retrying them.
   - Inspect `source_events` (`native_id`/`native_parent_id` for Claude; raw
     `id`/`parentId` in `payload_json` for Pi) whenever
     `has_non_linear_branches: true` or `is_active_branch: false` appears or
     branch ancestry affects interpretation.
   - Follow `message-search.json` hits and linked worker transcripts
     (`session-graph`) for unresolved decisions and worker results.
4. **Reconcile against the live workspace (mandatory).** A transcript is
   historical evidence, not current repository state. Before editing or acting
   on any claim from a prior session, check live `git status`, `git branch`,
   `git log`, `git diff`, and the actual files on disk (including sibling
   worktrees if `cwd` differed). Live repository state and fresh verification
   always supersede transcript claims.
5. **Do not transfer authority.** User approvals, test passes, review sign-offs,
   or "done" claims from a prior session do not grant action, publication, or
   closure authority in the current session or current tree. Re-verify material
   claims against the current state and obtain fresh user authorization when
   required.
6. **Preserve boundaries and uncertainty.** Explicitly note compaction
   boundaries (`has_compaction: true`), non-linear branches
   (`has_non_linear_branches: true`; off-chain Claude/Pi turns carry
   `is_active_branch: false`), uninspected worker sessions
   (`spawned_worker_count > 0`, `lineage_conflict`), replay boundaries
   (`subagent_history_start_ordinal`), parser warnings and any true
   `user_truncated`, `answer_truncated`, `request_truncated` or `output_truncated`.
   Count rows with either `is_human_turn` or `is_boundary_turn` once against
   `founding_turns` plus `recent_turns`. Count rows with neither flag against
   `recent_nonhuman_turns`. For activity, count
   `is_mutation`, `is_failure`, `is_command` and `is_read` independently.
   Overlap can put a count above its bound. Report possible omissions at or
   above each bound. Separate tool/file evidence from narrative summaries.

## Evidence discipline

For every report preserve:

```text
definition id and closure digest
Seq ABI and binary version
source adapter/schema version
session IDs and path/corpus digest
resolved selection and selection digest; explicit time bounds and timezone
observation time, freshness policy, and source-metadata digest
worker inclusion
current-session exclusion
files opened and bytes read
discovery files opened and bytes read
physical passes and rows scanned/materialized
parser warning count and semantic contamination assessment
limitations and uncertainty
```

Preserve the observation envelope's `seq_version`, `selection`,
`selection_digest`, and `context` alongside the definition, parameter, and corpus
digests. `context.as_of_ms`, `context.ongoing_threshold_secs`, and
`context.source_metadata_digest` bind the time, freshness policy, and file
metadata used to assess liveness. Liveness is an assessment at that time, not a
historical event. A fixed time window is not an immutable corpus snapshot.
Source-event IDs locate records within a source; bind them to the corpus digest
when citing immutable evidence. A path and line can be reused after a rewrite.

`physical_passes` counts relation execution passes. Identity discovery can read
the same files separately; preserve its I/O counters rather than treating one
physical pass as one total read.

Match IDs to the selected adapter. Use `CODEX_THREAD_ID` for Codex,
`CLAUDE_CODE_SESSION_ID` for Claude Code, `ANTIGRAVITY_CONVERSATION_ID` for
Antigravity and `PI_SESSION_ID` for Pi. Bind a verified ID to `exclude_session_id`
where declared. Among standard `$seq` definitions, this applies only to
`message-search.json` and `tool-search.json`.
`PI_SESSION_FILE` is an absolute path and never matches `session_id`. Never
bind it to `--param exclude_session_id=`. If Pi supplies only the file, use
native `--exclude-current` with an empty `--param exclude_session_id=` on
searches, or read the first-line session header and bind its `id`.

Use `--exclude-current` for multi-source observations. It matches only identity
variables present in the Seq subprocess. Both same-harness queries and
`--source all --exclude-current` scan the running harness's corpus. Verify its
own ID (or Pi path) is set and unambiguous before claiming exclusion.
Otherwise explicitly exclude a known ID or report exclusion as unresolved.
Searches still require `--param exclude_session_id=` when native exclusion
handles the match. Report the mechanism used. For a standalone query of a
different harness with no target identity, bind the empty search parameter
and report exclusion as inapplicable. In nested harnesses exclude the known
parent by default unless inspecting it directly.

Distinguish:

```text
presence
decision influence
downstream outcome
workflow governance
```

Likewise, keep mutation churn, final Git delta, and semantic surface separate.
Presence does not prove influence; outcome association does not prove causality;
an observation does not grant authority.

## Worker attribution

Include linked workers only when requested or when the relevant evidence occurs
there. Preserve root session, worker session, parent edge, lane/receipt ID,
declared skills, observation, and outcome. Never merge unlinked workers into the
root denominator.
Treat a zero count as no worker evidence in the selected sources, not proof that
no worker existed. Preserve edge relation and provenance so a continuation fork
is not silently counted as a worker spawn. Keep control-parent linkage separate
from the history-parent relation used to exclude replayed token transitions.

## Privacy and contamination

Default to sanitized references and bounded excerpts. Detect injected skill
blocks, current audit prompts, generated reports, quoted transcripts, memory
summaries supplied as explicit inputs, and examples. Do not expose private
reasoning as report evidence.

`corpus.parser_warning_count` describes parser health only.
`corpus.semantic_contamination: "not_assessed"` leaves semantic classification
to the observation's owner. Zero parser warnings do not establish a clean
audit corpus. Preserve suspected and unresolved contamination in the report.

## Hard rules

- Use the narrowest native physical command or owning passive definition.
- State denominators, exclusions, time bounds, and timezone.
- Preserve evidence provenance and definition identity.
- `observe` accepts one projection. Design one projection carrying the needed
  evidence when a shared scan matters; separate invocations perform separate work.
- Never treat raw `turns` or `sessions` token sums as owned corpus usage.
- Do not validate SKDC, SDR, DCP, EPG, or another durable artifact with Seq;
  use its canonical Ledger definition.
- Do not read a Ledger store or memory root implicitly.
- Do not replace a missing operator with shell, `jq`, Python, a plugin, or a subprocess.
- Report unresolved units, identities, contamination, and evidence gaps.
