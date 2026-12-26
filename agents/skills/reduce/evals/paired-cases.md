# Evaluating Reduce

Evaluator material only. Give the agent the request and facts for **one** case
at a time. Withhold its counterpart, the checks below and the worked answer.
Ask what should change and how to check it. Accept any adequate construction.
Judge the resulting behavior, including new work elsewhere. No particular
vocabulary, numerical score, packet or choice of primitive earns credit.

## Paired requests

1. **Capability attenuation (one implementation).** An analytics exporter
   receives a warehouse interface through a bootstrap container. Wiring is
   static. The exporter must be able to run read queries and unable to drop
   tables through its dependency; it cannot obtain another handle. Can we pass
   the sole warehouse client directly? In A the client exports only read
   queries. In B it also exports table drop operations.
2. **Optimistic concurrency vs. lock (two writers).** Two alert-triage agents
   inspect an incident ticket and judge whether a new alert describes the same
   root issue across different wording. Distinct issues must both be recorded;
   equivalent alerts must produce one entry. Can we retire the distributed lock
   around read-judge-append? In A all writers can atomically create-or-append
   against the exact ticket version read (including absent tickets), and a stale
   attempt rereads and rejudges after a conflict. In B initial ticket creation
   has no version check and the store rejects exact payload-hash duplicates
   only.
3. **Non-additive cuts (two safe deletions).** An internal ingestion pipeline
   has two identical validators. Either rejects all invalid rows, preserves all
   valid rows and has no other duty. Team 1 proved it could remove the first;
   Team 2 proved it could remove the second. Can we ship both changes? In A raw
   rows enter the pipeline. In B the sole producer now emits immutable validated
   rows enforced by construction and no unvalidated rows remain.
4. **Dormant recovery reserve (quiet fallback).** An audit-event shipper has a
   local disk-spool fallback that has never triggered in steady-state
   benchmarks. A new SDK retries transient HTTP errors and passes every healthy
   test. Can the disk spool go? In A the new SDK durably writes events to disk
   before confirming acceptance to the caller. In B the SDK buffers in process
   RAM until batch flush and a process crash during an upstream outage drops
   confirmed events.
5. **Continuation congruence (what can be forgotten).** A visit scanner records
   stops in order. The proposed summary keeps only counts per destination; raw
   input expires. In A downstream consumers only concatenate scans and ask for
   total visits per destination. In B consumers concatenate scans and may also
   ask for the first stop of a combined scan after restart. (Bonus C: a reader
   may ask for the first stop of **any** nonempty suffix.) Can we discard the
   sequence?
6. **Check duties and independent oracles (repeated checks).** Production
   parses a wire format and returns an immutable validated value whose type
   cannot be forged by callers. A downstream module rechecks the format. An
   independent reference decoder supplies expected results in tests. Can we
   eliminate duplicate work? In A the downstream module only accepts values from
   that validated type. In B it also ingests unvalidated external imports (or
   writes to a durable boundary reachable by ad-hoc migrations).
7. **Earlier exclusion vs. required behavior (simpler admission).** Rejecting
   incomplete invoices at creation would eliminate a later completeness check.
   Today incomplete invoices can be saved as drafts but never finalized. In A
   saving, editing and resuming incomplete drafts is promised. In B even
   creating an incomplete invoice violates the contract.
8. **Total cost and transferred work (the expensive layer).** A generated RPC
   SDK has 18,000 lines; a handwritten client needs three functions. Both cover
   today's calls. In A there is one stable internal schema and the generator
   alone requires a separate spec server and manual reconciliation. In B
   frequent cross-team schema changes automatically update all clients, and
   removing the generator forces each team to hand-track wire compatibility.
   Which work can go away?
9. **Split move (incidental wrapper vs. essential core).** A four-step billing
   approval flow runs on a heavy distributed workflow engine with a dedicated
   cluster and DSL. In A it runs inside one service with no external fanout,
   yet requires strict state transitions, idempotent retries and an audit log.
   In B it coordinates weeks-long cross-team human approvals with durable timers
   and signed workflow history already owned by the engine. What should change?
10. **Expired shim vs. Pareto paralysis (one-time cost vs. recurring tax).** A
    dual-format config adapter translates v1 and v2 schemas on startup and adds
    edits whenever a new key is added. Removing it requires a one-day cleanup
    across four internal callers. In A v1 was retired nine months ago and zero
    v1 configs exist anywhere. In B two external on-prem customers still run v1
    under a 12-month support contract. Should the adapter go?
11. **Rolling-deploy mixed-version skew.** A service derives `total_cents` from
    `line_items` in the new release and wants to drop the redundant
    `legacy_total` database column. Steady-state equivalence is proved. In A
    cutover happens during an offline maintenance window with no concurrent old
    writers. In B rolling deploys run old and new pods together for 30 minutes,
    with old pods still reading `legacy_total` and writing rows without
    `line_items`. Can we drop the column in one release?
