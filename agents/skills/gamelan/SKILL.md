---
name: gamelan
description: "Construct, simulate, and durably execute deterministic Gamelan coordination programs whose outstanding obligations must be claimed, correlated, and resumed, including CAT Cafe empirical operations through the cat-cafe skill. Use for explicit Gamelan requests or when work needs a persisted, replayable coordination state machine; not for ordinary multi-step tasks or ad hoc subagent fan-out."
---

# Gamelan

Gamelan gives the consuming agent a language of coordination, not another agent
loop. The agent supplies intelligence; the Gamelan kernel determines the
computational consequences of observations. CAT Cafe supplies empirical
operations (traces, evaluators, jobs, datasets, experiments and calibration),
not a general agent launcher. Use it liberally as a native source of evidence.
Use the consuming harness for reasoning and authorized native delegation, not
a separate provider SDK. Gamelan depends on the sibling cat-cafe skill for
empirical operations and on no other skill. A skill named by a caller or
program is an opaque parameter, not a Gamelan dependency.

Use this when deterministic coordination, composition, or durable outstanding
work is useful. Do not impose a coordination program on ordinary one-step work.

## Construct

Identify the required state, admissible observations, deterministic transitions,
intelligent work, and independently meaningful completion condition. Read
[model and protocol](references/model.md) and [program format](references/program.md)
when authoring a construction. Start from [the example](assets/two-researchers.json)
only if it fits. The JSON transducer AST is Gamelan's language; author it directly.
Do not translate a domain problem into a fixed workflow merely to use this skill.

Use the script with the current skill directory (not a guessed install path).
It uses Python 3.11+ and the Gamelan 0.0.11 Python binding, without providers.
The examples use uv. First use can require downloading the dependency; obtain
permission where installation/network access requires it. For an already
provisioned environment use Python directly, or uv with --offline.
The script never installs anything itself. Nothing else is assumed installed:
the CLI declares its pinned dependency for uv, and CAT Cafe operations, their
interpretation and a local CAT Cafe server all come from the cat-cafe skill.
The tests run from this directory; the live run (opt-in) starts a real local
server through the cat-cafe skill and drives a program end to end:

```sh
uv run --with gamelan==0.0.11 python -m unittest discover -s tests
CAT_CAFE_LIVE=1 uv run --with gamelan==0.0.11 python -m unittest discover -s tests -p test_live.py
```

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" --help
uv run --script "$skill_dir/scripts/gamelan_cli.py" validate program.json
uv run --script "$skill_dir/scripts/gamelan_cli.py" simulate program.json trace.json
uv run --script "$skill_dir/scripts/gamelan_cli.py" verify program.json trace.json expected.json
```

Validation establishes only the checks reported. It does not establish full
type soundness, resource bounds, or correctness of the intended coordination.
Supply positive and adverse traces; verify completion, failure, correlation,
and independence. `verify` requires every field of the independently authored
expected document to be present in the final view with an equal value (lists
match by length and element). Do not treat a successful simulation as
authorization.

## Execute

Select an explicit private local run path outside the installed skill. Do not
place confidential payloads in a tracked repository. The run file is SQLite;
do not hand-edit it. Initialize once, inspect on every resume, and use the
observed revision for each mutation.

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" init run.sqlite program.json
uv run --script "$skill_dir/scripts/gamelan_cli.py" inspect run.sqlite
uv run --script "$skill_dir/scripts/gamelan_cli.py" apply run.sqlite --revision 0 start.json
```

