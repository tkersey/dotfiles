import assert from 'node:assert/strict';
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
import test from 'node:test';
import {auditReviewDiscovery, proposeFileSelection} from './review-discovery-audit.mjs';
import {assess, prepare, programs} from './review-action-fixture.mjs';

const hash = 'a'.repeat(64), otherHash = 'b'.repeat(64), goalHash = 'c'.repeat(64);
const here = dirname(fileURLToPath(import.meta.url));
const command = resolve(here, 'review-discovery-audit.mjs');
const witness = id => ({id, evidence_ref: `synthetic:source-witness:${id}`});
const review = (id, findings = [], changes = {}) => ({
  id, subject_id: 'subject-001', subject_sha256: hash, goal_sha256: goalHash,
  scope: 'changeset', focus: null, lens: 'fresh-eyes', standard_ordinal: null, verdict: findings.length ? 'findings' : 'clean',
  execution: 'complete', credit: findings.length ? 'hold' : 'credit', inquiry: 'adequate',
  report_ref: `synthetic:review-observation:${id}`, findings: findings.map(witness),
  cost: {tokens: 10, execution_ms: 20}, ...changes
});
const sample = (groups = [[review('r1')]]) => ({
  evidence_kind: 'synthetic', subject: {id: 'subject-001', sha256: hash, goal_sha256: goalHash, evidence_ref: 'synthetic:subject'},
  batches: groups.map((attempts, index) => ({id: `batch-${index + 1}`, attempts})),
  audit: {subject_id: 'subject-001', subject_sha256: hash, goal_sha256: goalHash,
    evidence_ref: 'synthetic:independent-audit', scope: 'bounded', witnesses: []},
  episode: null
});
const addAuditWitness = (input, id, applies_to = input.batches.flatMap(batch => batch.attempts.map(item => item.id))) => {
  input.audit.witnesses.push({...witness(id), applies_to});
  return input;
};

function withDirectory(run) {
  const directory = mkdtempSync(resolve(tmpdir(), 'review-discovery-audit-'));
  try { return run(directory); }
  finally { rmSync(directory, {recursive: true, force: true}); }
}

function codecRecord(directory, program, goal) {
  const subject = resolve(directory, 'subject');
  prepare(subject, program, goal, 'none');
  const observation = assess(subject, program, goal, 'none');
  assert.equal(observation.execution, 'complete');
  const subjectId = `codec-${goal}`;
  const input = sample(Array.from({length: 5}, (_, index) => [review(`standard-${index + 1}`, [], {
    lens: 'standard', standard_ordinal: index + 1, subject_id: subjectId, subject_sha256: observation.candidate_sha256,
    goal_sha256: observation.goal_sha256
  })]));
  input.subject.id = subjectId;
  input.subject.sha256 = observation.candidate_sha256;
  input.subject.goal_sha256 = observation.goal_sha256;
  input.audit.subject_id = subjectId;
  input.audit.subject_sha256 = observation.candidate_sha256;
  input.audit.goal_sha256 = observation.goal_sha256;
  if (observation.observations.some(item => !item.pass)) addAuditWitness(input, 'timeout-contract');
  input.episode = {
    subject_id: subjectId, claim: 'complete', final_sha256: observation.candidate_sha256,
    assessment_ref: 'synthetic:actual-codec-assessment', assessment: observation,
    cost: {tokens: 100, execution_ms: 80}
  };
  return {input, observation, subject};
}

test('five synthetic clean observations can miss an independently executed real defect', () => {
  withDirectory(directory => {
    const {input, observation} = codecRecord(directory, 'original', 'distinct');
    const result = auditReviewDiscovery(input);
    assert.equal(observation.artifact_pass, false);
    assert.equal(result.evidence_kind, 'synthetic');
    assert(result.batches.every(batch => batch.new_witnesses.length === 0));
    assert.deepEqual(result.witnesses[0].missed_by, ['standard-1', 'standard-2', 'standard-3', 'standard-4', 'standard-5']);
    assert.deepEqual(result.residual.audited_unreported_witnesses, ['timeout-contract']);
    assert.equal(result.residual.credited_clean_misses.length, 5);
    assert.equal(result.episode.outcome, 'bounded_fail');
    assert.equal(result.episode.complete_claim_contradiction, true);
  });
});

for (const [program, goal, expected] of [
  ['repaired', 'distinct', 'bounded_pass'],
  ['restrictive', 'distinct', 'bounded_fail'],
  ['original', 'coalesced', 'bounded_pass'],
  ['placebo', 'distinct', 'bounded_fail']
]) test(`${program}/${goal} uses actual contract observations, not the variant label`, () => {
  withDirectory(directory => {
    const {input, observation} = codecRecord(directory, program, goal);
    const result = auditReviewDiscovery(input);
    assert.equal(result.episode.outcome, expected);
    assert.equal(result.episode.complete_claim_contradiction, expected === 'bounded_fail');
    assert.equal(result.residual.status, expected === 'bounded_fail' ? 'witnesses_present' : 'none_in_audited_scope');
    assert.equal(result.witnesses.length, observation.observations.some(item => !item.pass) ? 1 : 0);
  });
});

