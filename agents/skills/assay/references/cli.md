# Optional Assay CLI

The Assay CLI ships from `tkersey/skills-zig` and installs with
`brew install tkersey/tap/assay`; this skill package does not ship the
executable. The assessment method works with existing domain tools and
evidence. A documented command is not evidence that it is installed or ran.

## Select a verified interface

When an installed Assay CLI would help, establish that it is the skills-zig
implementation and inspect its installed help and capability response.
Use only commands, input versions, and output schemas that this executable
actually supports. Do not install it or substitute a same-named tool merely
because the skill activated.

The v1 kernel operations are `assay capabilities`, `assay assess`,
`assay compare`, and `assay explain`. Confirm flags from installed help and
schema revisions from `output_schemas` in the capability response;
do not invent behavior for an older or incompatible binary. If unavailable,
continue with native evidence and report only an actual dependent tooling gap.

## Bind inputs and consume results

The CLI passively assesses explicit contract, subject, and evidence
inputs; existing authorized runners produce the observations. It supplies no
sandbox, agent runtime, execution permission, or new evidence store.

Supply the accepted contract and exact assessed subject. Distinguish verified
artifact bytes from an asserted manifest; a hash establishes identity, not
authority or truthful observation. Preserve the trusted source and scope of
imported domain judgments. A serialized `supported` field alone is not proof.

Read both operation status and assessment judgment. For both kernels,
`assess` exits 0 for supported, 1 for refuted, 3 for unresolved, and
2 for command errors. A successful `compare` or `explain` can describe a
refuted or unresolved candidate. Exit 0 does not qualify that candidate.

Inspect the decisive obligations, reasons, evidence applicability, and limits.
Do not promote a CLI result into a broader purpose, causal, population, or
production-readiness claim. Existing owners govern adoption and completion.

## Check finite decisions when supported

Inspect `assay capabilities --kernel assay-kernel/v2` before relying on
native finite analysis. Require the matching kernel, `finite_wp` check,
`finite_wp/v1` profile, requested queries and applicable limits. An older
installation can reject the selector with exit 2 or advertise only v1.
Use the available native evidence or a qualified v1 judgment in that case.
Do not claim an independent finite calculation or rewrite a v2 receipt as v1.

| Interface | Default v1 | Explicit v2 capabilities |
| --- | --- | --- |
| Contract, evidence and assessment | v1 | v2 |
| Subject and command error | v1 | v1 |
| Explanation | v2 | v3 |
| Comparison | v1 for two v1 receipts | v2 if either receipt is v2 |

Only capabilities takes `--kernel`. Data commands select from document
schemas. A v2 contract and evidence must agree. A mixed pair of valid
receipts compares as incomparable.

```sh
assay assess --contract contract.json --subject subject.json --evidence evidence.json
```

Use a fresh destination for each authorized capture of stdout. Keep the
complete JSON assessment from exit 0, 1 or 3. Given such a receipt,
`assay explain --assessment receipt.json --format text` shows the result.
For observed finite checks, compare the selector and pre-gate finding
with the final row. For
`assay compare --baseline before.json --candidate receipt.json`, inspect
compatibility first. Both commands exit 2 on error. Replay verifies
consistency with embedded inputs. It cannot authenticate a changed bundle
or recheck files from an earlier invocation.
