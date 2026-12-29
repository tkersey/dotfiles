# Campaign Preparation and Brief

Coordinator-only step after exact PR-epoch binding, prior-thread preflight, and
transport verification, and before launching any file reviewer.

**Pay once to map the change topology; verify locally to justify conclusions.**
Preparation is orientation, not adjudication: never pre-label hypotheses as
blockers/risks/concerns, draft inline comments, or grant review coverage here.

## 1. Deeply map the PR construction once

Map the full PR and relevant unchanged dependents. On repeat reviews, reuse
verified context for unchanged areas and focus deep reads on the selected
changes and affected assumptions, including those in pre-Viewed files.

- Repository instructions, PR description, accepted requirements, compatibility
  constraints, supported operating conditions, and non-goals.
- Complete prior-discussion index (resolved/outdated/other-reviewer threads,
  author's strongest substantive responses, and source references).
- Changed-file inventory, merge-base-to-head delta, and full before/after reads
  of primary contract-bearing owners.
- Producers, transitions, consumers, adapters, registrations, invariants,
  raw-to-domain boundaries, persistence/migration/recovery paths, and
  interacting base-only changes.
- Relevant tests, oracle authorities, permitted implementation variation,
  required checks, and unexercised material paths.

Bound exploration by causal relevance to the PR (not unrelated repo audits).

## 2. Publish the source-bound Campaign Brief

Publish one concise brief in the coordinator transcript (omitting empty
sections and narrative history). Keep three epistemic classes strictly
separate: **established facts** (with `path:line` or immutable source),
**accepted requirements**, and **provisional hypotheses / open questions**
(each with a falsifier/discriminator, never a severity or preferred fix):

```markdown
# Elenctic Campaign Brief

## Bound candidate
- Campaign ID / Execution mode / Merge policy:
- Repository / PR / Destination (`base_ref`) / Base tip / Review merge base / Head:
- Selection (`unchecked` | `all-changed`): selected files & pre-Viewed exclusions:

## Intended change
- Accepted objective, non-goals, compatibility constraints, supported operating conditions (source-cited):

## Change topology
- Primary owners, changed contracts, producer/transition/consumer/migration/integration paths:

## Cross-file laws
- Outcomes consumers must distinguish, accepted invariants, enforcement owners (`path:line`), raw/domain boundaries & retained facts:

## Verification map
- Checks that actually run, distinctions each protects, independent oracles, permitted variations, changes in coverage and unavailable required checks:

## Prior discussion
- Earlier reviews (including silent approvals), known scope/revisions, exchanges, attempted fixes and gaps:
- Full-exchange index/references and observation point:
- Relevant thread/comment links, covered obligations, strongest substantive responses, and gaps:

## Established facts
- Source-backed fact (`path:line` or immutable ref):

## Provisional review hypotheses & open questions
- Hypothesis / question — plausibility — evidence or target file that falsifies/resolves it:
```

## 3. Freeze context and enforce worker independence

Compute a real SHA-256 digest (or exact content ID) over the published brief's
UTF-8 bytes as `campaign_context_id` before any worker launches. Never revise
the frozen brief with worker findings or later discussion updates (handle late
discussion changes as fresh reconciliation evidence).

- **`fork` ([native-forks.md](native-forks.md)):** Fork the coordinator once
  into an immutable seed thread, verify it retains the complete prepared
  history through the brief, record `campaign_seed_thread_id`, and never send
  assignments, results, or follow-ups to the seed. Fork every worker directly
  from that untouched seed.
- **`subagents` ([subagents.md](subagents.md)):** Retain exact brief bytes and
  accessible discussion references for every worker delivery; set
  `campaign_seed_thread_id: null`.

**Epistemic independence:** Workers must revalidate relied-on premises against
pinned PR bytes and challenge inherited rationales or hypotheses. Shared
ancestry or matching brief digests never turn correlated agreement into
independent proof.

**Invalidation:** Any change to PR state, `base_ref`, `base_tip`, `base`, `candidate`,
inventory, `selection`, `merge_policy`, `execution_mode`, or material brief
bytes invalidates the context for new work: mark unadmitted workers stale,
preserve admitted findings only as historical hypotheses, and prepare a fresh
campaign instance. Never patch a brief/seed in place. Sanitize secrets and
never include private reasoning.