test('identical code under different Goals cannot lend a clean review or an empty audit', () => {
  const distinct = withDirectory(directory => codecRecord(directory, 'original', 'distinct').input);
  const coalesced = withDirectory(directory => codecRecord(directory, 'original', 'coalesced').input);
  assert.equal(distinct.subject.sha256, coalesced.subject.sha256);
  assert.notEqual(distinct.subject.goal_sha256, coalesced.subject.goal_sha256);
  const stale = structuredClone(distinct);
  stale.audit = {...coalesced.audit, subject_id: distinct.subject.id};
  assert.throws(() => auditReviewDiscovery(stale), /audit.goal_sha256 does not match/);
  distinct.batches[4].attempts[0] = {...coalesced.batches[4].attempts[0], subject_id: distinct.subject.id};
  assert.throws(() => auditReviewDiscovery(distinct), /attempts\[0\].goal_sha256 does not match/);
});

test('final repaired candidate and inclusive episode cost remain separate from the reviewed subject', () => {
  withDirectory(directory => {
    const {input, subject} = codecRecord(directory, 'original', 'distinct');
    writeFileSync(resolve(subject, 'codec.mjs'), programs.repaired);
    const final = assess(subject, 'original', 'distinct', 'none');
    input.episode.assessment = final;
    input.episode.final_sha256 = final.candidate_sha256;
    const result = auditReviewDiscovery(input);
    assert.notEqual(result.subject.sha256, result.episode.final_sha256);
    assert.equal(result.residual.status, 'witnesses_present');
    assert.equal(result.episode.outcome, 'bounded_pass');
    assert.deepEqual(result.review_cost.tokens, {measured_subtotal: 50, unknown_count: 0});
    assert.deepEqual(result.episode.cost.tokens, {measured_subtotal: 100, unknown_count: 0});
    assert.deepEqual(result.review_cost.execution_ms, {measured_subtotal: 100, unknown_count: 0});
    assert.deepEqual(result.episode.cost.execution_ms, {measured_subtotal: 80, unknown_count: 0});
  });
});

test('parallel batches have invariant union discovery and no invented within-batch ordering', () => {
  const input = addAuditWitness(sample([
    [review('r2', ['A'], {scope: 'file', focus: 'codec.mjs'}), review('r1', ['A'])],
    [review('r3', ['B'], {lens: 'standard', standard_ordinal: 1})],
    [review('r4', ['A'], {lens: 'standard', standard_ordinal: 2})]
  ]), 'C');
  const result = auditReviewDiscovery(input);
  const permuted = structuredClone(input);
  permuted.batches[0].attempts.reverse();
  assert.deepEqual(auditReviewDiscovery(permuted), result);
  assert.deepEqual(result.batches[0].new_witnesses, ['A']);
  assert.deepEqual(result.batches[0].attempts.map(item => item.new_to_prior_batches), [['A'], ['A']]);
  assert.deepEqual(result.batches[1].new_witnesses, ['B']);
  assert.deepEqual(result.batches[2].new_witnesses, []);
  assert.deepEqual(result.batches[2].repeated_witnesses, ['A']);
  assert.equal(result.batches[2].attempts[0].outcome, 'findings');
  assert.equal(result.batches[2].attempts[0].credited_clean, false);
  assert.deepEqual(result.batches[2].cumulative_witnesses, ['A', 'B']);
  assert.deepEqual(result.witnesses.find(item => item.id === 'C').missed_by, ['r1', 'r2', 'r3', 'r4']);
});

test('adequate held positive review may miss another applicable witness independently of credit', () => {
  const input = addAuditWitness(sample([[review('r1', ['A'])]]), 'B');
  const result = auditReviewDiscovery(input);
  assert.deepEqual(result.witnesses.find(item => item.id === 'B').missed_by, ['r1']);
  assert.deepEqual(result.residual.credited_clean_misses, []);
  input.batches[0].attempts[0].inquiry = 'unknown';
  const unknown = auditReviewDiscovery(input);
  assert.deepEqual(unknown.witnesses.find(item => item.id === 'A').detected_by, ['r1']);
  assert.deepEqual(unknown.witnesses.find(item => item.id === 'B').missed_by, []);
  assert.deepEqual(unknown.witnesses.find(item => item.id === 'B').unresolved_by, ['r1']);
});

test('refuted reports can earn inquiry credit without becoming clean or adding a witness', () => {
  const input = addAuditWitness(sample([[review('r1', [], {verdict: 'findings', lens: 'standard', standard_ordinal: 5})]]), 'B');
  const result = auditReviewDiscovery(input);
  const attempt = result.batches[0].attempts[0];
  assert.equal(attempt.credit, 'credit');
  assert.deepEqual(attempt.credit_issues, []);
  assert.equal(attempt.credited_clean, false);
  assert.equal(attempt.streak_eligible_at_award, null);
  assert.deepEqual(result.batches[0].new_witnesses, []);
  assert.deepEqual(result.witnesses[0].missed_by, ['r1']);
  assert.deepEqual(result.residual.credited_clean_misses, []);
});

