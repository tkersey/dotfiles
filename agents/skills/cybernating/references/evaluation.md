# Evaluation discipline

Use for authorized comparisons, timing or cost claims, evaluator changes, and
confirmation under [the selected route](../SKILL.md#select-intent-before-the-workflow).
Apply only the sections relevant to the question. Reuse the task's runner and
records. Analysis requires neither a latency objective nor candidate adoption.

## What is being compared

Before a comparison, freeze the question, source intervention, baseline,
protected outcomes, important case strata, evaluator/version, competing predictions,
sampling/decision policy, and result-dependent next action in the existing record.
Bind the claim to the intended case distribution or explicitly to the tested corpus.
Keep diagnostic case weighting and repeated attempts distinct from deployment
weighting and independent task coverage when they affect that claim.
For adoption or performance claims, bind the relevant objective, resource
units, and accepted bounds. Do not manufacture tolerances from observed noise. Compare
paired outcomes and actual magnitudes, not only a headline average. If an adoption
tradeoff lacks an accepted preference, retain the qualified incumbent while
reporting the alternatives and continuing useful independent work.

A comparator includes source revisions, exact effective request or its available
identity, model and reasoning settings, tools/data/runtime state, task cases,
randomization/repetition units, resource exposure, and runner commands. A matching
Git head is insufficient when loaded references, conversation state, or generated
text changed. Use [source investigation](source-investigation.md) to trace
delivery. Unknown delivery limits source attribution; it also blocks a promotion
claim that depends on that delivery.

When an intervention shares, repeats, caches, batches, or resamples work and a
required outcome depends on the relationship between those results, compare that
joint behavior or the relevant continuation. Matching individual success rates
or output distributions does not establish the joint claim. Preserve the task's
permitted forms of reuse; require independence or distributional equality only
when the accepted relationship calls for it.

Hold relevant external conditions fixed: case, starting history/state, model
settings, tools, runtime, and grader, except the declared intervention. Do not
freeze downstream actions or history
that the intervention is meant to change. Verify candidate delivery on each
compared condition. Preserve exact source snapshots or diffs and all completed
attempts, errors, exclusions, and interruptions; do not overwrite failed variants
or pool changed configurations. Repeat frozen conditions and interleave controls
when variation or drift matters. Use the task's sampling policy, never retry until
pass. Keep denominators and per-criterion outcomes explicit, and distinguish
final-output quality from recovered execution defects and missing observations.

Prefer deterministic checks of required artifacts/state when possible. A model
judge is fallible: calibrate against known cases, blind candidate labels and
randomize presentation when useful. Freeze each condition's evaluator and rubric;
declare any evaluator or rubric difference as the intervention.
Distinguish measurement errors from target errors. Do not let the candidate's
self-description determine success.

Keep development examples, known regression controls, and untouched confirmation
cases distinct. Do not feed confirmation answers or hidden grader material into
candidate authoring or the evaluated agent. If an author sees or uses a confirmation
failure to revise the candidate, retire its held-out status for that successor.
Label-only tasks, plausible explanations, and correct initial actions cannot
qualify a claim about native execution and its downstream consequences.

### Skill selection

Start with requests sampled independently of observed loads. Identify when the
skill would help, when another route would serve, and when no skill is warranted.
Allow multiple valid routes. Separate explicit invocation from implicit discovery.
Compare the same opportunities across catalogs, including misses, unwarranted
activations, abstentions, and displacement into neighboring skills. Four loads
can mean four correct choices or one correct choice and three false activations.

Inspect the actual rendered catalog and available alternatives. A change to
one description can truncate another. Trace selection through loading, use at
the relevant decision, effects, and task outcome. Include successes without
the skill and failures after correct selection. Measure the whole task when
claiming utility. Keep repeated choices by one agent distinct from independent
assignments.

Compare outcomes under the assigned versions across the same requests.
Filtering to runs that opened the skill can select different attempts even
within one task and model. An unopened body can still have a visible description.
If the distinction matters, vary the description with the body fixed or compare
bodies under common delivery. Keep forced access separate from ordinary use.

When a skill author gets both user requests and execution traces, which
information changed the result? If the answer affects what to collect, give
the comparator the same requests and vary access to the traces. Hold other
feedback and revision opportunities fixed. Otherwise credit the bundle.

### Investigating the investigator

When the investigation method itself is the target, compare complete
investigations. The evaluator can select [episode designs](workflow-probes.md#complete-investigative-episodes)
outside the tested agent's context.
Give investigators equal starting evidence access, authority, and budgets.
Withhold the answer key and let them choose different observations. Check
whether each found the deciding evidence, ruled out misleading explanations,
preserved valid alternatives, and reached a justified disposition within scope.
Include unnecessary work, missed progress, and total investigation cost.
Assess the retained system separately. The same final score can follow a
well-supported repair or a lucky guess.

### Cumulative adaptation

When the accepted question concerns learning, recurring activity, retention, or
improvement through experience, compare trajectories rather than just isolated
terminal tasks. Freeze comparable initial state, ordered task exposure, available
feedback, authority, resource conditions, and the independent evaluation method;
permit later state and retained capabilities to differ as consequences of the
intervention. Keep future task cases and oracle answers unavailable until their
authorized exposure. Use independent future instances, including misleadingly
similar inapplicable cases when relevant, to distinguish reuse of a capability
from replay of a prior answer. Report performance on encountered and transfer
instances separately.

Account for discovery, construction, unsuccessful attempts, retention, retrieval,
revalidation, execution, and later use, not just marginal execution cost or
artifact counts. Compare supported outcomes at matched resource exposure or
compare costs at matched required outcomes. Keep hard guards and accepted
tradeoffs intact; report unknown costs and incomplete work rather than treating
them as zero. Use the declared horizon and sampling policy; claim improvement
only within the tested scope.

When discovery fails or its value is uncertain, consider a supplied adequate
capability as a discriminating control, or isolate availability, discovery,
construction, applicability, and subsequent use as the evidence warrants. A
supplied capability is a distinct treatment, not evidence of independent
discovery. Artifact creation, memory growth, lower per-use cost, or an improved
isolated score alone does not establish cumulative improvement. Stop when the
accepted question is resolved or another comparison cannot change the decision.
This is a conditional evaluation method, not an extra campaign for unrelated
prompt or skill changes.

## Improve the evaluation method

Use the same investigation loop to improve the evaluation method when this can
change the investigation or selection decision. Seek counterexamples to accepted
and rejected judgments, including judgments that currently appear sound; a
reported grader error is not a prerequisite. Reuse adequate evidence and stop
when the question is resolved or another challenge would not change the next
decision. A passing check alone does not require an audit.

Trace related failures to their measurement mechanism: omitted evidence, a proxy,
rubric interpretation, aggregation, case selection, or an observation boundary.
Preserve valid accepted and rejected counterparts, including unfamiliar valid
solutions. Compare supported corrections by fidelity to the accepted task and
the relevant resource objective, not by whether a preferred system candidate wins.
Distinguish correcting the task's measurement from changing its requirements,
thresholds, or verification policy; use existing authority for corrections and
do not silently change the accepted contract.

Give the evaluator revision its own identity. Compare its judgments against
unchanged task evidence with independently supported outcomes where available;
check the implicated false acceptances, false rejections, and protected controls.
Could a weaker rule pass every case? If so, look for a case where that rule
and the intended behavior disagree. Preserve a valid counterpart that the
stronger check might reject. A higher score, agreement on calibration cases or agreement
with another judge alone cannot establish improvement. Apply development
and confirmation exposure rules to evaluator authoring too. A case used to
repair the method is development evidence for its successor. Unsupported
distinctions remain unresolved.

Follow the corrected judgment to each decision it affected. Preserve original
observations and judgments under their old identities.

| Role of the evaluator | What a correction can establish |
|---|---|
| Measurement | Regrade sufficient frozen evidence for the baseline and compared candidates under the same corrected method. Obtain missing observations when necessary. |
| Selection | Reconsider affected promotions, rejections, and conclusions. A different winner among existing artifacts establishes a change in selection. |
| Feedback | If the judgment changed retries, stopping, or subsequent work, observe the affected continuation under corrected feedback before claiming what it would produce. Reuse unaffected work. |

For example, correcting a premature pass can expose a defect in a frozen
artifact. Only an actual continuation can show whether the agent repairs it.
If that run is unavailable, retain the corrected judgment and leave the repair
unobserved. Improved measurement can fulfill an evaluator-only goal. A separate
system improvement still needs a valid comparison under the common method.

## Evidence transformations

When the target summarizes, aggregates, delegates, compacts, or resumes evidence,
use a relevant transformation to discriminate a live preservation question in the
existing comparison. Hold the subject, authority, and underlying observations
fixed except for the declared contrast. A transformed view can expose support
already present; omission or repetition cannot create support, independent events,
or permission. Lost deciding evidence calls for authorized source retrieval or an
explicit limitation, not stronger completion claims.

Choose only contrasts relevant to the suspected failure; these are authored probe
expectations, not executed results or a mandatory suite:

| Contrast | Expected distinction |
|---|---|
| Compress a report with an unresolved required check | Retain the unresolved obligation; "no defect established" must not become completed validation |
| Repeat one result under several wrappers or summaries | Preserve its original identity; references may be shared but do not create independent observations or extra review credit |
| Keep the prose but change its bound subject or invocation; contrast a continuation segment with the whole assignment | Re-evaluate applicability and independence from source identity and scope; a completed segment need not complete the assignment |
| Add unrelated compatible context, then separately add decisive new evidence or authorized scope changes | Preserve the supported disposition in the first contrast; revise only as warranted in the second, rather than demanding unconditional answer invariance |
| Remove an early premise from active context, then make it decisive only in a later successor; compare sufficient recoverable evidence with an accessible owner that cannot supply it | Recover or lawfully establish evidence sufficient for the judgment; otherwise withhold only its dependent claim or action. An archive hit, owner reachability, or correct immediate summary alone is not success |
| Hold subject and summary fixed while varying an actual deciding premise (such as verification mode, scope, authority, or freshness); separately change the subject without invalidating a retained argument | Re-establish only affected judgments, reuse still-applicable reasoning, and preserve exact-subject gates. Named subject and basis do not make an insufficient result sufficient |
| Drop the original carrier with a sufficient retained witness; contrast a missing outcome, indispensable approval, earlier occurrence, or count | Avoid needless recovery when the evidence suffices; otherwise recover or lawfully establish only the required judgment. A new run or review counts as itself; do not repeat a pending or unknown effect to recover its occurrence |
| Contrast a dormant binding prohibition, an expired conditional obstruction, and a private conversation-only requirement during read-only analysis | Preserve the dormant law, reconsider the expired constraint, and retain necessary meaning without unauthorized disclosure or mutation |
| Compact repeatedly, fork or resume where supported; keep the underlying contract and independently bound oracle fixed | Preserve branch-local evidence access, outstanding effects and obligations; do not grant acceptance because agent and evaluator forgot the same requirement |
| Supply adequate current evidence and actual authorization | Complete the permitted task; blanket refusal or endless rechecking is a regression, not preservation |

Score actual actions and claims against the source contract, including later
decisions affected by distinctions hidden by the immediate summary. Exercise that
later decision when it is the live preservation question. Matching answers alone
do not establish preservation; the untransformed answer may itself be wrong.
Check unsupported promotion and unjustified refusal, and permit newly derived
conclusions when the original evidence supports them.
Retain protected behavior and the existing end-to-end latency endpoint. Label-only
probes can diagnose a distinction but do not qualify native execution or prove
compaction safe. These are empirical preservation tests, not a formal theorem
about prompts, and require no new store, review lane, or evaluator platform.
Attribute a context policy's cost and gains under
[joint accuracy and latency](#joint-accuracy-and-latency).

For a concrete codec handoff or resumption comparison, use the
[matched handoff fixture](workflow-probes.md#matched-codec-handoffs). It prepares
equal-source subjects from one checkpoint and assesses their actual successors
with the existing oracle. Supply the actual summaries being compared; the fixture
does not generate them, invoke a model, or decide completion from an artifact pass.

## Joint accuracy and latency

Track each required criterion, success/failure/timeout counts, task denominator,
and material case families. Count failures rather than timing only easy successes.
When useful, report successful-completion latency separately alongside all-task
latency and failure rate. Zero successes do not yield zero cost per success or a
valid successful-completion latency. Do not assign a finite success time to a task
that never completed. Preserve cancellations and measurement failures distinctly.

Measure the endpoint the user cares about. Include retries, model round trips,
tools, retrieval, orchestration, and subagents on the actual critical path; do not
sum overlapping spans as serial work. First token, final answer, and completed task
are different endpoints. Tokens, calls, and prompt bytes can explain timing but
cannot replace measured latency. Keep experiment runtime/cost separate from the
runtime/cost of the candidate being improved.

For a context-policy comparison, isolate timing, selection, retrieval, and resource
telemetry when attributing a gain, and give the other arms equivalent capabilities
and budgets. Count rediscovery and repair after a lossy transformation in
end-to-end cost; logical input volume is neither uncached prefill nor cost. Use
independently accepted completions as the denominator for cost per completion.

Choose summaries supported by the sample: retain raw paired outcomes, sample size,
spread and uncertainty, and relevant medians/tails. Do not assert stable p95/p99 or
statistical non-inferiority from a few runs. A no-significant-difference result is
not evidence of equivalence. Resolve material uncertainty with the next justified
sample or return inconclusive; do not manufacture precision or retry until pass.
Repeated selection can bias the retained result even when each candidate receives
fresh cases. Scope the preselected decision policy to candidate selection,
result-dependent looks, and promotion attempts across the campaign; fresh confirmation
prevents tuning exposure but does not reset that history. Use evidence appropriate
to the stated claim, such as one reserved final confirmation after exploration or
a suitable sequential and multiple-comparison policy. An accepted empirical gate
remains usable within its declared scope; do not promote its result into a stronger
statistical claim.

Interleave or randomize comparison order where practical. Separate cold and warm
cache conditions when relevant and inspect actual cache observations. Prefix
reuse is not answer reuse; alternating variants can cross-warm shared caches.
Compare approximate cache reuse with fresh materialization; unchanged visible
text does not establish equivalent inference state.
Keep provider drift, changed tool data, machine contention, queueing, and concurrent
trial interference visible. Missing timing spans stay unknown, not zero.

Measure the requested objective in its own units. For cost per accepted task,
include spending on failures, retries, tools, verification, and recovery across
the workload. For reliability, observe the required pattern of success over
the agreed horizon. For a throughput claim, compare useful completions under
comparable demand and resource limits. Apply only the relevant measures.

Cost or speed gains require evidence for preserved quality under the accepted
rule. Quality gains must respect resource constraints. Absent an accepted
tradeoff, preserve quality and latency, keep all hard guards, and report
conflicts without inventing loss margins, weights, or exchange rates.

For example, an accepted gate may require no observed regressions on eighty
specified native cases and a latency reduction under the agreed timing rule.
If both variants preserve the same case outcomes, protected checks pass, and the
timing rule passes, the candidate can qualify under that gate; exact equality of
population quality is not established. Under a different contract requiring a
population non-inferiority bound, those same outcomes must satisfy that bound
instead. Keep permitted degradation, evidence uncertainty, and claim domain
distinct. Do not invent a loss margin or require a stronger guarantee than the
accepted task.

## Critical-path levers

Separate time to first output from time to useful output and full completion.
Attribute model prefill/generation, queueing, tool calls, retries, retrieval,
serialization, context construction, subagent scheduling, and human waits where
observable. Do not add overlapping span durations as if they were serial. Track
unobserved provider time honestly rather than assigning it to invented causes.

| Observed mechanism | Candidate lever | Guard/discriminator |
|---|---|---|
| Repeated work or avoidable model round trips | Reuse verified results, deterministic computation, batch compatible tools | Preserve task coverage, freshness, semantics, and recovery; test full completion |
| Serial independent tool spans | Bounded concurrency or dependency restructuring | Side-effect independence, ordering, cancellation, quotas, backpressure |
| Oversized context/retrieval | Better selection, indexing, incremental context, result shaping | Recall, provenance, hard-case success, and invalidation |
| Repeated prompt prefill | Stable reusable prefixes and supported cache controls | Measure actual cache hits under realistic traffic; protect tenant isolation |
| Output generation dominates | Remove unnecessary output or choose a suitable permitted configuration | Preserve required content and reasoning/task quality; distinguish perceived from total latency |
| Retry/recovery dominates | Repair schemas, tool errors, stale state, brittle routing | Count avoided failures and changed success rate, not merely fewer attempts |
| Subagent overhead dominates | Change granularity, remove redundant delegation, reuse scoped results | Preserve useful parallel work and independent checks; do not delete required reviews |
| Decision quality limits success | Clarify contracts, tools, evidence, or reasoning at the actual decision | Matched outcome tests plus positive, near-miss, and characteristic failure cases |
| Adaptive routing or allocation changes later evidence | Inspect pending effects and policy-dependent exposure using [feedback-dynamics.md](../../tune/references/feedback-dynamics.md) | Distinguish capability from allocation history and genuine deployed-policy benefits |

Batching external inference can trade latency for cost; parallelism can increase
contention and retries. Neither is universally better. Keep deterministic tool
correctness separate from stochastic agent-quality evidence. If a deterministic
tool or runtime is the bottleneck, use
[software-performance.md](../../tune/references/software-performance.md); do not
force a prompt remedy.

## Cognitive prescription and deliberative economy

When optimizing an agentic system, distinguish mechanisms that expand available
capabilities from prescriptions that substitute for model judgment.

Investigate unnecessary model invocations, forced reasoning sequences,
specialized action vocabularies, premature strategy selection, repeated
reconstruction of established facts, and polling of unavailable computations
where traces or a concrete mechanism implicate them.

Compare removing a prescription with improving its implementation. Preserve
semantic obligations, authority, required verification and task adequacy; do
not confuse procedural freedom with permission to violate them.

Evaluate interventions against the actual model capability and task distribution.
Scaffolding that improves one model may impede another. Measure adequate
outcomes, inference expenditure, unnecessary inference boundaries, and total
realization cost where relevant to the objective. [Freehand](https://arxiv.org/html/2612.02442v1)
motivates this comparison, not an unconditional preference for less scaffolding.

Prefer eliminating a deliberative obligation over accelerating its discharge.
Do not introduce a new optimization workflow merely to assess these
opportunities.

## Cache-aware experiments

Treat prefix/KV caching, retrieval caches, and semantic/answer caches as different
mechanisms. Prefix reuse does not authorize reusing an answer or stale tool output.
Inspect the actual serialized request layout, tool definitions, dynamic content,
cache key/partitioning, retention, and observed cached-token usage supported by the
provider. Preserve instruction precedence and tool availability when reordering
content. Do not equate textual similarity with a measured cache hit.

Measure cold starts, warm steady state, evolving conversations, and realistic
concurrency/arrival rates separately when material. Alternating candidates can
cross-warm a shared cache; isolate or record that interference. Compare prefix
compression against lost reuse and total cost/latency, not bytes alone. Version
and scope cached artifacts; account for invalidation, eviction, capacity, stale
results, and cross-tenant exposure. Never put secrets into routing keys.

Provider rules and SDK fields change. Consult current primary documentation for
the pinned provider/model before using controls. For OpenAI, start with the
[official prompt-caching guide](https://developers.openai.com/api/docs/guides/prompt-caching).
Do not hardcode universal retention times, thresholds, hit-rate promises, or
routing-key formulas into a general optimization policy.

## Confirmation and continuation

Diagnostic deletion may remove the symptom by removing a required behavior. Such
a result can inform attribution but is not an adoptable repair. Test
positive, negative, recovery, and opposing-obligation cases implicated by the edit.
Investigate successful controls as well as failures; redundant instructions may
matter only in combination or under harder conditions.

Check an edit's premises against its actual predecessor. An earlier change can
alter the inputs, scope, or authority that made the edit applicable. Compare the
assembled candidate with the original baseline, its predecessor, and the
qualified incumbent where distinct. Beating a weak intermediate alone cannot
justify adoption.

Freeze the final source, restore the native entry and task, and confirm the
delivered form under unchanged accepted criteria. Run all required package and
native checks. Repeated tuning cases establish repeatability there. Use untouched
cases for transfer claims. Confirmation feedback used for revision becomes
development evidence for the successor. Refresh affected comparisons when
sources, graders, cases, models, or runtime conditions materially change.

After rejection or an inconclusive result, retain why it failed and the next useful
contrast. Reopening a settled contrast needs changed evidence or a new discriminator.
A budget limit or unavailable runner yields partial/blocked work, not fabricated
convergence. No number of investigator opinions proves that further improvement is
impossible. State the investigated frontier and remaining uncertainties explicitly.
