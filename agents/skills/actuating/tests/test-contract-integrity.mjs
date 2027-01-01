#!/usr/bin/env node
// Structural and machine-contract verification for Actuating.
// Checks manifest integrity, upstream rubric hashes, lens boundaries,
// decision-contract referential integrity, and retired-surface cleanup.
// Intentionally does NOT SHA-lock prose files or sibling skills.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync, readFileSync} from 'node:fs';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repoRoot = resolve(root, '../../..');
const read = rel => readFileSync(resolve(root, rel), 'utf8');
const readBytes = rel => readFileSync(resolve(root, rel));
const readJson = rel => JSON.parse(read(rel));

// 1. Review contract manifest invariants
const policy = readJson('references/review-contract.json');
assert.equal(policy.schema, 'actuating-review-contract/v31');
assert.equal(policy.closeout_review.default_policy, 'standard');
assert.deepEqual(policy.closeout_review.policies, ['standard', 'consilium']);
assert.equal(policy.closeout_review.consilium.selection, 'explicit-only');
assert.equal(policy.review_execution.default_mode, 'host');
assert.deepEqual(policy.review_execution.host_default_modes, {
  codex: 'codex',
  'claude-code': 'claude',
  antigravity: 'subagents',
  other: 'codex',
});
assert.equal(policy.review_execution.mixed_mode_credit_forbidden, true);
assert.equal(policy.review_execution.modes.codex.standard_review.custom_instructions, false);
assert.equal(policy.review_execution.modes.claude.standard_review.custom_instructions, false);
assert.equal(policy.review_execution.modes.claude.standard_review.default_level, 'high');

// Adaptive Funnel invariants
const screen = policy.pre_epoch_screen;
assert.equal(screen.policy, 'standard');
assert.equal(screen.before_first_epoch_only, true);
assert.equal(screen.maximum_attempts, 2);
assert.equal(screen.scope, 'changeset');
assert.equal(screen.lens, 'standard');
assert.deepEqual(screen.dispositions, ['pass', 'hold']);
assert.equal(screen.recovery_consumes_attempt, false);
assert.equal(screen.earns_review_credit, false);
assert.equal(screen.at_limit.pass_or_observation_hold, 'open-first-epoch');
assert.equal(screen.at_limit.pending_without_invalidation, 'resolve-hold');
assert.equal(screen.on_invalidation, 'open-first-epoch-for-discovery');
assert(!Object.hasOwn(policy.adaptive_funnel, 'stage_1_fast_gate'));
const {initial_wave, convergence} = policy.adaptive_funnel;
assert.equal(initial_wave.freeze_context_and_focused_files_before_dispatch, true);
assert.equal(initial_wave.fresh_changeset_standard_alongside_auxiliaries_and_files, true);
assert.equal(initial_wave.default_scheduling, 'parallel');
assert.equal(initial_wave.all_inquiries_required_before_repair, true);
assert.equal(initial_wave.invalidation_cancels_inquiry, false);
assert.equal(convergence.serial_confirmations_after_credited_wave, true);
assert.equal(convergence.prerequisites_required_at_dispatch, true);
assert.equal(policy.review_credit.count_each_obligation_once, true);
assert.equal(policy.review_credit.unresolved_claims_survive_replacement, true);
assert.equal(policy.review_credit.current_entailed_violation_invalidates_regardless_of_priority, true);
assert.equal(policy.standard_convergence.required_consecutive_clean_attempts, 5);
assert.equal(policy.standard_convergence.explicit_higher_target_applies, true);
assert.equal(policy.standard_convergence.refuted_findings_reset_streak, false);
assert.equal(policy.standard_convergence.file_standard_counts_toward_streak, false);
assert.equal(policy.standard_convergence.self_review_counts_toward_streak, false);
assert.equal(policy.focused_file_reviews.maximum_files, 3);
assert.deepEqual(policy.focused_file_reviews.lenses, policy.required_lenses.map(lens => lens.name));
assert.equal(policy.focused_file_reviews.every_epoch_reviews_all_selected_files, true);
assert(!Object.hasOwn(policy.focused_file_reviews, 'epoch_2_plus_stability_filter'));
assert.equal(policy.review_entry.simulation_and_reinjection_required_when_applicable, true);
assert.equal(policy.review_entry.locally_proved_reviewable_head_required, true);
assert.equal(policy.review_entry.missing_entry_proof_recovery_ref,
  'agents/skills/actuating/review-closeout.md#missing-entry-proof-discovered-later');
assert.equal(policy.review_entry.anti_weakening_diff_audit_required, true);

// 2. Pinned upstream Codex rubric byte integrity (actual third-party upstream artifact)
const subStd = policy.review_execution.modes.subagents.standard_review;
const rubricBytes = readFileSync(resolve(repoRoot, subStd.rubric_ref));
const rubricSha256 = createHash('sha256').update(rubricBytes).digest('hex');
const rubricBlobSha1 = createHash('sha1')
  .update(`blob ${rubricBytes.length}\0`)
  .update(rubricBytes)
  .digest('hex');
assert.equal(rubricSha256, subStd.rubric_sha256, 'upstream codex-review-rubric.md sha256 mismatch');
assert.equal(rubricBlobSha1, subStd.rubric_git_blob_sha1, 'upstream codex-review-rubric.md git blob sha1 mismatch');

