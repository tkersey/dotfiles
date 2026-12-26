# Tracing work and comparing alternatives

Start with a change someone actually had to make or a failure they had to
handle. Follow a request, command or workflow from the caller to its effects
and back. Look for the first decision that forces several people, services or
checks to agree. Trace one representative change through the proposed design
too. A diagram of the current components can hide an alternative that removes
the need for several of them at once.

Use the repository's own search, build graph, compiler, registration paths,
deployment definitions, tests and traces as applicable. Check how generated
files are made and who consumes them. An empty search can miss a runtime
registration, a dynamic config consumer, a separate repository, an external
client or an older deployment. Say what a source establishes and where its
coverage ends.

## What would change the choice?

| Recurring work | Construction worth trying | Evidence that could rule it out |
|---|---|---|
| Maintaining a shim or plugin seam with one active variant | Inline or direct dependency passing | An external contract, active rollout or runtime extension still exercises multiple variants |
| Keeping a mirror store or cache in sync with its authority | Derive on read or project only the required fields | Read latency, load ceiling or credential isolation requires the mirror |
| Carrying a heavy framework for one stateful flow | Split: keep a small state table or narrow interface and drop the wrapper | Cross-team persistence, timers, accessibility or ecosystem behavior is actually carried by the framework |
| Forwarding calls through a translation gateway | Call the owner directly or keep a thin compatibility adapter | External clients rely on schema, policy, ordering, auth or rate-limit enforcement there |
| Keeping several flags and database rows in sync | Represent valid alternatives directly or update in one transaction | An existing reader loses a supported state, a retry repeats an effect or cancellation stops finishing |
| Running overlapping CI, review or sign-off stages | Retire subsumed checks and handoff packets | The second stage is an independent oracle, runs against a different artifact or serves an external auditor |
| Enforcing eager sync or global coordination for rare reads | Relax to the contract's actual freshness or on-demand computation | A contractual consistency, audit or latency obligation actually requires the stronger guarantee |

These are alternatives to investigate, not automatic prescriptions. An existing
layer can already be the cheapest way to meet a requirement.

## Worked example · Retiring a dual-written config cache

An application writes tenant settings to PostgreSQL and mirrors every row into
Redis through a background sync worker. Because the two stores occasionally
drift, an hourly reconciliation job compares both and alerts on-call.

Tracing actual callers shows that 99% of reads come from an admin API that
already queries PostgreSQL on the same request—except repository search misses
an edge reverse proxy configured via deployment manifests to read two routing
keys directly from Redis without database credentials.

A naive full deletion breaks the edge proxy; keeping everything leaves the full
mirror and reconciliation tax intact. **Splitting** solves both: the admin API
reads PostgreSQL directly (confirming its read budget handles the load), while
the sync mechanism shrinks to projecting only the two routing keys (or moves to
an owned read endpoint), retiring the full-table mirror and reconciliation job.

Before cutting, check the **rolling-deploy window**: older admin pods still read
Redis while newer pods write only PostgreSQL. Stop reading Redis in the admin
API first, verify zero admin reads across a full rollout, and only then shrink
the writer. Verify that removing the admin Redis path does not regress p99
latency or database connection saturation.

## Account for the whole change

Compare the same use and the same change on each candidate. Which facts must be
authored independently? Which can be derived? Count required edits, lookups,
tool invocations, hidden lifecycle steps, deployment dependencies, runtime
resources (memory, allocations, latency, contention, blast radius) and time to
equivalent verification when those costs matter. Separate observed counts from
estimates, one-time transition costs from recurring duties, and local savings
from work another owner inherits.

For a protocol or schema, compare allowed and forbidden steps, outcomes,
effects, concurrent mixed-version behavior and remaining choices at the affected
states. A transition table can help. Compare against the accepted contract,
including old data and permitted clients. Use isolated replay when running both
paths would repeat a real effect. Establish how outstanding work finishes or
rolls back before retiring its owner. A reversible code change can still leave
irreversible data.