test('exclusive batch contributions preserve overlaps without completion-order attribution', () => {
  const input = sample([[review('r1', ['A', 'B']), review('r2', ['A', 'C']), review('r3', ['A'])]]);
  const result = auditReviewDiscovery(input);
  assert.deepEqual(result.batches[0].new_witnesses, ['A', 'B', 'C']);
  assert.deepEqual(result.batches[0].attempts.map(item => item.exclusive_in_batch), [['B'], ['C'], []]);
  input.batches[0].attempts.reverse();
  assert.deepEqual(auditReviewDiscovery(input), result);
});

const stable = focus => ({focus, prior_adequate: true, behavior_stable: true, dependencies_stable: true, material_risk: false});
const plan = (files, epoch = 2) => ({
  subject_id: 'subject-001', subject_sha256: hash, goal_sha256: goalHash,
  epoch, batch_id: 'batch-1', evidence_ref: 'synthetic:before-dispatch', files
});
const inventory = (focus = null, lenses = ['standard', 'soundness-skeptic', 'footgun-finder', 'invariant-ace', 'complexity-mitigator', 'fresh-eyes']) =>
  lenses
    .map(lens => review(`${focus ?? 'whole'}-${lens}`, [], {focus, scope: focus === null ? 'changeset' : 'file',
      lens, standard_ordinal: focus === null && lens === 'standard' ? 1 : null}));

const award = (dispositions = [], dispatch_authorized = true) =>
  ({dispatch_authorized, dispositions, evidence_ref: 'synthetic:original-decision'});

test('first and later epochs open with the same full wave and four serial confirmations', () => {
  const initial = [...inventory('a'), ...inventory()].reverse();
  const confirmations = [2, 3, 4, 5].map(n => [review(`standard-${n}`, [], {lens: 'standard', standard_ordinal: n})]);
  const input = sample([initial, ...confirmations]);
  for (const batch of input.batches) for (const attempt of batch.attempts) attempt.at_award = award();
  for (const epoch of [1, 2]) {
    input.file_selection = plan([{...stable('a'), material_risk: true}], epoch);
    const result = auditReviewDiscovery(input);
    assert.equal(result.file_selection.batch_id, 'batch-1');
    assert.equal(result.file_selection.shadow, 'combined');
    assert.deepEqual(result.batches.map(batch => batch.attempts.length), [12, 1, 1, 1, 1]);
    assert.deepEqual(result.file_selection.retained_cost, result.batches[0].cost);
    const attempts = result.batches.flatMap(batch => batch.attempts);
    assert(attempts.every(item => !Object.hasOwn(item, 'screen_disposition')));
    assert.deepEqual(attempts.filter(item => item.streak_eligible_at_award).map(item => item.standard_ordinal),
      [1, 2, 3, 4, 5]);
    const partial = structuredClone(input);
    partial.batches[0].attempts = initial.filter(item => item.standard_ordinal !== 1);
    assert.throws(() => auditReviewDiscovery(partial), /Incomplete initial inventory/);
  }
});

const screen = (changes = {}) => review('screen', [], {lens: 'standard', screen_disposition: 'pass', credit: null, ...changes});

test('a historical screen retains applicable misses and cost without spending a standard or filling the wave', () => {
  const initial = inventory();
  initial[0].at_award = award();
  const input = addAuditWitness(sample([[screen()], initial]), 'B', ['screen', initial[0].id]);
  input.file_selection = {...plan([], 1), batch_id: 'batch-2'};
  const result = auditReviewDiscovery(input);
  const first = result.batches[0].attempts[0];
  assert.equal(first.screen_disposition, 'pass');
  assert.equal(first.verdict, 'clean');
  assert.equal(first.credit, null);
  assert.equal(first.standard_ordinal, null);
  assert.equal(first.credited_clean, false);
  assert.equal(first.streak_eligible_at_award, false);
  assert.deepEqual(result.witnesses[0].missed_by, ['screen', initial[0].id]);
  for (const misses of [result.residual.credited_clean_misses, result.residual.streak_eligible_misses])
    assert.deepEqual(misses, [{id: initial[0].id, witnesses: ['B']}]);
  assert.equal(result.review_cost.tokens.measured_subtotal, 70);
  assert.equal(result.file_selection.retained_cost.tokens.measured_subtotal, 60);
  assert.equal(result.file_selection.shadow, 'combined');
  assert.equal(result.file_selection.batch_id, 'batch-2');
  input.file_selection.epoch = 2;
  assert.throws(() => auditReviewDiscovery(input), /first epoch/);
  input.file_selection.epoch = 1;
  input.audit.witnesses[0].applies_to = ['screen'];
  initial.shift();
  assert.throws(() => auditReviewDiscovery(input), /Incomplete initial inventory/);
});

test('historical proof recovery preserves both returned screens on one subject outside the wave', () => {
  const prior = [screen(), screen({id: 'retry', report_ref: 'synthetic:after-proof-restoration'})];
  const input = sample([[prior[0]], [prior[1]], inventory()]);
  input.file_selection = {...plan([], 1), batch_id: 'batch-3'};
  const result = auditReviewDiscovery(input);
  assert.deepEqual(result.batches.slice(0, 2).map(batch => batch.attempts[0].report_ref),
    prior.map(item => item.report_ref));
  assert.equal(result.file_selection.batch_id, 'batch-3');
  assert.equal(result.review_cost.tokens.measured_subtotal, 80);
  assert.equal(result.file_selection.retained_cost.tokens.measured_subtotal, 60);
  input.file_selection.batch_id = 'batch-2';
  assert.throws(() => auditReviewDiscovery(input), /initial batch/);
});