// 3. Orthogonal lenses & Elenctic boundary contract
const OUTPUT_BOUNDARY = '\n## Native output (Actuating only)\n';
const auxLenses = policy.required_lenses.filter(l => l.role === 'auxiliary');
assert.deepEqual(
  auxLenses.map(l => l.name),
  ['soundness-skeptic', 'footgun-finder', 'invariant-ace', 'complexity-mitigator', 'fresh-eyes'],
  'expected 5 orthogonal auxiliary lenses',
);
for (const lens of auxLenses) {
  const fullPath = resolve(repoRoot, lens.instructions_ref);
  assert(existsSync(fullPath), `missing lens file: ${lens.instructions_ref}`);
  const body = readFileSync(fullPath, 'utf8');
  assert.equal(body.split(OUTPUT_BOUNDARY).length - 1, 1, `${lens.name}: must contain OUTPUT_BOUNDARY exactly once`);
  const [, outputSection] = body.split(OUTPUT_BOUNDARY);
  assert(outputSection.includes('optional `priority`'), `${lens.name}: must specify optional priority type`);
  assert(outputSection.includes('nonblocking opportunities in\n`overall_explanation`') ||
    outputSection.replace(/\s+/g, ' ').includes('nonblocking opportunities in `overall_explanation`'),
    `${lens.name}: must keep nonblocking opportunities out of findings`);
  assert(outputSection.replace(/\s+/g, ' ').includes(policy.review_credit.incomplete_inquiry_phrase),
    `${lens.name}: must include incomplete inquiry sentinel`);
  assert(!body.includes('https://'), `${lens.name}: no external URLs inside sandboxed reviewer prompts`);
}

// 4. SKDC-v1 decision-contract structural referential integrity
const dc = readJson('references/decision-contract.json').skill_decision_contract;
assert.equal(dc.contract_version, 'SKDC-v1');
assert.equal(dc.skill.name, 'actuating');
const triggerIds = new Set(dc.triggers.map(t => t.trigger_id));
const routeIds = new Set(dc.routes.map(r => r.route_id));
const clauseIds = new Set(dc.clauses.map(c => c.clause_id));
assert.equal(triggerIds.size, dc.triggers.length, 'duplicate trigger_id');
assert.equal(routeIds.size, dc.routes.length, 'duplicate route_id');
assert.equal(clauseIds.size, dc.clauses.length, 'duplicate clause_id');
for (const clause of dc.clauses) {
  for (const ref of clause.trigger_refs) assert(triggerIds.has(ref), `${clause.clause_id}: unknown trigger ${ref}`);
  for (const r of [...clause.expected_routes, ...clause.prohibited_routes])
    assert(routeIds.has(r), `${clause.clause_id}: unknown route ${r}`);
}
const construction = dc.clauses.find(c => c.clause_id === 'ACT-CONSTRUCTION-COMPILER-001');
for (const trigger of ['ACT-BARE', 'ACT-ROUTE', 'ACT-COUNTEREXAMPLE', 'ACT-POST-ELIMINATION'])
  assert(construction.trigger_refs.includes(trigger), `construction missing on ${trigger}`);
const simClause = dc.clauses.find(c => c.clause_id === 'ACT-SIMULATION-001');
assert(!simClause.trigger_refs.includes('ACT-REVIEW'), 'ACT-SIMULATION-001 must not leak standard-only screen onto Consilium');

// 5. All referenced contract paths resolve in repository
for (const ref of [
  policy.closeout_review.consilium.skill_ref,
  policy.closeout_review.consilium.review_mode_ref,
  policy.closeout_review.consilium.review_rubric_ref,
  policy.review_execution.modes.codex.docs_ref,
  policy.review_execution.modes.claude.docs_ref,
  policy.review_execution.modes.claude.custom_output_schema_ref,
  policy.review_execution.modes.subagents.docs_ref,
  policy.focused_file_reviews.instructions_ref,
  policy.efficacy.comparison_ref,
  policy.efficacy.auxiliary_discovery_ref,
  policy.efficacy.review_credit_ref,
]) {
  assert(existsSync(resolve(repoRoot, ref)), `missing contract ref: ${ref}`);
}

// 6. Retired bloat/zombie surfaces stay deleted
for (const retired of [
  'scripts',
  'definitions',
  'references/counterexample-guided-normalization.md',
  'references/feedback-failures.md',
  'references/post-elimination-falsification.md',
]) {
  assert(!existsSync(resolve(root, retired)), `retired surface still present: ${retired}`);
}

// 7. Package metadata hygiene
assert(read('agents/openai.yaml').includes('allow_implicit_invocation: true'));
const skillMd = read('SKILL.md');
assert(skillMd.includes('../adequacy/SKILL.md'));
assert(skillMd.includes('[counterexamples.md](counterexamples.md)'));
assert(read('counterexamples.md').includes('../review-fold/SKILL.md#counterexample-admission'));
assert(read('architecture.md').includes('$negative-ledger'));
assert(read('architecture.md').includes('../reduce/SKILL.md#actuating-composition'));
assert(read('construction.md').includes('../reduce/SKILL.md#check-duties'));
const reduceSkillMd = readFileSync(resolve(repoRoot, 'agents/skills/reduce/SKILL.md'), 'utf8');
assert(reduceSkillMd.includes('## Actuating composition'));
assert(reduceSkillMd.includes('<a id="check-duties"></a>'));
assert(readBytes('SKILL.md').length < 6000, 'SKILL.md should stay concise');

console.log('actuating: machine contract, upstream rubric hash, six lenses at both scopes, SKDC-v1 integrity, and retired-surface checks passed');
