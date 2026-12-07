# Existing-publication observation

## Existing-publication observation

`observe-existing` is Actuating-only and read-only.

Require:

- the supplied head ref is the provider's current default branch;
- the supplied head SHA equals the live default-branch tip;
- base and head differ and base is an ancestor;
- base and head refs normalize to the same default-branch ref;
- no open exact repository/base/head PR exists;
- release input is null.

Return immutable `SHIP-OBSERVATION-v2` with:

```text
repository
canonical default-branch ref
base SHA
head SHA
provider readback
goal context digest
review contract digest
observed time
mutation_performed = false
```

Verify the link from the pre-review observation to the original result using
the bound policy. Actuating supplies the corresponding `review_context_digest`.

- **Standard review.** Recompute the [standard context and request
  fingerprint](../actuating/references/review-contract.md#binding-and-owner-authority)
  with the observation reference in the pre-dispatch context. Verify its
  association with the selected native invocation and original result through
  Codex, the pinned Claude session, or native subagent dispatch. Native Codex
  and Claude changeset standards retain their deliberate absence of custom
  instructions. Their launch evidence establishes ordering.
- **Consilium.** Recompute the [panel context digest](../actuating/review-closeout.md#consilium-review)
  from the frozen common premise. Match its observation bytes and reference to
  Ship's record. For each approving seat of the active quorum, verify delivery
  of that premise and the [selected reviewer binding](../consilium/SKILL.md#freeze-kickoff-parameters) in each CLI session or
  isolated host dispatch contributing to its vote. Match each original response
  to its dispatch on the observed head, including any same-key recovery or
  rebuttal that supplied the final approval. This also applies to a valid
  degraded quorum.

No Actuating event ordering or wall-clock comparison is needed.

## Existing-publication adoption

`adopt-existing` is Actuating-only and read-only.

Require a non-null `publication_observation_ref` resolving to the exact
`SHIP-OBSERVATION-v2` used in the current review context. Exact-match:

- repository and canonical default-branch ref;
- immutable base and reviewed head;
- Goal context digest and Review Contract digest;
- current provider branch readback;
- the context digest and original execution evidence for the bound review policy, as verified above.

If the exact observation was not bound before the current review, do not adopt a
historical campaign. Obtain a fresh observation and run a fresh review wave.

For an optional release, require current provider state `published`,
`draft: false`, tag target equal to the adopted head, unique asset names, equal
cardinality and exact set equality with the live inventory, and exact asset
name, size, and SHA-256 digest matches.

Return immutable `SHIP-ADOPTION-v2`. It ratifies current public state; it does
not manufacture publication history or decide Actuating closure.
