# Operations

Run `list` or `describe OPERATION` on the CLI to obtain the exact supported argument envelope. These operations use project-scoped REST routes; the global operations discover server information, workspaces' projects, and evaluator kinds. There is no silent fallback to an unscoped route on an older server.

Examples (after explicitly binding scope):

```sh
cc() { uv run --no-project "$skill_dir/scripts/cat_cafe.py" "$@"; }
cc traces.search --args '{"start":"2026-01-01T00:00:00Z","end":"2026-01-02T00:00:00Z","limit":20}'
cc traces.get --args '{"trace_id":"TRACE_ID"}'
cc evaluators.kinds
cc evaluators.test --args-file candidate.json --allow-effect
cc jobs.submit --args-file job.json --allow-effect
cc jobs.get --args '{"job_id":"JOB_ID"}'
cc datasets.examples --args '{"dataset_id":"DATASET_ID","limit":100,"offset":0}'
cc experiments.compare --args '{"experiment_a":"BASE_ID","experiment_b":"CANDIDATE_ID"}'
cc rules.preview --args-file backfill.json
```

Effect commands accept an explicit `body` object containing the server's request shape. Discover the server's API schema and evaluator kind schemas before authoring it; the wrapper does not invent or validate every domain field. For an unsaved test, for instance, put the trace ID and evaluator kind/configuration inside `body`. A durable job uses `body.trace_id`, `body.evaluator_template_id` and optionally `body.span_id`. Preview/backfill take `rule_id` and a `body` with explicit `from`, `to`, `limit` and optional `cursor`; the adapter forces the intended dry-run flag. The backend can exceed the requested job limit for a single trace, so it is not a spend cap. Use `rules.create` with explicit inactive configuration until deployment is authorized; rule creation/update may schedule continuing work.

Search results name each trace by `traceID` (with `rootTraceName`, `rootServiceName`, `startTimeUnixNano`, `durationMs`, `spanCount`); pass it as `trace_id` to `traces.get`. Read each page with a fixed time window, retaining cursor and all coverage flags; never discard an incomplete flag from an earlier page. Trace enumeration is not a snapshot. For datasets, page through current examples and preserve actual contents. Fingerprint a privately retained, ordered array via `datasets.fingerprint` with `{"examples":[...]}`; the result identifies the supplied JSON, not a transactionally consistent server snapshot. Record order, capture window and any gaps; compare against an independent capture if consistency matters.

For controlled task execution use the cat-experiments runner, pinned and resolved by uv rather than assumed installed:

```sh
cx() { uvx --from 'cat-experiments[cat-cafe]==0.0.13' cat-experiments "$@"; }
cx run --help
cx config                     # configuration keys, including backend settings
cx run experiment.py --backend cat-cafe --url "$CAT_CAFE_URL" --dataset examples.jsonl
```

Bind its storage URL and project/workspace according to its supported options (`cx config`); use a frozen local JSONL dataset. Do not assume a runner inherits the wrapper's scope, or start a paid experiment if scope, budget or data transfer policy is unresolved. Use Gamelan to coordinate the runner, reference judgments and comparisons, rather than writing a second experiment engine.

The HTTP adapter has a per-socket timeout (default 30 seconds, maximum 120), 16 MiB request/response cap, no redirect following and no automatic mutation retries. Use Gamelan or the host to impose an overall deadline. An `effect_unknown` result means a mutation or paid call may have occurred; reconcile against durable job, rule or resource state before any retry. When a response arrived but its shape or status could not be interpreted, its body is retained in `data` (a read then reports `failed`), so a returned resource ID is not lost. All argument, scope, header-value and backfill-bound checks run before any request is sent; their failures are local rejections. `CAT_CAFE_TOKEN` must be visible ASCII without whitespace (a trailing newline is rejected, not stripped), workspace and project must be valid HTTP header values, and `CAT_CAFE_URL` must be a bare origin with a lowercase scheme, a valid port and its host in ASCII (IDNA) form; a Unicode host is rejected with its `xn--` spelling. Host labels may contain letters, digits, hyphens and underscores (container service names such as `cat_cafe`). When non-execution is established by a pre-send connection failure, an effect reports `rejected` instead of `effect_unknown`. No generic remote HTTP response code establishes that no relevant effect occurred or that a transaction rolled back. Non-2xx responses preserve their status/capture and remain `effect_unknown` for effects; reads report `failed`. Establish operation-specific non-execution from authoritative evidence before reissuing. The server may not support idempotency for manual requests. Do not retry ambiguous effects simply because the transport failed.

CLI exit 0: operation returned a response (possibly partial, pending, inconclusive or an unverified measurement); 1: remote failure, refused or unsent effect, ambiguous effect or measurement failure; 2: local rejection. Invocation syntax errors use argparse's exit 2. `list` and `describe` need no server.

For HTTP responses captured by the native client, the envelope includes a bounded base64 `capture` (byte count, SHA-256, and completeness flag). An incomplete capture identifies only retained bytes, not the full response. Invalid JSON, duplicate members, nonfinite numbers and uninterpretable status do not erase the captured representation. Store these envelopes only in authorized private locations; byte capture is not an independent proof of source completeness. Local preparation enforces the body byte budget; `authorized` returns an immutable admitted snapshot, and `send` requires that snapshot and matching client scope. This is an API discipline, not a sandbox.

