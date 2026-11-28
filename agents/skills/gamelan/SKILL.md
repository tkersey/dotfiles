---
name: gamelan
description: "Construct and execute deterministic coordination programs around intelligent work. Use when asked to compose agents or skills, model event-driven coordination, simulate transducers, or persist and resume outstanding computational obligations. Cat Cafe is the delegated-work realization dependency; other skills are optional caller-supplied parameters."
---

# Gamelan

Gamelan gives the consuming agent a language of coordination, not another agent
loop. The agent supplies intelligence; the Gamelan kernel determines the
computational consequences of observations. Cat Cafe realizes delegated
intelligent work. Do not spawn agents or invoke models through a separate
provider SDK, and do not depend on any other skill. A skill named by a caller
or program is an opaque parameter, not a Gamelan dependency.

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

An operation is an event, claim, or resolve. The executable's JSON view is the
authority for readiness and recorded completion, not conversational memory.
Claim only a ready obligation, and commit that claim before requesting its
realization. Claim is reservation, not permission. Never execute a request
solely because the program emitted it.

## Realize intelligent work with Cat Cafe

For each claimed obligation, use the native skill loader to load the current
$cat-cafe skill (or /cat-cafe where appropriate). Follow its actual contract:
give it the exact objective, input, optional caller-selected skill, and the
run/obligation identity. Use its native execution and result retrieval abilities
liberally; do not substitute an invented CLI, another skill, or a second agent
runtime. Check host and user authority before dispatch. Load the current
contract before claiming when possible. If Cat Cafe is unavailable or cannot
realize the request, hold the obligation and explain the limitation; do not
report a fabricated result. No other existing skill is required.

Retain native execution references and results. Submit an exact correlated
resolve operation only for an established terminal outcome. A successful claim
does not establish dispatch; a dispatch does not establish success. If interrupted
after claiming, inspect and reconcile with Cat Cafe; never automatically spawn
a replacement. An indeterminate outcome stays claimed. An observed failure or
cancellation is a domain event, not success. See [protocol](references/model.md)
for examples.

The current script is a single-session, local coordination substrate. It
supports several concurrent outstanding intelligent work requests but does not
implement Gamelan's network runner, policy checks, automatic dispatch, arbitrary
external side effects, or self-modification. Do not use it to bypass an approval
or to claim exactly-once execution. Cat Cafe integration is agent-mediated until
its actual callable contract exists; simulation and local transitions do not
require Cat Cafe.

## Completion

A run is complete only when its declared Boolean completion slot is true and no
obligation remains outstanding. Quiescence without completion is not success.
State which obligations remain blocked or claimed and preserve the run for
resumption. Human or model judgment remains necessary for the truth of submitted
results and adequacy of the constructed program.
