# Verification construction

Use when designing or reducing costly verification, diagnosing slow
qualification, or weighing a broad retry while verification cost impedes the
Goal. Keep [proof acceptance](construction.md#proof-acceptance) authoritative,
reusing existing build graphs, logs, and proof inventory (no new registry or
gate). Apply [Tune performance guidance](../tune/performance.md) within
Actuating's existing authority.

## Preserve deciding evidence

Identify the source-backed obligation and distinct failure-exposing contribution
of any expensive check being changed (independence, scale, sequence, lifetime,
environment) from the source and reachable mechanisms, not only surviving tests.

| Change | Required preservation argument |
|---|---|
| Remove identical invocation | Equivalent inputs, fresh starting state, and observations; repetition adds no scheduling, statistical, or lifecycle coverage. |
| Shrink composed fixture | Affected path delegates scale-sensitive behavior to the tested owner without adding an untested transformation. |
| Consolidate failure/resource cases | Preserves disturbance, branch cardinality, sequence, peak live state, and bound (counts alone do not establish resource dominance). |

If preservation cannot be established cheaply, keep the discriminating witness
and trim surrounding setup while asserting the required transition was reached.

## Construct necessary work

- Share immutable setup while creating fresh mutable sessions; never certify
  production logic using shared production helpers.
- Locate exhaustive fault injection at the owning transaction; retain integrated
  checks where callers add partial commit, custody, lifetime, or retry duties.
- Bind build-artifact reuse to actual dependency-closure inputs (toolchain,
  target, flags, generated/embedded assets). A compilation cache hit is never a
  passing test result for changed checks.
- Compare sharing against transfer, setup, and serialization overhead; fewer
  jobs alone do not guarantee shorter wall time.
- When a failure family exposes a test gap, weigh an existing generator,
  independent oracle, or mechanical law against focused witnesses without
  replacing required [re-injection](counterexamples.md#re-inject-confirmed-defects).

## Choose the next execution

After unsuccessful or inconclusive qualification, run the
[progress check](recurrence.md#progress-before-another-iteration) before
another broad retry. Separate setup, build, run, transfer, queueing, and
finalization across limiting paths (distinguishing elapsed wall time from total
runner work). Resolve isolated uncertainties with the smallest discriminating
check first; avoid broad retries while an unaffected blocker remains open.

Focused diagnostics never waive final required qualification on the delivered
head (keeping cold and cache-assisted modes distinct). Stop optional tuning
once the Goal holds or further data cannot change the decision.