HTTP error bodies and incomplete captures retain the observed status or bounded prefix when available; the body is read in chunks, so a timeout or reset mid-body keeps the bytes already received (marked incomplete). A capture is not evidence that an operation succeeded. The retained bytes and capture digest are available in the serialized envelope; normalization and domain interpretation are separate.

For `jobs.submit` or `jobs.get`, optional top-level `expected_revision_id` binds an intended evaluator revision as a client-side postcondition and is included in the effective grant for paid submission. It is not transmitted as a server selector. A mismatch or missing revision in an otherwise interpretable response yields `measurement_mismatch` with its original data (including the actual job ID). The invocation may already have created a job or spent resources. It does not satisfy a fixed-revision measurement; reconcile rather than retry automatically.

Completed evaluator responses expose a `measurement_projection` with source, optional capture digest, available job/trace/template/revision identifiers, metrics and issues. Numeric metrics retain JSON numeric kind and their exact lexical text; integral and fractional scores have the same form. Invalid/missing/categorical values are distinguished and cannot masquerade as numeric values. This is an unadjudicated projection, not proof of measurement adequacy. The original response remains in the capture.

Canonical interpretation is versioned as `cat-cafe.observation/v3` (`admit_observation`). `acquire` returns bounded transport evidence before domain interpretation; `send` composes acquisition and interpretation for standalone callers. Gamelan commits the acquired receipt first. A positive response-derived status requires a complete successful capture when a capture exists, consistent operation response and request identity checks for trace/tree/node and job polling. Invalid cursor types and malformed score collections are rejected. Response shape is determined by the operation catalog, not its name. The pinned release permits nil slices for evaluator templates, online rules and run evaluations (`evaluators.list`, `rules.list`, `experiments.evaluations`). An acquired `null` there denotes an empty collection; the interpretation records `collection_encoding: null` (the string `"null"`), while a native array records `collection_encoding: array`. Standalone `data` retains the original JSON, including null. Gamelan exposes the canonical list in `data_exact.value`, retaining its source encoding in `data_exact.collection_encoding` and the original capture. Other bare array operations require an array; `experiments.list` and `experiments.runs` require their named array fields. Missing data, an invalid capture, or a failed HTTP response is not an empty collection. Generic `ok` means a response was interpreted as acceptable by the supported shape checks, not complete population coverage or complete domain-schema validation. In particular inspect pagination and coverage independently for dataset and experiment operations. Whole supplied projections must match the derived variants and coverage; explicit withholding retains the metric identity, original disposition and reason. The native HTTP decoder still rejects fractions outside the finite binary64 domain, retaining bounded raw capture without claiming a positive measurement.

## Tests

The offline suite needs only Python and uv. The live suite (opt-in) starts a real server with `scripts/server.py` on free loopback ports and a temporary data directory, sends a trace over OTLP, and exercises search, trace reads, a built-in evaluator test, an evaluator job and the CLI; it downloads the pinned release with `gh` unless `CAT_CAFE_ARCHIVE` names the archive.

```sh
uv run --no-project --isolated python -m unittest discover -s tests
CAT_CAFE_LIVE=1 uv run --no-project --isolated python -m unittest discover -s tests -p test_live.py
```

## Local realization boundaries

The local server manager retains and verifies the pinned archive and installed members; it refuses damaged cached bytes instead of silently repairing a possibly running installation. Installation and per-directory lifecycle operations use separate advisory locks, an atomic launch record, and observed process-generation identity. A PID or executable substring is not ownership. Startup uses a constructed child environment with explicit SQLite/Badger paths and verified plugin; provider keys are absent unless --enable-providers is explicitly authorized. Such opt-in also permits native queued/online work, which is outside the per-invocation client grant. It is not safe to expose this unauthenticated server to other users or treat loopback as a sandbox.

Managed scope includes store_id in addition to origin/workspace/project. Client construction checks source identity before admission; immediately before sending, the client checks it again under a shared lifecycle lease held through acquisition of the HTTP response. Concurrent domain requests (read or effectful) share the lease; cooperating start and stop require exclusive access. Identity is checked without redundant HTTP health probes: the operation itself establishes responsiveness. If the store or process witness cannot be established before sending, report non-execution (rejected effect or failed read). A copied or manually modified store, spontaneous server exit followed by endpoint replacement, noncooperating process substitution or same-user attack is outside this guarantee. Remote sources without a native storage-instance identity remain identified by their declared network scope, not an invented store identity. Loopback HTTP in this adapter and health probes bypass proxy configuration. An exporter or external runner still needs its own explicit destination and authorization.

Shutdown distinguishes established exit (including a zombie), the owned running generation, and an unavailable or inconsistent observation. Unknown ownership retains the lifecycle record and authorizes no signal. A failed process inspection alone never establishes shutdown.

The versioned observation contract is a semantic requirement, not merely a version label. The independently authored `tests/observation_contract.json` corpus specifies required outcomes for supported collection encodings, transport failures, correlation, progress and typed scores. Run it on every interpreter revision alongside the existing tests; preserve the expected outcomes across compatible changes and change the contract identity for changes to observable semantics. Source digests remain provenance. This is conformance evidence, not proof of equivalence for all inputs. Version 3 changes the canonical program-facing collection projection; do not silently reinterpret an earlier experimental version-2 journal.
