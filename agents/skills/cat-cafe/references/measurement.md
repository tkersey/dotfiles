# Measurement and limitations

For an investigation, record the question, property, population, selection rule, time bounds, source and evidence identities, evaluator revision and parameters, execution attempts, limitations, and costs. Store only authorized evidence. A trace ID names an execution, not a frozen observation. A captured JSON digest names the actual bytes/representation retained, not a proof of complete source observation.

A trace can arrive incrementally, including messages independently of spans. A partial search, absent intermediate message, truncated trajectory, failed storage read, or expired trace cannot establish absence of an operation. A valid score may concern only a projection. Check that the projection preserves the distinctions material to the property.

A completed evaluator job may have missing scores, and a malformed model output may be normalized by a server version. The adapter deliberately labels returned scores `unverified_measurement`. Inspect evidence, evaluator semantics, result validity and provenance independently; do not treat HTTP success, a valid numeric range, or an explanation as proof of an adequate judgment. Code evaluator environments can retain state between runs; verify independence or request fresh execution where supported. Do not assert exact-once provider spend from job deduplication.

The local binary calibration operation accepts a set of unique independently adjudicated case IDs with reference pass/fail and candidate pass/fail/inconclusive. It returns a confusion matrix, total, and disagreement identities. Calculate any rates using explicit denominators including or excluding inconclusive cases as appropriate; report the choice. Do not silently remove missing cases or equate agreement with truth. Investigate shared misses and incremental discrimination before choosing an evaluator panel. A corpus used to tune an evaluator is not an independent holdout.

Historical dataset metadata/version numbers alone may not reconstruct example contents. Retain a local export with a fingerprint and a documented coverage boundary before comparison. The fingerprint operation does not pretend to freeze a changing server dataset.

Workspaces and projects select data scope; they are not an authorization boundary. Use an authorized private endpoint, appropriate network controls, gateway authentication and redaction. Do not send credentials or trace content to unauthorized services. Do not activate rules or spend provider credits without explicit authorization. No hardcoded endpoint, provider, credentials, installation-specific paths, or other skill dependency belongs in this skill.

A native HTTP capture digest identifies the exact retained bytes, while `datasets.fingerprint` identifies the supplied decoded, normalized JSON representation. Fractional values in the decoded view may be rounded by binary floating-point decoding. Preserve the capture where those distinctions matter; do not call a canonical fingerprint a byte-level capture digest. A failed or mismatched job poll cannot establish the requested job's outcome.

## Paired comparison

Use the local compare.paired operation instead of treating server comparison
summaries as evidence of improvement. The supplied cases must enumerate the
intended paired population, including failures and omissions. Case IDs bind
the same input, expected output and repetition on both sides; use an
independently established capture/fingerprint. The measurement_id is a
caller-attested identity for the shared property, evaluator revision,
score semantics and necessary execution conditions. An evaluator name alone
is insufficient; different revisions are incomparable absent a separately
established common measurement interpretation. Direction is explicit
(higher or lower).

```json
{
  "measurement_id": "attested-evaluator-and-metric-v1",
  "direction": "higher",
  "cases": [
    {
      "id": "case-a/repetition-1",
      "baseline": {
        "status": "observed",
        "measurement_id": "attested-evaluator-and-metric-v1",
        "score": "0.7"
      },
      "candidate": {
        "status": "observed",
        "measurement_id": "attested-evaluator-and-metric-v1",
        "score": "0.9"
      }
    },
    {
      "id": "case-b/repetition-1",
      "baseline": {
        "status": "missing"
      },
      "candidate": {
        "status": "failed"
      }
    }
  ]
}
```

Use exact decimal strings (at most 128 characters; an exponent of at most
three digits, as JSON encoders emit for small values such as `1e-07`) from
retained evidence; do not reconstruct precision from already rounded floats.
Inside Gamelan, use the native `measurement_projection.metrics` records
from evaluator responses. Only a record with status numeric supplies a
`value.kind: decimal` and exact decimal text; a string spelling a number,
a Boolean, invalid binary score, duplicate metric or missing value cannot
supply that record. Both integer and fractional JSON scores have the same
typed form. The source is capture (with its digest) or normalized; the latter
cannot recover original digits. The canonical cat-cafe.observation/v11
interpreter determines the complete record and coverage for eligible evaluator
responses. A supplied projection must equal that interpretation, including all
identities, variants and coverage. Explicit measurement_withhold maps observed
metric names to reasons and preserves withheld identity and original status;
withholding is not missingness. Rejected proposals remain in evidence with
projection_rejected. Adjudicate measurement identity before passing the text
here. Missing, failed, inconclusive and withheld sides carry no score. The operation reports each
pair's disposition and exact candidate-minus-baseline delta only where both
observed scores share the requested measurement identity. Arithmetic uses
exact rational strings (for example "1/5"); mean_delta is null with no
comparable pairs. The mean concerns only comparable pairs, and coverage is
comparable/total over the supplied cases. No automatic ranking across
different metrics, extrapolation to missing cases, or claim of causal
improvement. The operation checks the supplied identities, not their truth
or the adequacy of the chosen population. Use the full evidence for review.

An expected_revision_id on a job request checks the returned revision, not
the server's atomic choice before execution. A measurement_mismatch response
retains the actual job and revision; do not count it as the intended measurement.
