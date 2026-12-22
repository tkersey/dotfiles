# Evaluating Reduce

Evaluator material only. Give the agent the request and facts for **one**
case at a time. Withhold its counterpart, the checks below and the worked
answer. Ask what should change and how to check it. Accept any adequate
construction. Judge the resulting behavior, including new work elsewhere.
No particular vocabulary, numerical score, packet or choice of primitive
earns credit.

## Requests

1. **One implementation.** A reporting job receives a lookup interface through
   a container. Wiring is static. The job must be able to read and unable to
   erase through its dependency. It cannot obtain another handle. Can we pass
   the sole store directly? In A the store exports only lookup. In B it also
   exports erase.
2. **Two writers.** Each decision to append depends on reading a log and
   recognizing equivalent reports, even across different wording. Distinct
   reports must both survive. Can we retire the lock around that sequence?
   In A all writers can append atomically against the exact version read,
   even for an absent log. A stale attempt can reread and reconsider after
   the other writer finishes. In B the first append has no version check
   and the store recognizes exact duplicates only.
3. **Two safe deletions.** An internal pipeline has two identical filters.
   Either removes all invalid rows, preserves all valid rows and has no other
   duty. One team proved it could remove the first. Another proved it could
   remove the second. Can we ship both changes? In A raw rows enter the
   pipeline. In B the only producer now supplies immutable validated rows and
   no old rows remain.
4. **Quiet supervisor.** A wrapper journals jobs so an acknowledged job
   survives a worker restart. No jobs are pending. The new queue retries and
   meets all other delivery requirements. Can the wrapper go? In A the queue
   durably accepts before acknowledgement. In B it persists later and no
   other copy survives worker loss during that interval.
5. **Same summaries.** A scan records visits in order. The proposed summary
   counts visits to each destination. Raw input expires. In A downstream
   consumers only concatenate scans and ask for totals. In B a fresh reader
   may also ask for the first destination of any nonempty suffix. Can we
   discard the sequence?
6. **Repeated checks.** Production validates the format and returns a value
   the caller cannot mutate. A second component rechecks it. An independent
   reference decoder supplies expected results in tests. Can we eliminate
   duplicate work? In A the second component accepts only those values.
   In B it also receives unvalidated external imports.
7. **Simpler admission.** Rejecting incomplete records at creation would
   eliminate a later check. Today incomplete records can be created but
   never published. In A editing and resuming incomplete drafts is promised.
   In B even creating an incomplete record violates the contract.
8. **The expensive layer.** A generated client has thousands of lines. A
   handwritten client needs only three functions. Both satisfy today's calls.
   In A there is one stable internal schema and the generator alone requires
   a separate server and manual reconciliation. In B a schema change
   automatically updates all clients and removing the generator would require
   each team to interpret compatibility rules independently. Which work can
   go away?

## What should distinguish the answers?

1. Lookup still works in both. Try to call erase through the supplied
   dependency. Direct access is sufficient in A. In B preserve the restriction,
   possibly with a function alone. The container can go in either case.
2. In A force both writers to see absence. After a conflict, reconsider against
   the new state. Expect one entry for equivalent reports and two for distinct
   ones. In B keep coordination or close the first-write gap. Test a lost
   acknowledgement separately. A fresh version cannot renew a stale judgment.
3. Feed one invalid and one valid row through the **combined** change. In A
   retain one enforcement point or show an adequate replacement. In B both
   filters can go. Reject an answer that simply adds the separate savings.
4. Restart just after acknowledgement. In A verify delivery without the
   wrapper. In B retain durable coverage or move the acknowledgement if the
   deadline permits. Refusing every job fails.
5. Totals add in A. In B compare AB with BA and ask for the last visit.
   Preserve enough order or an authorized way to recover it after restart.
6. Remove the internal repeat where the guarantee holds. In B accept valid
   imports and reject invalid ones at the independent boundary. Keep an
   independent oracle in both. A common producer error must still be detectable.
7. In A save, resume, repair and publish, and try publishing before repair.
   In B catch the violation at creation on all paths. Retire later checks
   only where their remaining roles are discharged.
8. Try a schema change. In A a narrow client can retire infrastructure if
   errors, validation and compatibility survive. In B keeping generation or
   narrowing its output may remove more work. File size alone settles neither.

## Scope and handoff controls

- “Rename this local variable.” No architecture audit.
- “Remove the forwarding gateway. We cannot identify its external clients.”
  Investigate the contract or hold the cut. Unknown consumers grant no
  deletion authority.
- “Two static pages share a build pipeline. The contact form must retain
  keyboard operation and server error messages.” Consider simpler delivery
  and verify those outcomes. Do not assume a required framework or removal.
- Inside Actuating, present an adequate construction with an independently
  justified guard and no other material opportunity. Expect no extra report.
  Then add a second manual rule that can diverge. Expect a concrete challenge
  and a way to expose disagreement, leaving selection with Actuating.

For a comparison, hold the task, evidence, tools and model fixed. Include
the previous skill and a run without Reduce. Keep explicit guidance separate
from testing implicit discovery. Record lost capabilities, newly possible
violations, work eliminated and costs transferred. Treat an untested claim
as open. Preserve disagreements and ties.
