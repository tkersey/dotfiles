# Skill-package authoring

Use for creating, directly editing, or auditing agent skill packages under
[Tune's authority gates](SKILL.md#authority-gates). Root owns all skill-package
mutations. Do not load software-performance guides unless a deterministic code
bottleneck is part of the objective.

## Resolve skill sources first

Honor an explicitly supplied repository, package, or path; otherwise resolve
through the current harness's skill catalog and native discovery facilities
(never assume a hardcoded install directory or another harness's layout). Distinguish the
editable authoring checkout from any installed/cached copy or instructions
already loaded in the session—editing source does not prove the session loaded
it, and catalog presence does not prove activation or causal impact.

Resolve supporting skills (including Skill Creator and Ledger) and cross-skill
links through the same harness mechanism; treat resource URIs through the
harness reader rather than raw filesystem paths.

## Create, edit, or inspect

- **Create (`create`):** Search existing skills first; if an owner already
  covers the intent, extend it or return `no-change` instead of creating a
  synonym. Gather 2–3 realistic trigger prompts + at least 1 near miss, define
  the non-trigger boundary and progressive-disclosure map, scaffold via Skill
  Creator's documented helper when available and helpful, author the smallest
  operative package, and align consumer metadata (`agents/openai.yaml` when
  required).
- **Direct edit (`edit`):** When the requested change or defect is already
  known, apply one coherent authorized edit directly—do not manufacture
  historical dossiers, benchmarks, or cognitive-compilation rituals. Preserve
  unrelated behavior and stable contract IDs.
- **Decision-history inspection (`tune`):** When deciding *whether* or *how* an
  existing skill should change requires historical usage evidence, load
  [tuning-evidence.md](references/tuning-evidence.md). Route multi-arm eval
  attribution, grader audits, and iterative prompt/skill eval optimization to
  [`$cybernating`](../cybernating/SKILL.md).

## Progressive disclosure

Place knowledge at the cheapest sufficient layer:

```text
frontmatter description    activation cues, authority bounds, non-triggers
SKILL.md                   always-required authority, routing, safety, stops
references/ (conditional)  specialist procedures linked at their deciding cue
scripts/                   substantive deterministic operations (never prose graders)
assets/                    output resources, not hidden policy
evals/                     evaluator-only probes (never linked from references/)
```

Treat 550 body lines and 1,024 description characters as ceilings, not targets.
A common route must finish without reading unselected workflows; moving the
entire manual behind one unconditional link or hiding a mandatory rule in an
optional file is not progressive disclosure. Retain specialized vocabulary only
when it compresses a stable distinction the consumer can recover—private
terminology is not capability.

Before completing a disclosure change, verify:
- metadata carries activation cues, authority bounds, and non-triggers without
  claiming neighboring skills;
- every deeper reference is linked beside the exact condition that loads it;
- common paths, conditional paths, and near-miss non-triggers behave cleanly.

## Intervention selection and cognitive edits

Select by **semantic weakness**, then realize by **physical minimality**.
Load [weakness-selection.md](references/weakness-selection.md) whenever
candidate policies differ in scope, a short edit risks introducing an overbroad
ban, or a regression guard risks overfitting one episode.

Load [cognitive-compilation.md](references/cognitive-compilation.md) only when
changing *how* a target agent frames, searches, constructs, reduces, or turns a
decision into action (skip for mechanical routing, authority, tooling, or
formatting edits). Translate the weakness into the target's native trigger,
operation, characteristic-failure guard, stop, and observable route delta;
prefer `no-change` when an existing native rule already suffices, and keep
canonical verbatim skills (`$glaze`, `$metanoetic`) unchanged.

## Decision contracts (`SKDC-v1`)

Add `references/decision-contract.json` only when a skill has stable triggers
and consequential route decisions that warrant clause-level testing—never as a
completeness badge. When a contract exists:
- preserve stable trigger, route, and clause IDs (never renumber for formatting);
- synchronize routes with `SKILL.md` and keep `aliases: []` (no generic route
  aliases per `NEG-000004`);
- set `"decision_receipt": "not-needed"` (standalone `SDR-v1` receipts are
  retired in favor of native traces and contract tests);
- update `source_fingerprint` after final edits and validate via Ledger:

```bash
ledger validate \
  --definition "$tune_root/definitions/ledger/skill-decision-contract.json" \
  --input "contract=$target_root/references/decision-contract.json" \
  --format json
```

## Package rules and verification

- Default frontmatter to plain top-level `name` (hyphen-case `<=64` chars,
  matching folder) and `description` (`<=1024` chars).
- Front-load a self-contained ~200-character opening with purpose, key cues,
  and indispensable authority/non-trigger qualifiers before examples (harnesses
  like Codex may truncate descriptions under tight catalog budgets). Inspect
  actual rendered catalogs when accessible; record unavailable catalog access
  as a limit rather than guessing.
- Use standalone `---` opening/closing lines and keep raw `---` out of
  frontmatter interior (comments, keys, values). Run this check on frontmatter
  changes:

```bash
uv run --no-project python -m unittest discover -s agents/skills/tune/tests -p test_frontmatter.py
```

- Do not add `README.md`, `INSTALL.md`, `CHANGELOG.md`, prose-grading scripts,
  network dependencies, secrets, or hidden global state inside a skill package.
- Run all verification obligations affected by the change—including direct and
  transitive consumers, cross-package links/anchors, and repo test suites
  (`scripts/test-skills.sh`). Keep structural validation, native catalog
  rendering, and live behavioral observations strictly distinct.

## Fresh-eyes pass

Before finishing any non-trivial skill creation or edit, reread as both user
and router:
1. Is the description too broad, narrow, or colliding with a neighbor?
2. Does any body rule contradict frontmatter or another skill's ownership?
3. Did authority, privacy, publication, proof, or stopping rules weaken?
4. Did paths, anchors, links, contract IDs, or consumer metadata drift?
5. Could the change cause false, missed, ceremonial, or partial activation?
6. Did it add ceremony or private jargon where direct capability suffices?
7. For cognitive edits, did the native decision procedure actually change
   without duplicating a handler or widening authority?

Fix any material finding before completion.