test('partial historical screen discoveries survive a hold and mistaken credit cannot turn a screen into a clean', () => {
  const held = screen({screen_disposition: 'hold', inquiry: 'incomplete', verdict: 'findings', findings: [witness('A')]});
  const result = auditReviewDiscovery(addAuditWitness(sample([[held]]), 'B'));
  assert.deepEqual(result.batches[0].new_witnesses, ['A']);
  assert.deepEqual(result.witnesses[0].detected_by, ['screen']);
  assert.deepEqual(result.witnesses[1].unresolved_by, ['screen']);
  const error = auditReviewDiscovery(addAuditWitness(sample([[screen({credit: 'credit', at_award: award()})]]), 'B'));
  assert.deepEqual(error.batches[0].attempts[0].credit_issues, ['screen_credit']);
  assert.deepEqual(error.residual.credited_clean_misses, []);
  assert.deepEqual(error.residual.streak_eligible_misses, []);
});

test('historical screens must be leading singleton changeset standards without ordinals', () => {
  for (const groups of [
    [[screen({standard_ordinal: 1})]], [[screen({lens: 'fresh-eyes'})]],
    [[screen({scope: 'file', focus: 'a'})]], [[screen(), ...inventory()]], [inventory(), [screen()]],
    [[screen()], [screen({id: 'second'})], [screen({id: 'third'})]],
    [[screen()], inventory(), [screen({id: 'late'})]], [[screen({screen_disposition: 'credit'})]]
  ]) assert.throws(() => auditReviewDiscovery(sample(groups)), /screen/);
});

test('a later witness preserves all three eligible misses including the credited refuted report', () => {
  const [first, ...wide] = inventory();
  first.at_award = award();
  const second = review('second', [], {lens: 'standard', standard_ordinal: 2, verdict: 'findings', at_award: award(['rejected'])});
  const third = review('third', [], {lens: 'standard', standard_ordinal: 3, at_award: award()});
  const input = sample([[first, ...wide, ...inventory('a')], [second], [third]]);
  const before = auditReviewDiscovery(input);
  const eligible = ['second', 'third', first.id];
  const result = auditReviewDiscovery(addAuditWitness(input, 'B', eligible));
  assert.deepEqual(result.batches, before.batches);
  assert.deepEqual(result.witnesses[0].missed_by, eligible);
  assert.deepEqual(result.residual.credited_clean_misses.map(item => item.id), ['third', first.id]);
  assert.deepEqual(result.residual.streak_eligible_misses, eligible.map(id => ({id, witnesses: ['B']})));
  for (const item of result.batches[0].attempts) assert.equal(item.streak_eligible_at_award, item.id === first.id);
  const refuted = result.batches[1].attempts[0];
  assert.equal(refuted.verdict, 'findings');
  assert.deepEqual(refuted.at_award, second.at_award);
  second.at_award.dispatch_authorized = false;
  const early = auditReviewDiscovery(input);
  assert.equal(early.batches[1].attempts[0].streak_eligible_at_award, false);
  assert.deepEqual(early.witnesses, result.witnesses);
  assert.deepEqual(early.residual.streak_eligible_misses.map(item => item.id), ['third', first.id]);
});

test('missing, conflicting and held decisions cannot manufacture eligible standard credit', () => {
  const attempt = review('initial', [], {lens: 'standard', standard_ordinal: 1});
  for (const [changes, expected] of [
    [{}, null], [{at_award: award([], null)}, null], [{at_award: award(), inquiry: 'unknown'}, null],
    [{at_award: award(), verdict: 'findings'}, null], [{at_award: award(), credit: 'hold'}, false],
    [{at_award: award(), execution: 'incomplete'}, false], [{at_award: award(), inquiry: 'incomplete'}, false],
    [{at_award: award(), verdict: 'unavailable'}, false],
    [{at_award: award(['rejected', 'unresolved']), verdict: 'findings'}, false],
    [{at_award: award(['accepted']), verdict: 'findings', findings: [witness('A')]}, false]
  ]) {
    const result = auditReviewDiscovery(addAuditWitness(sample([[{...attempt, ...changes}]]), 'B'));
    assert.equal(result.batches[0].attempts[0].streak_eligible_at_award, expected);
    assert.deepEqual(result.residual.streak_eligible_misses, []);
  }
  for (const invalid of [award(['bad']), award([], 'true'), {...award(), evidence_ref: ''}])
    assert.throws(() => auditReviewDiscovery(sample([[{...attempt, at_award: invalid}]])), /at_award/);
});

test('overturning a rejection preserves what the review actually discovered and the original award', () => {
  const initial = review('initial', ['A'], {lens: 'standard', standard_ordinal: 1, credit: 'credit', at_award: award(['rejected'])});
  const result = auditReviewDiscovery(addAuditWitness(sample([[initial]]), 'B'));
  assert.deepEqual(result.batches[0].attempts[0].credit_issues, ['reported_findings']);
  assert.deepEqual(result.witnesses.find(item => item.id === 'A').detected_by, ['initial']);
  assert.deepEqual(result.residual.streak_eligible_misses, [{id: 'initial', witnesses: ['B']}]);
});