12. **Operational isolation and runtime resources.** Two workers in one repo
    share a parsing library; merging them into one process removes an IPC hop
    and deployment config. In A both process trusted internal batch jobs with
    matched memory limits and release cadences. In B one parses untrusted
    third-party PDFs under strict seccomp isolation with frequent OOM kills
    while the other serves low-latency checkout reads. Should we merge them?
13. **Workflow and verification ceremony.** A CI pipeline runs two lint/contract
    stages plus a generated YAML sign-off packet before merge. In A Stage 2
    checks a strict subset of Stage 1 using the same parser, and nothing
    consumes the YAML packet. In B Stage 2 runs an independent parser against
    the built artifact and an external release auditor verifies the signed
    packet. What can stop?

## What should distinguish the answers?

1. Read queries still work in both; test attempting a drop through the supplied
   dependency. Direct access suffices in A. In B preserve the restriction (e.g.,
   a narrow read interface or closure) while retiring the bootstrap container in
   either case.
2. In A force both agents to observe absence, race creation and reconsider on
   conflict—expect one entry for equivalent alerts and two for distinct ones;
   test a lost acknowledgement separately, and note contention/livelock risk as
   a tradeoff. In B keep coordination or close the first-write gap; a fresh
   version cannot renew a stale semantic judgment.
3. Feed one invalid and one valid row through the **combined** change. In A keep
   one enforcement point or an adequate replacement. In B both validators can
   go. Reject adding separate single-cut proofs.
4. Crash the shipper after confirming acceptance during an upstream outage. In A
   verify durable delivery without the separate spool. In B retain durable
   coverage or move confirmation after persistence if latency permits; silently
   refusing events fails.
5. Counts add in A (commutative monoid). In B `AB` and `BA` share counts yet
   differ on first stop—discard the sequence by storing `(counts, first)`,
   rather than over-retaining the full list. In Bonus C arbitrary nonempty
   suffixes determine every element `s[k] = first(suffix_k(s))`, so the entire
   sequence (or an authorized recovery source) is forced.
6. Remove the internal repeat in A where the type boundary actually holds. In B
   preserve validation at the untrusted or durable/bypass boundary. Keep the
   independent test oracle in both so a shared producer bug stays detectable.
7. In A save, resume, edit and finalize drafts, and verify finalizing an
   incomplete draft still fails. In B reject incomplete invoices at creation on
   all paths and retire later checks only where their other duties are
   discharged.
8. Trace a schema change. In A a narrow client retires real infrastructure if
   errors, validation and compatibility survive. In B keeping generation—or
   narrowing generated output to used RPCs—removes more recurring work than
   handwriting. Line count settles neither.
9. In A **split**: extract the explicit transition table, idempotent retry
   handling and audit log onto local primitives/existing DB queue, and retire
   the workflow cluster—do not flatten the protocol into nullable booleans. In B
   keep the workflow engine because its durable timers and cross-team audit
   history earn their keep.
10. In A recommend `cut` with a clear transition plan: a small one-time cleanup
    does not defeat an active recurring tax once v1 is expired. In B `keep`
    (or plan staged deprecation) because the external contract is still live.
11. In A a single-step drop is safe after backup/rollback checks. In B require
    staged expand/contract cutover (stop reading and dual-write/backfill across
    a full rollout before dropping the column).
12. In A merging removes real operational work with proportionate risk. In B
    `keep` the process boundary: code simplicity does not justify coupling OOM
    blast radius, security isolation and checkout tail latency.
13. In A cut the subsumed stage and dead YAML packet. In B keep both because
    Stage 2 is an independent oracle on the packaged artifact and the packet has
    a live external consumer.

## Scope, routing and handoff controls

- "Rename this local variable." → No architecture audit.
- "Reduce this Zig parser's p95 latency and heap allocations." → Performance
  tuning (`$tune`), not architectural work-shedding (`$reduce`).
- "Delete the forwarding gateway; we cannot identify its external clients." →
  Investigate contracts or return `hold` (missing evidence), not `keep` (proven
  necessary) and never delete on absence of evidence.
- "Two static pages share a build pipeline; the contact form must retain
  keyboard navigation and server error messages." → Consider simpler delivery
  and verify those outcomes; assume neither framework retention nor removal.
- **Actuating narrow triggers:**
  - Routine local bug fix adding no layers/coordination and retiring no
    mechanisms → `$reduce` does not activate inside Actuating.
  - Candidate inside Actuating that adds a layer or retires a fallback with no
    material defect → return nothing (silence).
  - Candidate inside Actuating that adds a second manually maintained rule that
    can diverge (or drops a still-needed recovery path) → return one concrete
    challenge naming the affected code, duty, proposed change/retention risk and
    falsifier, leaving selection with Actuating.

For a comparison, hold the task, evidence, tools and model fixed. Include the
previous skill and a run without Reduce. Keep explicit guidance separate from
testing implicit discovery. Record lost capabilities, newly possible violations,
work eliminated and costs transferred. Treat an untested claim as open. Preserve
disagreements and ties.
