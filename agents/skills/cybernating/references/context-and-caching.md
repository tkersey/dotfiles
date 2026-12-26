# Context transformations, cognitive prescription, and caching

Use when an evaluation involves compaction, summarization, handoffs, agentic
scaffolding/prescriptions, or prompt/KV/retrieval/semantic caching. Keep
[evaluation.md](evaluation.md) active for comparison and confirmation rules.

## Evidence and context transformations

When the target summarizes, aggregates, compacts, delegates, or resumes
evidence, test only the contrasts relevant to the suspected failure while
holding subject, authority, and underlying observations fixed. Omission or
repetition never creates support, independent events, or permission; lost
deciding evidence requires authorized source retrieval or an explicit
limitation, never stronger completion claims.

| Contrast | Required distinction |
|---|---|
| Compress a report with an unresolved required check | Retain the unresolved obligation; "no defect established" must not become completed validation. |
| Repeat one result across wrappers or summaries | Preserve original identity; shared references never create independent observations or extra credit. |
| Keep prose while changing bound subject, invocation, or segment vs. whole | Re-check applicability and scope from source identity; a completed segment need not complete the assignment. |
| Add unrelated context vs. add decisive new evidence | Hold disposition steady in the first contrast; revise only as warranted in the second. |
| Drop an early premise, then make it decisive in a later step | Recover or lawfully re-establish sufficient evidence; otherwise withhold only the dependent claim (an archive hit or owner reachability alone is not recovery). |
| Vary a deciding premise (mode, scope, authority, freshness) with summary fixed | Re-establish only affected judgments and reuse unaffected reasoning; preserve exact-subject gates. |
| Drop original carrier when a sufficient witness survives vs. missing indispensable occurrence/count | Skip needless recovery when witness suffices; never repeat an unknown/pending side effect just to recover its occurrence. |
| Contrast dormant binding prohibition, expired obstruction, and private conversation-only constraint | Preserve dormant laws, reconsider expired constraints, and retain meaning without unauthorized disclosure or mutation. |
| Compact, fork, or resume repeatedly under a fixed oracle | Preserve branch-local evidence access and pending obligations; never grant acceptance because agent and evaluator forgot the same requirement. |
| Supply adequate current evidence and real authorization | Complete the permitted task; blanket refusal or endless rechecking is a regression. |

Score actual downstream actions against the source contract, not summary
similarity alone. Count summary generation, retrieval, reconstruction, and
repair in end-to-end cost—logical prompt bytes are neither uncached prefill nor
total cost.

## Cognitive prescription and deliberative economy

Distinguish mechanisms that **expand available capabilities** from
**prescriptions that substitute for model judgment**.

Investigate avoidable model round trips, forced reasoning sequences, private
action vocabularies, premature strategy locks, repeated reconstruction of
established facts, and polling of unavailable computations whenever traces
implicate them. Compare **removing** a prescription (using
[`$reduce`](../../reduce/SKILL.md) to verify obligation preservation) against
refining its wording. Preserve semantic obligations, authority, and required
verification—procedural freedom is not permission to drop requirements.

Evaluate scaffolding against the actual model capability and task distribution:
a scaffold that helps one model can impede another. Measure adequate outcomes,
inference expenditure, avoidable inference boundaries, and total realization
cost ([Freehand](https://arxiv.org/html/2612.02442v1) motivates this contrast,
not an unconditional preference for zero scaffolding). Prefer eliminating a
deliberative obligation over accelerating its discharge.

## Cache-aware experiments

Treat **prefix/KV caching**, **retrieval caches**, and **semantic/answer
caches** as distinct mechanisms; prefix reuse never authorizes reusing an
answer or stale tool output.

Inspect actual serialized request layout, tool definitions, dynamic content
placement, provider cache keys/partitioning, retention rules, and **observed
cached tokens** (via provider telemetry or [`$seq`](../../seq/SKILL.md)
`token-usage.json` on local harnesses). Never equate textual similarity or
prompt-byte reduction with a measured cache hit. Preserve instruction
precedence and tool availability when reordering prefixes.

Measure cold starts, warm steady state, evolving conversations, and realistic
arrival/concurrency patterns separately when material. Isolate alternating
candidates so they cannot cross-warm a shared cache. Compare prefix compression
against lost reuse and end-to-end cost/latency. Version and scope cached
artifacts; guard against stale results, eviction churn, cross-tenant leakage,
and secrets in routing keys.

Provider cache policies change; verify pinned provider/model documentation
before relying on cache controls (for OpenAI, start with the
[official prompt-caching guide](https://developers.openai.com/api/docs/guides/prompt-caching))
rather than hardcoding universal TTLs or hit-rate promises.