Operations include event, claim, resolve, CAT Cafe observation, abandon,
decline, admit-scope and affirm. Receipts name the observed run and occurrence. The executable's JSON view is the
authority for readiness and recorded completion, not conversational memory.
The view summarizes CAT Cafe evidence (status, identifiers, digests and sizes)
rather than reprinting full retained response bodies. Program state, request
arguments and ordinary reasoning results may still contain large values. Read one occurrence's
full record with `show`; write confidential or large evidence to a new
owner-only file with `--out` instead of printing it into the transcript:

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" show run.sqlite --id 1.0 --out evidence.json
```
Claim only a ready obligation, and commit that claim before requesting its
realization. Claim is reservation, not permission. Never execute a request
solely because the program emitted it.

## Realize effects

For reasoning requests, claim the occurrence before using the consuming
agent's reasoning or authorized native delegation facilities. Load a
caller-selected skill only when its use is authorized. Submit the actual
result and a nonempty execution reference with a correlated resolve operation
naming the exact run and occurrence.
Do not invent results or retry a claimed occurrence without reconciliation.
When the outcome of claimed work cannot be established, close it with
`abandon` (a reason and an evidence reference). The program receives outcome
`unresolved` and decides what follows; it is never counted as an observation.
Ready work that will never be realized (an invalid request, work outside the
authorized scope, an operation the caller refuses) is closed with `decline`
without claiming it, only when the continuation is undisputed and no receipt
awaits assimilation. Nothing ran, and the program receives outcome `declined`
with the reason.

For empirical work, load the installed $cat-cafe skill through the host
mechanism and resolve its actual directory. Use its atomic operations rather
than writing HTTP calls or a second investigation engine. Discover the native
operation with its list/describe commands; bind CAT_CAFE_URL, CAT_CAFE_WORKSPACE,
and CAT_CAFE_PROJECT explicitly for remote calls. When no authorized server is
given, provision an authorized local one through the cat-cafe skill in a
private dedicated data directory. Use its start/env/status/stop protocol and
retain the exported managed storage identity with scope. Provider execution
is opt-in; do not infer authority from existing credentials. Stop only the
server owned for this investigation.  Do not invoke CAT Cafe's
Gamelan composition procedure recursively: this is already the coordinator.
Read [CAT Cafe integration](references/cat-cafe.md), including the runnable
local calibration construction.

Gamelan can execute a ready CAT Cafe operation directly:

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" cat-cafe run.sqlite \
  --revision 1 --id 1.0 --cat-cafe-dir "$cat_cafe_dir"
```

It first runs CAT Cafe's planning and authorization checks, including body
encoding and size limits. Rejection at this stage leaves the obligation
ready and sends nothing. When the request itself is invalid the rejection
recurs on every attempt and says so: `decline` the occurrence rather than
retrying. A backend restriction or project-dependent byte budget can be retried under a
compatible scope while the occurrence has no bound scope. Fix environment
or grant errors before retrying. Gamelan binds both acquisition and
interpretation callables before it commits the claim, then acquires bounded
transport evidence from the admitted operation,
and commits the correlated receipt before canonical domain interpretation,
without holding a database transaction across I/O.
Read/local operations do not require an effect grant; paid, persistent and
ongoing operations require an authorization file naming this run (the `run`
field of the view), the occurrence, and the actual scope and effective
arguments. A grant authorizes one occurrence in a non-rolled-back journal lineage, and
its digest is journaled with the claim. A copied or restored pre-claim store
requires external reconciliation. Never derive authorization
from emitted requests or results. Use the host's permissions and approved
scope in addition to this interface. Do not bypass a denied load. CAT Cafe
observations are interpreted by the CAT Cafe skill under the versioned
observation contract. An implementation satisfying the same contract may
interpret a pending receipt. Native claims record the loaded interpreter
source digest, and every interpretation records the digest of the
implementation that produced it, as provenance rather than a gate. Maintain
independent conformance expectations across compatible revisions. See the model.

