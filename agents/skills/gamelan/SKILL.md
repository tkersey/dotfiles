---
name: gamelan
description: "Construct and execute deterministic coordination programs around intelligent work. Use when asked to compose agents or skills, model event-driven coordination, simulate transducers, or persist and resume outstanding computational obligations. CAT Cafe supplies empirical investigation operations; other skills are optional caller-supplied parameters."
---

# Gamelan

Gamelan gives the consuming agent a language of coordination, not another agent
loop. The agent supplies intelligence; the Gamelan kernel determines the
computational consequences of observations. CAT Cafe supplies empirical
operations (traces, evaluators, jobs, datasets, experiments and calibration),
not a general agent launcher. Use it liberally as a native source of evidence.
Use the consuming harness for reasoning and authorized native delegation, not
a separate provider SDK. Do not depend on any other skill. A skill named by a
caller or program is an opaque parameter, not a Gamelan dependency.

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
The script never installs anything itself.

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" --help
uv run --script "$skill_dir/scripts/gamelan_cli.py" validate program.json
uv run --script "$skill_dir/scripts/gamelan_cli.py" simulate program.json trace.json
uv run --script "$skill_dir/scripts/gamelan_cli.py" verify program.json trace.json expected.json
```

Validation establishes only the checks reported. It does not establish full
type soundness, resource bounds, or correctness of the intended coordination.
Supply positive and adverse traces; verify completion, failure, correlation,
and independence. Do not treat a successful simulation as authorization.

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

An operation is an event, claim, resolve, or CAT Cafe observation. The executable's JSON view is the
authority for readiness and recorded completion, not conversational memory.
Claim only a ready obligation, and commit that claim before requesting its
realization. Claim is reservation, not permission. Never execute a request
solely because the program emitted it.

## Realize effects

For reasoning requests, claim the occurrence before using the consuming
agent's reasoning or authorized native delegation facilities. Load a
caller-selected skill only when its use is authorized. Submit the actual
result and a nonempty execution reference with a correlated resolve operation.
Do not invent results or retry a claimed occurrence without reconciliation.

For empirical work, load the installed $cat-cafe skill through the host
mechanism and resolve its actual directory. Use its atomic operations rather
than writing HTTP calls or a second investigation engine. Discover the native
operation with its list/describe commands; bind CAT_CAFE_URL, CAT_CAFE_WORKSPACE,
and CAT_CAFE_PROJECT explicitly for remote calls. Do not invoke CAT Cafe's
Gamelan composition procedure recursively: this is already the coordinator.
Read [CAT Cafe integration](references/cat-cafe.md), including the runnable
local calibration construction.

Gamelan can execute a ready CAT Cafe operation directly:

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" cat-cafe run.sqlite \
  --revision 1 --id 1.0 --cat-cafe-dir "$cat_cafe_dir"
```

It commits the claim, invokes CAT Cafe's actual execute contract, and records
the correlated response without holding a database transaction across I/O.
Read/local operations do not require an effect grant; paid, persistent and
ongoing operations require an explicit per-invocation authorization file
matching the actual scope and effective arguments. Never derive authorization
from emitted requests or results. Use the host's permissions and approved
scope in addition to this interface. Do not invent a CAT Cafe path or bypass
a denied load.

A CAT Cafe response is an observation, not a verdict that the investigation
succeeded. Preserve pending jobs, coverage, unverified scores, failures, and
inconclusive results. An ambiguous effect remains claimed and is never
automatically retried. Reconcile using CAT Cafe's native read operations;
record only established observations. If the response cannot be committed,
retain the returned observation and submit it separately, not another effect.

The script is a single-session local substrate, not Gamelan's full network
runner, a general external-effect executor, an authorization system, or a
self-modifying runtime. Simulation does not require CAT Cafe or credentials.
Do not claim exactly-once execution or bypass authorization.

## Completion

A run is complete only when its declared Boolean completion slot is true and no
obligation remains outstanding. Quiescence without completion is not success.
State which obligations remain blocked or claimed and preserve the run for
resumption. Human or model judgment remains necessary for the truth of submitted
results and adequacy of the constructed program.
