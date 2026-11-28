# Gamelan integration

CAT Cafe is a domain skill, not a coordinator. Use the Gamelan skill for transducer construction, simulation, durable claims and journals, fan-out/fan-in, branching and replay. Within that skill, emit CAT Cafe requests from a transducer and execute them with its `cat-cafe` command, as described in its CAT Cafe reference; it plans and authorizes before claiming, journals each observation, and never retries. Use its documentation and pinned version as the authority on program syntax.

For a host that runs the Gamelan SDK runtime directly, the included Python adapter registers actual Gamelan ToolSource operations, not a hypothetical CLI. Add this skill's scripts directory to the import path and compose:

```python
from cat_cafe import Client
from gamelan_tools import build_tools

client = Client.from_env()
tools = build_tools(client)
# Wire tools as a native ToolSource using the installed Gamelan runtime.
```

The default registers read-only remote operations and pure local computations. Bind the client in trusted host configuration; tool arguments cannot override its URL, workspace or project. To expose a paid or persistent effect, the host must explicitly select its name in `operations` and supply `authorize(operation, scope, args) -> bool`. Check the exact payload, scope, budget and authorization on each request. The callback runs in a worker thread and must be safe under concurrent calls. Do not use an unconditional approval callback. Native Gamelan checks may impose additional constraints. The adapter returns a JSON envelope in the ToolResult text; decode it and branch on the domain status. A successful ToolResult is not necessarily a successful measurement. A rejected operation can instead produce a native tool error. The 0.0.11 ToolSource substitutes `{}` for tool arguments it cannot parse, so no operation that enumerates traces accepts `{}`: `traces.search` requires an explicit `limit`.

A useful calibration construction:

1. Bind an independently adjudicated population and candidate revision.
2. Emit read/test requests only for the relevant targets; correlate each result to its case.
3. Retain pending job IDs, failures, missing evidence and spend; let the coordinator resume or reconcile without blindly resubmitting.
4. Feed paired, adjudicated binary outcomes into `calibrate.binary`. Never convert failed or absent measurements into negative candidate judgments; record them as inconclusive.
5. Use reasoning effects to investigate disagreements, propose a candidate revision, and run a new campaign on retained and held-out cases.
6. Publish only the approved revision and monitoring policy through authorized effects.

Replay of recorded results is not reexecution or an independent measurement. An effect already dispatched may survive caller cancellation; reconcile the external state before reissuing it. Gamelan remains the owner of coordination and effect policy. CAT Cafe retains its existing domain-side workers and records; neither script nor adapter implements another scheduler, ledger, or persistence layer.

The adapter uses the native Python ToolSource register_raw interface. This is an integration boundary, not a bundled Gamelan runtime or assertion of cross-runtime parity. Verify compatibility with the installed SDK before using it.