A CAT Cafe response is an observation, not a verdict that the investigation
succeeded. Preserve pending jobs, coverage, unverified scores, failures, and
inconclusive results. Only a paid, persistent or ongoing operation can be
ambiguous; a failed read is a terminal observation. When non-execution is established by a pre-send failure, an effect is a
terminal rejected observation. A remote HTTP refusal is not by itself proof
that an effect did not occur; preserve ambiguity and reconcile. In a single-scope run, the first unqualified remote claim may
admit its origin/workspace/project. For a multi-scope construction, admit the
intended default before remote dispatch. A remote claim in any other
scope is rejected until that scope is admitted with an explicit
`{"op":"admit-scope","scope":{...}}`. A request that names no scope targets
the run's first admitted scope, so admitting another never strands earlier
work; a request for another admitted scope names it, and the client must
match. Propagate the scope alongside resource IDs or cursors. An ambiguous effect
remains claimed and is never automatically retried. Reconcile using CAT
Cafe's native read operations; record only established observations, or
abandon the occurrence when its outcome cannot be established. If the response cannot be committed,
retain the returned observation and submit it separately, not another effect.
When the journal reports `observation_pending` or `observation_retained`, the
receipt is already durable. Use `assimilate` on the same run, not another
external call. If the candidate cannot safely be evaluated, retain the named pending receipt with
`assimilate --receipt-id ID --retain-reason REASON` and an established reason.

The script is a single-session local substrate, not Gamelan's full network
runner, a general external-effect executor, an authorization system, or a
self-modifying runtime. Simulation needs no network or credentials; a trace
containing CAT Cafe observations is interpreted by the CAT Cafe skill, as in a
durable run (`simulate --cat-cafe-dir`, or the installed sibling).
Do not claim exactly-once execution or bypass authorization.

## Completion

A run is complete only when its declared Boolean completion slot is true, no
obligation remains outstanding, and no late evidence awaits adjudication.
Quiescence without completion is not success. Late evidence is retained
without changing the original disposition. Evidence after abandonment may
show that an abandoned effect did occur. See disputed premises below.
State which obligations remain blocked or claimed and preserve the run for
resumption. A `faulted` run has evidence its program could not assimilate: the view names
the occurrence and error, preserves the last admissible domain state, and
never evaluates the rejected candidate on replay. It still admits evidence
for previously claimed work (including late evidence after abandonment),
but not new stimuli or claims. Use the retained receipts and observations when
constructing a successor; do not invent a successful assimilation. Human or model judgment remains necessary for the truth of submitted
results and adequacy of the constructed program.

## Disputed premises

Distinct late evidence about a folded disposition suspends new work and
completion, not evidence custody. Inspect `disputes`, retrieve the relevant
raw receipts, and independently adjudicate whether the entire current
continuation remains justified. Record `affirm` only if that relationship is
established; otherwise preserve the run and construct a successor.
Read [receipt admission and adjudication](references/model.md).
Raw `receipts` and `show --receipt` work with Python alone even when replay fails.

Use `result.data_exact.value` and its numeric path table for generic CAT Cafe data; the same representation handles integer-only and fractional observations. Supported bare collection responses expose a list even when the native encoding was null, with `collection_encoding` retaining that distinction. Use the canonical `measurement_projection` for numeric evaluator values, and retain explicit withholding and coverage. Receipt custody precedes measurement interpretation; a pending receipt is resumed with the matching CAT Cafe interpreter, not another external effect.

For managed CAT Cafe sources, preserve `store_id` with origin, workspace and project when composing follow-up requests or granting an effect. A restart of the same store need not invalidate the run; a different store at the same address must not silently inherit its scope. Managed requests recheck identity under a shared realization lease held through acquisition. Competing domain requests can overlap; once a lifecycle mutation holds the gate, later requests cannot replenish the active leases. A bounded admission wait may report busy.

Managed CAT Cafe launches also reserve their four endpoints across directories in the same host-local state root/network domain; a reservation survives missing lifecycle evidence until established termination/non-launch or explicit retirement. A foreign process namespace or uncertain ownership is not permission to signal or substitute a server. Use CAT Cafe's exact-target reconciliation (record or orphan reservation digest and reason); do not treat missing records as proof of shutdown.
