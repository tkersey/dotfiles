# Seq `token-usage.json` accounting

Loaded on demand from [SKILL.md](../SKILL.md#standard-seq-definitions) before running or interpreting `token-usage.json`.

`token-usage.json` owns token accounting for every adapter that emits
`token_events` and returns `seq-token-usage-result/v3`. Route each row by the
evidence it carries, never by adapter name: rows declaring
`usage_model: "per-request"` use per-request accounting, and every other row
uses cumulative lineage accounting. Within one observation both feed one
result: `usage_count = transition_count + request_count`, shared totals, one
verdict, and `usage_scope: "observed-owned-usage"`: each counted transition is
attributed once to its lineage owner, and each counted request to its author
or, when no row proves an author, to the whole read corpus. `candidate_count`
counts the selected sessions' token records, copies included, inside the window
by each record's own timestamp; an untimed record counts as inside a bounded
window. It leaves out a cumulative record that repeats an earlier record's
recorded total input, output, and total tokens in its session with the same
`has_total_usage` and `has_last_usage`, and one excluded as a replayed ancestor
transition. It counts records, not requests, so it can exceed `usage_count`. The
definition reads `token_events` fields first released in Seq 1.5.0 and merges its
cumulative and per-request rows with the `union` operator first released in Seq
1.7.0; require Seq 1.7.0 or newer and report an older executable's rejection of
the definition as an upgrade obstruction. An adapter whose token events Seq refuses (Pi returns
`PiCumulativeTokenEventsUnavailable`) is an obstruction; report it rather than
substituting another sum.

Every accounting model reports the same quantities. `input_tokens` includes
cache reads and cache writes, `cached_input_tokens` is cache reads,
`cache_creation_input_tokens` is cache writes, `output_tokens` includes
reasoning, and `total_tokens = input_tokens + output_tokens`. A field total is
null when any counted unit lacks that field: cumulative counters report no cache
writes, and an adapter may omit reasoning. Unknown is not zero. Compute cached
percentage as `cached_input_tokens / input_tokens * 100`; leave it null for zero
or unknown input.

Return `invalid` for inconsistent counters and `unavailable` when missing fields,
ambiguous or unresolved ownership, total-only legacy snapshots, unresolved time
or ancestry, or no counted usage prevent accounting. Both verdicts carry null
token totals and diagnostic counts. A `valid` verdict means the observed counters
are consistent and attributed as `usage_scope` states, not that corpus coverage
is complete: numeric results do not certify that every request or selected
session recorded usage. Preserve
the diagnostic counts alongside the totals. Require a timestamp to assign usage
to a bounded window.

`--session-id` and `--path` select a seed session. The definition counts the seed
and every descendant Seq read, following `control_parent_session_id` and falling
back to `parent_session_id` when no control parent is recorded. The control
parent selects workers and the history parent records ancestry; they may differ
legitimately. Which descendants Seq reads depends on the adapter and selector:
Codex reads the selected lineage for either selector. With the Claude corpus selected (`--source claude-code` or a Claude `--root`;
Seq's default corpus is Codex), a Claude `--session-id` or `--path` reads its
linked session family. With the Antigravity corpus selected (`--source
antigravity` or an Antigravity `--root` or canonical `--path`), Seq reads the
selected conversation and its transitively linked `subagents/<child>.json`
family, counting the seed and every descendant it read.
Workers without recorded linkage are never included. Report worker inclusion
from the sessions actually read (`corpus.sessions`), not from the selector. For
an exact-session question, use a checked variant that selects only the seed
after ownership; do not silently present a tree total as the selected session
alone. `--repo` excludes evidence outside that repository. Use a broader source
scope without a repository filter when the question requires complete ownership.

**Cumulative accounting.** A cumulative row asserts running totals. For a
complete modern tuple, the transition is
`(total_token_usage - last_token_usage) -> total_token_usage`, and the counted
delta is `last_token_usage`. Validate nonnegative counters, cached/input and
reasoning/output subsets, reported totals, and the implied predecessor before
deduplication. Exact repeated profiles count once; a contradictory repetition
cannot erase invalid evidence. Different plausible profiles for one cumulative
total leave ownership ambiguous.

Exclude a matching ancestor transition only when the child's persisted rollout
ordinal places the record before `subagent_history_start_ordinal`. The physical
`source_ordinal` is an occurrence index, not that persisted ordinal. A record
after the boundary can repeat a seeded baseline without new usage. For child
progress, require the latest preceding complete observed cumulative tuple to
equal `total_token_usage - last_token_usage` in all five components. Neutral
records preserve that baseline; incomplete or invalid assertions break it.
Preserve same-session exact-profile deduplication across the boundary. This
retains proven child work even when an ancestor later records the same tuple.

A child record that chain does not prove is owned only when it starts a fresh
counter and no ancestor holds an identical record. It starts a fresh counter
when it is the session's first usage assertion or its implied predecessor is
zero in all five components. A record whose position is unknown (no persisted
ordinal or no recorded boundary) gets the same check, proven or not. The lineage
join compares the record with every ancestor record in all ten counters. A copy
carries its original's counters exactly, so a match leaves the record
unavailable as a suspected copy, never counted; an unmatched record is the
child's own. Only `last_token_usage` is counted, never an inherited baseline.
Codex forks and workers restart their counters at zero and copy no ancestor
counters, so this rule, not counter equality, attributes their work.

A record before the boundary that matches no ancestor, or one that follows a
broken chain without a fresh start, leaves attribution unavailable. Retain
sibling and independent-root usage. Apply session and
time selection after ownership, preserving unresolved ancestry even when the
selected child or window omits the ancestor. Tree-inclusive selection loads
history ancestors for ownership; an ancestor outside the selected control tree
is read without counting its work. Under `--repo`, an in-repository child of an
out-of-repository ancestor can therefore be unavailable.

Missing cached/reasoning fields are unknown, not observed zero; they can prevent
exact lineage attribution without making the source malformed. Do not sum
cumulative legacy snapshots or infer unsupported increments from their order.
An absent, excluded, or unread history ancestor leaves descendant ownership
unavailable, because copies of its records cannot be ruled out. A readable
ancestor with no asserted token tuples cannot be the source of a copy and does
not block its descendants.
`token_usage_observation_count` measures asserted records before replay removal;
replayed counters and observed zero remain evidence. Neutral records alone do not
establish an ancestor's usage baseline, though neutral leaves remain harmless.
Retain genuinely observed zero-token transitions as valid zero usage. Null-info
events are neutral observations without a usage tuple; count them as no-usage
observations without treating them as zero-token transitions. A compaction
marker is neutral too: a record whose last-usage components are all zero with a
positive last total, and whose running totals are internally consistent, reports
a context size, not usage. Codex writes one after each compaction. The
compaction request's own usage never enters Codex's cumulative counters, so a
cumulative total over a compacted session is a lower bound by that request.

**Per-request accounting.** A per-request row reports one request's own usage,
identified by `request_key`. A request counts at most once, as the class
precedence and ownership rules below decide. History ancestry does not apply:
request identity, not counter equality, removes replayed history.

Each per-request row receives exactly one class, in this precedence. A copy
(`request_record: elsewhere`) is replayed: it never owns usage and never affects
the verdict. Impossible counters (a declared invalid quantity, a negative
counter, cache reads, cache writes, or both above input, reasoning above output,
or a total other than input plus output) are invalid. A row without
asserted usage (unanswered, or a response with no usage) is no-usage. A row
whose `usage_finality` is `provisional` is provisional. A keyed provisional
request whose usage is `usable` with input, output, and total counters counts
and is reported as inferred final: older transcripts record no stop reason on
most finished responses, so without this rule their history would be silently
undercounted. Its recorded usage is the best available record and a lower
bound, because a request that was interrupted, or that is still streaming in a
live session, can understate output. A keyless provisional row, or a keyed one
without those counters, is reported without being counted. Report
`inferred_final_observation_count` with the totals. Unknown finality, usage not
declared `usable`, or asserted but unreadable usage is missing core evidence,
and a final, usable request without a key is unkeyed. Every other row is
eligible. A row's class depends only on its own request evidence. Per-request
rows never enter cumulative accounting, even when they also carry running
totals.

Ownership precedes these diagnostics. A row without a key cannot be matched to
other rows of its request, so its own class applies; a declared `elsewhere` copy
stays replayed. For a keyed request, a `here` row proves its source issued the
request, whatever that row's class: the author's rows decide the request's
class, and every other row of that key is a copy, replayed and never counted or
verdict-changing whatever its own counters say. A key with no `here` row
(`unplaced` or null authorship) counts once only when the selection is the
whole read corpus. Every evidence row of a counted key that carries usage (the
author's rows, or every row of an unowned key) must agree on usage; otherwise
the key is ambiguous. The request counts when any of those rows is eligible or
inferred final, and is reported as provisional or no-usage only when none is. A
request's time is the earliest timestamp among the author's rows, or every row
of an unowned key, in the read corpus, because a copy made on resume can carry
a later one; when the original transcript is not in the read corpus, a
re-stamped copy places the request at its copy time. A `--session-id`,
`--path`, or `--repo`
selection cannot read copies held elsewhere, so unowned keys leave ownership
unresolved. An explicit `--root` is the whole read corpus for this rule, so
totals from partial or overlapping roots of one adapter must not be added. Two
sessions that both claim to have issued one key are unresolved.
Apply the time window to the request's time, not to each copy; the replayed
count and `candidate_count` are record diagnostics that place each record by its
own timestamp, with an untimed record inside a bounded window. Ownership,
agreement, and time are resolved only for a request that could count or change
the verdict (eligible, invalid, or missing core evidence); a no-usage or
provisional request is reported without ever making the result unavailable.
In a bounded window, a
missing timestamp leaves time unresolved for a request that would count or
change the verdict, while a no-usage request is reported as unplaced, as in
cumulative accounting.

Adapters differ only in the evidence they supply. Claude transcripts with
request records mark `here`, `elsewhere`, or `unplaced`; older transcripts
without them leave authorship null. Antigravity transcripts (`seq 1.9.0+`,
`antigravity-transcript-jsonl/v1`) emit one per-request row per
`PLANNER_RESPONSE` and usage-bearing `CHECKPOINT` compaction record, keyed
`<conversation_id>:step-<step_index>` and marked `here` (or `unplaced` on
lineage conflict), with normalized `input_tokens = raw.input_tokens +
raw.cache_read_tokens`, `cached_input_tokens = raw.cache_read_tokens`,
`cache_creation_input_tokens = null`, and `reasoning_output_tokens = null`. For
per-request sessions with `sessions.lineage_conflict: true` (such as a missing
or corrupt worker parent sidecar), `token-usage.json` increments
`unresolved_ancestry_observation_count` and returns `verdict: "unavailable"`.
From Seq 1.8.0, Codex CLI 0.166 and later
rollouts emit one final per-request row per `token_usage_record`, keyed
`<thread_id>:<response_id>` and marked `here` when the thread is the rollout's
own. In a rollout with records, Seq drops a `token_count` snapshot only when a
record carries its usage, when it re-reports an earlier snapshot, or when it is
a compaction marker; snapshot usage no record covers stays a cumulative row.
Those Codex totals include compaction requests; an older executable reads the
same rollouts through cumulative accounting, as a lower bound. In a child
session, a kept snapshot that follows dropped covered snapshots cannot prove
progress, so that session's usage is unavailable rather than guessed.

```bash
seq_definition_root="$seq_skill_root/definitions/seq"
for source in codex claude-code antigravity; do
  seq observe \
    --definition "$seq_definition_root/token-usage.json" \
    --source "$source" \
    --since 2026-11-01T00:00:00-07:00 \
    --until 2026-11-08T00:00:00-08:00 \
    --projection summary \
    --format json
done
```

One observation reads one adapter's corpus. `--source codex|claude-code|antigravity`
selects that adapter's default root; without one Seq reads the Codex corpus,
which includes both default Codex directories. For usage across agents, run once
per source as above, report each source's `corpus.adapter`, `corpus.digest`,
`sessions`, `verdict`, and `limitations`, and add shared totals
(`input_tokens`, `cached_input_tokens`, `output_tokens`, `total_tokens`) only
when every counted verdict is `valid` (leaving `cache_creation_input_tokens` and
`reasoning_output_tokens` null whenever any counted adapter reports null). Seq
1.6.2 excludes Claude Code workflow
`journal.jsonl` files from the Claude corpus; Seq 1.6.1 rejects a whole Claude
corpus that contains them (`UnclassifiedSessionFormat`) for every observation,
while `--session-id` and `--path` selections still read. Use Seq 1.6.2 or newer
for a whole-corpus Claude question; on an older executable, report that
obstruction rather than substituting another sum. Replace these example bounds
with the requested window and its actual timezone offsets. An explicit root must
contain every relevant session and ancestor, not just session starts inside the
window.