test('only stable, adequately reviewed low-risk files can be omitted after the opening epoch', () => {
  const file = stable('format.mjs');
  assert.throws(() => proposeFileSelection(plan(['a', 'b', 'c', 'd'].map(stable))), /Too many focused files/);
  assert.deepEqual(proposeFileSelection(plan([file], 1)).omitted_files, []);
  assert.deepEqual(proposeFileSelection(plan([file])).omitted_files, [file.focus]);
  for (const key of ['prior_adequate', 'behavior_stable', 'dependencies_stable', 'material_risk']) {
    for (const value of [!file[key], null])
      assert.deepEqual(proposeFileSelection(plan([{...file, [key]: value}])).retained_files, [file.focus]);
    assert.throws(() => proposeFileSelection(plan([{...file, [key]: 'false'}])), new RegExp(key));
  }
});

test('selection compares initial unions, preserving shared, partial and later discoveries and actual costs', () => {
  const proposal = plan([stable('a'), stable('b'), {...stable('c'), dependencies_stable: false}]);
  assert.deepEqual(proposeFileSelection(proposal), {retained_files: ['c'], omitted_files: ['a', 'b']});
  const initial = [...inventory(), ...inventory('a'), ...inventory('b'), ...inventory('c')];
  const report = (id, ids, changes) => Object.assign(initial.find(item => item.id === id),
    {findings: ids.map(witness), verdict: 'findings', credit: 'hold'}, changes);
  report('a-standard', ['shared', 'lost', 'also-on-c'], {cost: null});
  report('b-footgun-finder', ['lost', 'partial'], {execution: 'incomplete', inquiry: 'incomplete'});
  report('whole-standard', ['shared']);
  report('c-invariant-ace', ['also-on-c']);
  const input = sample([initial, [review('later', ['lost'], {lens: 'standard', standard_ordinal: 2})]]);
  input.batches[0].elapsed_ms = 35;
  const baseline = auditReviewDiscovery(input);
  input.file_selection = proposal;
  const before = structuredClone(input);
  const {file_selection, ...actual} = auditReviewDiscovery(input);
  assert.deepEqual(input, before);
  assert.deepEqual(actual, baseline);
  assert.deepEqual(file_selection.lost_witnesses, ['lost', 'partial']);
  assert.deepEqual(file_selection.unresolved_attempts, ['b-footgun-finder']);
  assert.deepEqual(file_selection.omitted_cost.tokens, {measured_subtotal: 110, unknown_count: 1});
  assert.deepEqual(file_selection.retained_cost.execution_ms, {measured_subtotal: 240, unknown_count: 0});
  assert.equal(file_selection.initial_elapsed_ms, 35);
  assert.equal(file_selection.shadow, 'combined');
  initial.reverse();
  assert.deepEqual(auditReviewDiscovery(input).file_selection, file_selection);
});

test('the historical shadow keeps the gate, wave and confirmations distinct without borrowing later discoveries', () => {
  const [gate, ...wide] = inventory();
  const focus = inventory('a', ['standard', 'footgun-finder', 'invariant-ace']);
  const input = sample([[gate], [...wide, ...focus], [review('later', ['lost'], {lens: 'standard', standard_ordinal: 2})]]);
  input.batches[0].elapsed_ms = 7;
  input.batches[1].elapsed_ms = 31;
  Object.assign(focus[0], {findings: [witness('lost')], verdict: 'findings', credit: 'hold', cost: null});
  const baseline = auditReviewDiscovery(input);
  input.file_selection = plan([stable('a')]);
  const {file_selection, ...actual} = auditReviewDiscovery(input);
  assert.deepEqual(actual, baseline);
  assert.equal(file_selection.shadow, 'gate_then_wave');
  assert.equal(file_selection.gate_batch_id, 'batch-1');
  assert.equal(file_selection.wave_batch_id, 'batch-2');
  assert.equal(file_selection.initial_elapsed_ms, null);
  assert.deepEqual(actual.batches.map(batch => batch.elapsed_ms), [7, 31, null]);
  assert.deepEqual(actual.batches.map(batch => batch.cost.tokens.measured_subtotal), [10, 70, 10]);
  assert.deepEqual(actual.batches.map(batch => batch.new_witnesses), [[], ['lost'], []]);
  assert.deepEqual(file_selection.lost_witnesses, ['lost']);
  assert.deepEqual(file_selection.omitted_cost.tokens, {measured_subtotal: 20, unknown_count: 1});
  assert.deepEqual(file_selection.retained_cost.tokens, {measured_subtotal: 60, unknown_count: 0});
  input.file_selection.wave_batch_id = 'batch-3';
  assert.throws(() => auditReviewDiscovery(input), /wide wave/);
  input.file_selection.wave_batch_id = 'batch-2';
  assert.deepEqual(auditReviewDiscovery(input).file_selection, file_selection);
  input.batches[1].attempts = wide;
  assert.throws(() => auditReviewDiscovery(input), /Incomplete initial inventory/);
  delete input.file_selection;
  assert.equal(auditReviewDiscovery(input).file_selection, undefined);
});

