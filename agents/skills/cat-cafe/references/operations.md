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

Read each page with a fixed time window, retaining cursor and all coverage flags; never discard an incomplete flag from an earlier page. Trace enumeration is not a snapshot. For datasets, page through current examples and preserve actual contents. Fingerprint a privately retained, ordered array via `datasets.fingerprint` with `{"examples":[...]}`; the result identifies the supplied JSON, not a transactionally consistent server snapshot. Record order, capture window and any gaps; compare against an independent capture if consistency matters.

For controlled task execution use the installed, authorized cat-experiments runner (discover its version and `run --help` first). Bind its storage URL and project/workspace according to its supported options; use a frozen local JSONL dataset. Do not assume a runner inherits the wrapper's scope, or start a paid experiment if scope, budget or data transfer policy is unresolved. Use Gamelan to coordinate the runner, reference judgments and comparisons, rather than writing a second experiment engine.

The HTTP adapter has a per-socket timeout (default 30 seconds, maximum 120), 16 MiB request/response cap, no redirect following and no automatic mutation retries. Use Gamelan or the host to impose an overall deadline. An `effect_unknown` result means a mutation or paid call may have occurred; reconcile against durable job, rule or resource state before any retry. When a response arrived but its shape or status could not be interpreted, its body is retained in `data` (a read then reports `failed`), so a returned resource ID is not lost. All argument, scope, header-value and backfill-bound checks run before any request is sent; their failures are local rejections. `CAT_CAFE_TOKEN` must be visible ASCII without whitespace (a trailing newline is rejected, not stripped), workspace and project must be valid HTTP header values, and `CAT_CAFE_URL` must have a valid port and its host in ASCII (IDNA) form; a Unicode host is rejected with its `xn--` spelling. When non-execution is established by a pre-send connection failure, an effect reports `rejected` instead of `effect_unknown`. No generic remote HTTP response code establishes that no relevant effect occurred or that a transaction rolled back. Non-2xx responses preserve their status/capture and remain `effect_unknown` for effects; reads report `failed`. Establish operation-specific non-execution from authoritative evidence before reissuing. The server may not support idempotency for manual requests. Do not retry ambiguous effects simply because the transport failed.

CLI exit 0: operation returned a response (possibly partial, pending, inconclusive or an unverified measurement); 1: remote failure, refused or unsent effect, ambiguous effect or measurement failure; 2: local rejection. Invocation syntax errors use argparse's exit 2. `list` and `describe` need no server.

For HTTP responses captured by the native client, the envelope includes a bounded base64 `capture` (byte count, SHA-256, and completeness flag). An incomplete capture identifies only retained bytes, not the full response. Invalid JSON, duplicate members, nonfinite numbers and uninterpretable status do not erase the captured representation. Store these envelopes only in authorized private locations; byte capture is not an independent proof of source completeness. Local preparation enforces the body byte budget; `authorized` returns an immutable admitted snapshot, and `send` requires that snapshot and matching client scope. This is an API discipline, not a sandbox.

HTTP error bodies and incomplete captures retain the observed status or bounded prefix when available; the body is read in chunks, so a timeout or reset mid-body keeps the bytes already received (marked incomplete). A capture is not evidence that an operation succeeded. The retained bytes and capture digest are available in the serialized envelope; normalization and domain interpretation are separate.

For `jobs.submit` or `jobs.get`, optional top-level `expected_revision_id` binds an intended evaluator revision as a client-side postcondition and is included in the effective grant for paid submission. It is not transmitted as a server selector. A mismatch or missing revision in an otherwise interpretable response yields `measurement_mismatch` with its original data (including the actual job ID). The invocation may already have created a job or spent resources. It does not satisfy a fixed-revision measurement; reconcile rather than retry automatically.

Completed evaluator responses expose a `measurement_projection` with source, optional capture digest, available job/trace/template/revision identifiers, metrics and issues. Numeric metrics retain JSON numeric kind and their exact lexical text; integral and fractional scores have the same form. Invalid/missing/categorical values are distinguished and cannot masquerade as numeric values. This is an unadjudicated projection, not proof of measurement adequacy. The original response remains in the capture.

Canonical measurement interpretation is versioned as `cat-cafe.measurement/v1`. Whole supplied projections must match the derived variants and coverage; explicit withholding retains the metric identity, original disposition and reason. The native HTTP decoder still rejects fractions outside the finite binary64 domain, retaining bounded raw capture without claiming a positive measurement.
