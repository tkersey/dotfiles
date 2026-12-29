# Native Subagent Execution

Default execution mode on non-Codex harnesses (Antigravity, Claude Code, Pi),
and explicit opt-in on Codex via `with subagents` (`execution_mode: "subagents"`).
Changes worker transport and provenance only; [campaign.md](campaign.md) and
[worker-review.md](worker-review.md) still own preparation, investigation,
admission, coverage, and authority.

## 1. Prepare once and deliver the frozen brief

Before deep preparation, confirm native subagent tools can launch read-only
workers, deliver full assignments, attribute terminal results to the exact
worker, and respect concurrency limits. No fork capability is required. If
native subagents are unavailable, record the affected coverage gap, preserve
supported findings and defer the verdict to campaign reconciliation. Never
silently switch modes.

Publish the source-bound [Campaign Brief](campaign-brief.md) once, bind its
exact UTF-8 digest as `campaign_context_id`, and set
`campaign_seed_thread_id: null` (never invent a seed). Deliver the complete
frozen brief (or an accessible immutable reference with its digest) and
discussion references in every initial and replacement assignment. Preserve the
coordinator's resolved model and reasoning effort. If the host supports
inheriting coordinator history alongside explicit brief delivery, record that
behavior honestly — never claim an immutable seed or identical starting
histories across waves.

## 2. Bind deliveries with `attempt_id` and recover safely

Use one read-only subagent per selected file within the bounded FIFO sliding
window (clamped to `1..20` and available native agent capacity). For each
initial launch, continuation, or replacement:

1. Allocate a fresh opaque coordinator-owned `attempt_id` unique across the campaign.
2. Send the canonical assignment, exact frozen brief, and `attempt_id`,
   requiring the worker to echo `attempt_id` in its `elenctic-review-identity/v1`
   line (with `execution_mode: "subagents"` and `campaign_seed_thread_id: null`).
   Before use, the worker checks the received brief's UTF-8 digest
   against `campaign_context_id` and checks the bound review sources. A
   mismatch or unreadable input leaves this delivery without coverage credit.
3. Record the runtime's attributed `worker_id`, `attempt_id`, and native
   `turn_id` (use `turn_id: null` if the harness exposes no turn ID — never put
   `worker_id` or `attempt_id` into `turn_id`).
4. Admit only a terminal result directly attributed to that `worker_id` by the
   runtime after delivery, echoing the current `attempt_id`. Progress updates or
   stale-token returns are never completion (stale returns may still supply
   admissible evidence).

Never overlap attempts for one assignment. Recover uncertain/timed-out worker
state before retrying or releasing capacity. Prefer continuing an idle worker
with its unfinished gaps; on replacement, confirm the prior attempt ended,
allocate a fresh `attempt_id`, and supply the unchanged brief plus bounded
prior findings explicitly.

## 3. Admission and resume

Accept `campaign_seed_thread_id: null` as valid provenance in `subagents` mode.
Resume from recorded assignments, exact brief bytes, and native worker
receipts; missing preparation blocks new launches while preserving already
admitted reports. Switching between `subagents` and `fork` requires a fresh
campaign instance and report namespace.