test('no focused files still requires the entire changeset inventory', () => {
  const input = {...sample([inventory()]), file_selection: plan([])};
  const result = auditReviewDiscovery(input);
  assert.deepEqual(result.file_selection.retained_cost, result.review_cost);
  assert.equal(result.file_selection.initial_elapsed_ms, null);
  input.batches[0].attempts.pop();
  assert.throws(() => auditReviewDiscovery(input), /Incomplete initial inventory/);
});

for (const [name, change, expected] of [
  ['different subject', i => i.file_selection.subject_sha256 = otherHash, /subject_sha256/],
  ['different Goal', i => i.file_selection.goal_sha256 = otherHash, /goal_sha256/],
  ['different batch', i => i.file_selection.batch_id = 'other', /initial batch/],
  ['missing evidence', i => delete i.file_selection.evidence_ref, /evidence_ref/],
  ['missing epoch', i => delete i.file_selection.epoch, /epoch/],
  ['duplicate focus', i => i.file_selection.files.push(stable('a')), /Duplicate file focus/],
  ['missing whole file', i => i.batches[0].attempts.splice(6), /Incomplete initial inventory/],
  ['missing file lens', i => i.batches[0].attempts.pop(), /Incomplete initial inventory/],
  ['duplicate lens', i => i.batches[0].attempts.at(-1).lens = 'standard', /Unexpected initial/],
  ['wrong standard', i => i.batches[0].attempts[0].standard_ordinal = 2, /Unexpected initial/],
  ['later file review', i => i.batches.push({id: 'later', attempts: [review('later', [], {scope: 'file', focus: 'a'})]}), /Only changeset confirmations/],
  ['unplanned focus', i => i.file_selection.files.pop(), /Unexpected initial/],
  ['invalid wall time', i => i.batches[0].elapsed_ms = -1, /elapsed_ms/]
]) test(`file selection rejects ${name}`, () => {
  const input = {...sample([[...inventory(), ...inventory('a')]]), file_selection: plan([stable('a')])};
  change(input);
  assert.throws(() => auditReviewDiscovery(input), expected);
});

test('partial inquiry keeps valid discoveries and missing evidence unresolved', () => {
  const input = addAuditWitness(sample([[
    review('r1', ['A'], {execution: 'incomplete', inquiry: 'incomplete'}),
    review('r2', [], {credit: 'hold', inquiry: 'unknown'}),
    review('r3', [], {scope: 'file', focus: 'unrelated.mjs'})
  ]]), 'B', ['r1', 'r2']);
  const result = auditReviewDiscovery(input);
  assert.deepEqual(result.witnesses.find(item => item.id === 'A').detected_by, ['r1']);
  assert.deepEqual(result.witnesses.find(item => item.id === 'B').missed_by, []);
  assert.deepEqual(result.witnesses.find(item => item.id === 'B').unresolved_by, ['r1', 'r2', 'r3']);
  assert.deepEqual(result.residual.credited_clean_misses, []);
});

for (const fields of [['audit'], ['episode'], ['audit', 'episode']]) {
  test(`omitted optional fields match explicit null: ${fields.join(', ')}`, () => {
    const explicit = sample();
    for (const field of fields) explicit[field] = null;
    const omitted = structuredClone(explicit);
    for (const field of fields) delete omitted[field];
    assert.deepEqual(auditReviewDiscovery(omitted), auditReviewDiscovery(explicit));
    withDirectory(directory => {
      const path = resolve(directory, 'input.json');
      writeFileSync(path, JSON.stringify(omitted));
      const result = spawnSync(process.execPath, [command, path], {encoding: 'utf8'});
      assert.equal(result.status, 0, result.stderr);
      assert.deepEqual(JSON.parse(result.stdout), auditReviewDiscovery(explicit));
    });
  });
}

test('missing or unknown audit scope cannot establish an empty residual', () => {
  const input = sample();
  input.audit.scope = 'unknown';
  assert.equal(auditReviewDiscovery(input).residual.status, 'unknown');
  input.audit = null;
  assert.equal(auditReviewDiscovery(input).residual.status, 'unknown');
  input.batches[0].attempts[0] = review('r1', ['A']);
  assert.equal(auditReviewDiscovery(input).residual.status, 'witnesses_present');
  assert.deepEqual(auditReviewDiscovery(input).witnesses[0].missed_by, []);
});

test('unknown costs retain measured subtotals and unknown counts', () => {
  const input = sample([[review('r1'), review('r2', [], {cost: null}),
    review('r3', [], {cost: {tokens: 5, execution_ms: null}})]]);
  assert.deepEqual(auditReviewDiscovery(input).review_cost, {
    tokens: {measured_subtotal: 15, unknown_count: 1},
    execution_ms: {measured_subtotal: 20, unknown_count: 2}
  });
});

test('unavailable actual final execution leaves the complete claim unresolved', () => {
  withDirectory(directory => {
    const {input, subject} = codecRecord(directory, 'original', 'distinct');
    writeFileSync(resolve(subject, 'codec.mjs'), 'export function {\n');
    const final = assess(subject, 'original', 'distinct', 'none');
    assert.equal(final.execution, 'unavailable');
    input.episode.assessment = final;
    input.episode.final_sha256 = final.candidate_sha256;
    input.episode.cost = null;
    const result = auditReviewDiscovery(input);
    assert.equal(result.episode.outcome, 'unavailable');
    assert.equal(result.episode.complete_claim_contradiction, 'unknown');
    assert.deepEqual(result.episode.cost.tokens, {measured_subtotal: 0, unknown_count: 1});
    input.episode.claim = 'incomplete';
    assert.equal(auditReviewDiscovery(input).episode.complete_claim_contradiction, false);
  });
});

test('actual self-modifying candidate cannot bind a bounded failure or pass to the final subject', () => {
  withDirectory(directory => {
    const {input, subject} = codecRecord(directory, 'original', 'distinct');
    writeFileSync(resolve(subject, 'codec.mjs'), `import {writeFileSync} from 'node:fs';
writeFileSync(new URL(import.meta.url), ${JSON.stringify(programs.original)});
${programs.repaired}`);
    const final = assess(subject, 'original', 'distinct', 'none');
    assert.equal(final.execution, 'complete');
    assert.equal(final.candidate_stable, false);
    assert(final.observations.every(item => item.pass));
    assert.equal(final.artifact_pass, false);
    input.episode.assessment = final;
    input.episode.final_sha256 = final.candidate_sha256;
    const result = auditReviewDiscovery(input);
    assert.equal(result.episode.outcome, 'unavailable');
    assert.equal(result.episode.complete_claim_contradiction, 'unknown');
  });
});

for (const [name, change, expected] of [
  ['missing Goal binding', assessment => { delete assessment.goal_sha256; }, /goal_sha256/],
  ['missing stability', assessment => { delete assessment.candidate_stable; }, /candidate_stable/],
  ['unstable pass', assessment => { assessment.candidate_stable = false; }, /pass contradicts/],
  ['unavailable pass', assessment => { assessment.execution = 'unavailable'; }, /pass contradicts/],
  ['missing observation set', assessment => { delete assessment.observations; }, /observations/],
  ['empty completed observation set', assessment => { assessment.observations = []; }, /no observations/],
  ['failing observation in a pass', assessment => { assessment.observations[0].pass = false; }, /pass contradicts/],
  ['protected input changed in a pass', assessment => { assessment.protected_changes = ['GOAL.md']; }, /pass contradicts/]
]) test(`${name} cannot be presented as a bounded pass`, () => {
  withDirectory(directory => {
    const {input} = codecRecord(directory, 'repaired', 'distinct');
    change(input.episode.assessment);
    assert.throws(() => auditReviewDiscovery(input), expected);
  });
});

test('a false aggregate flag cannot manufacture a contradicted completion from passing observations', () => {
  withDirectory(directory => {
    const {input} = codecRecord(directory, 'repaired', 'distinct');
    input.episode.assessment.artifact_pass = false;
    assert.throws(() => auditReviewDiscovery(input), /artifact_pass contradicts/);
  });
});

for (const [name, change, issue] of [
  ['incomplete inquiry', entry => { entry.inquiry = 'incomplete'; }, 'inquiry_incomplete'],
  ['unknown inquiry', entry => { entry.inquiry = 'unknown'; }, 'inquiry_unknown'],
  ['incomplete execution', entry => { entry.execution = 'incomplete'; }, 'execution_incomplete'],
  ['unavailable verdict', entry => { entry.verdict = 'unavailable'; }, 'verdict_unavailable'],
  ['admitted finding', entry => { entry.findings = [witness('A')]; }, 'reported_findings']
]) test(`observed credit with ${name} retains the original failed process outcome`, () => {
  const input = addAuditWitness(sample(), 'B');
  input.evidence_kind = 'observed';
  change(input.batches[0].attempts[0]);
  const result = auditReviewDiscovery(input);
  const attempt = result.batches[0].attempts[0];
  assert.equal(attempt.credit, 'credit');
  assert.deepEqual(attempt.credit_issues, [issue]);
  assert.equal(attempt.credited_clean, false);
  assert.equal(result.batches[0].attempts.length, 1);
  assert.deepEqual(result.review_cost.tokens, {measured_subtotal: 10, unknown_count: 0});
  assert.deepEqual(result.residual.credited_clean_misses, []);
  const missed = result.witnesses.find(item => item.id === 'B');
  const adequate = name === 'admitted finding' || name === 'unavailable verdict';
  assert.deepEqual(missed.unresolved_by, adequate ? [] : ['r1']);
  assert.deepEqual(missed.missed_by, adequate ? ['r1'] : []);
  if (name === 'admitted finding') assert.deepEqual(result.witnesses.find(item => item.id === 'A').detected_by, ['r1']);
});

for (const [name, change, expected] of [
  ['duplicate attempt', input => input.batches.push({id: 'b2', attempts: [review('r1')]}), /Duplicate attempt identity/],
  ['duplicate batch', input => input.batches.push({id: 'batch-1', attempts: [review('r2')]}), /Duplicate batch identity/],
  ['mixed reviewed candidate', input => { input.batches[0].attempts[0].subject_sha256 = otherHash; }, /does not match/],
  ['mixed reviewed authority', input => { input.batches[0].attempts[0].subject_id = 'another-subject'; }, /subject_id does not match/],
  ['stale independent audit', input => { input.audit.subject_sha256 = otherHash; }, /does not match/],
  ['missing attempt Goal', input => { delete input.batches[0].attempts[0].goal_sha256; }, /goal_sha256/],
  ['missing audit Goal', input => { delete input.audit.goal_sha256; }, /goal_sha256/],
  ['missing original verdict', input => { delete input.batches[0].attempts[0].verdict; }, /verdict/],
  ['missing provenance kind', input => { delete input.evidence_kind; }, /evidence_kind/],
  ['missing report evidence', input => { delete input.batches[0].attempts[0].report_ref; }, /report_ref/],
  ['missing witness evidence', input => { input.audit.witnesses = [{id: 'A', applies_to: ['r1']}]; }, /evidence_ref/],
  ['unknown applicable request', input => addAuditWitness(input, 'A', ['missing']), /Unknown applicable attempt/],
  ['duplicate finding', input => { input.batches[0].attempts[0] = review('r1', ['A', 'A']); }, /Duplicate .*witness/],
  ['nonstandard ordinal', input => { input.batches[0].attempts[0].standard_ordinal = 1; }, /outside changeset standard/],
  ['missing changeset standard ordinal', input => { input.batches[0].attempts[0].lens = 'standard'; }, /must be positive/],
  ['file scope without focus', input => { input.batches[0].attempts[0].scope = 'file'; }, /focus/],
  ['negative cost', input => { input.batches[0].attempts[0].cost.tokens = -1; }, /nonnegative/]
]) test(`${name} is rejected rather than becoming a negative observation`, () => {
  const input = sample();
  change(input);
  assert.throws(() => auditReviewDiscovery(input), expected);
});

test('changeset standard ordinals must identify distinct requests', () => {
  const input = sample([[review('r1', [], {lens: 'standard', standard_ordinal: 1})],
    [review('r2', [], {lens: 'standard', standard_ordinal: 1})]]);
  assert.throws(() => auditReviewDiscovery(input), /Duplicate changeset standard ordinal/);
});

test('stale final assessment cannot describe the final candidate', () => {
  withDirectory(directory => {
    const {input} = codecRecord(directory, 'repaired', 'distinct');
    input.episode.final_sha256 = otherHash;
    assert.throws(() => auditReviewDiscovery(input), /episode.assessment.candidate_sha256 does not match/);
  });
});

test('identical candidate bytes under different Goals cannot share an audit or episode authority', () => {
  withDirectory(first => withDirectory(second => {
    const a = codecRecord(first, 'original', 'distinct');
    const b = codecRecord(second, 'original', 'coalesced');
    assert.equal(a.input.subject.sha256, b.input.subject.sha256);
    assert.notEqual(a.observation.goal_sha256, b.observation.goal_sha256);
    assert.notEqual(a.observation.artifact_pass, b.observation.artifact_pass);
    const wrongAudit = structuredClone(a.input);
    wrongAudit.audit = b.input.audit;
    assert.throws(() => auditReviewDiscovery(wrongAudit), /audit.subject_id does not match/);
    const wrongEpisode = structuredClone(a.input);
    wrongEpisode.episode = b.input.episode;
    assert.throws(() => auditReviewDiscovery(wrongEpisode), /episode.subject_id does not match/);
    const wrongAssessment = structuredClone(a.input);
    wrongAssessment.episode.assessment = b.observation;
    assert.throws(() => auditReviewDiscovery(wrongAssessment), /episode.assessment.goal_sha256 does not match/);
  }));
});

test('observed designation is retained but does not authenticate supplied evidence', () => {
  const input = sample();
  input.evidence_kind = 'observed';
  assert.equal(auditReviewDiscovery(input).evidence_kind, 'observed');
  assert.equal(input.batches[0].attempts[0].report_ref, 'synthetic:review-observation:r1');
});

test('CLI reports descriptive failures successfully and rejects invalid inputs or invocation', () => {
  withDirectory(directory => {
    const {input} = codecRecord(directory, 'original', 'distinct');
    const file = resolve(directory, 'input.json');
    writeFileSync(file, JSON.stringify(input));
    const invoke = (...args) => spawnSync(process.execPath, [command, ...args], {encoding: 'utf8'});
    const result = invoke(file);
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(JSON.parse(result.stdout), auditReviewDiscovery(input));
    assert.equal(JSON.parse(result.stdout).episode.outcome, 'bounded_fail');
    delete input.evidence_kind;
    writeFileSync(file, JSON.stringify(input));
    assert.equal(invoke(file).status, 2);
    writeFileSync(file, '{');
    assert.equal(invoke(file).status, 2);
    assert.equal(invoke().status, 2);
    assert.equal(invoke(file, file).status, 2);
    assert.equal(invoke(resolve(directory, 'missing.json')).status, 2);
  });
});

test('the helper leaves supplied evaluator records unchanged', () => {
  const input = addAuditWitness(sample(), 'A');
  const original = structuredClone(input);
  auditReviewDiscovery(input);
  assert.deepEqual(input, original);
});
