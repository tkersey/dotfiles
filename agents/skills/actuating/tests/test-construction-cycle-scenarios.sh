#!/bin/sh
set -eu
skill_root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
node --input-type=module - "$skill_root" <<'JS'
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {isDeepStrictEqual} from 'node:util';

const read = path => JSON.parse(readFileSync(process.argv[2] + '/' + path, 'utf8'));
const policy = read('references/review-contract.json');
const fixture = read('tests/fixtures/construction-cycle-scenarios.json');
assert.equal(fixture.schema, 'actuating-adaptive-funnel-scenarios/v2');
const required = policy.standard_convergence.required_consecutive_clean_attempts;
const standard = {scope:'changeset', focus:null, role:'standard', lens:'standard'};

function wideWave({focused_files, epoch, stability_filter = []}) {
  const slots = new Map();
  const {maximum_files, lenses} = policy.focused_file_reviews;
  assert(focused_files.length <= maximum_files);
  for (const {name, role} of policy.required_lenses) {
    if (role === 'auxiliary') slots.set('changeset:' + name, {scope:'changeset', focus:null, role, lens:name});
  }
  focused_files.forEach((focus, i) => {
    const prior = stability_filter.find(f => f.head_path === (focus.head_path ?? focus.base_path));
    if (epoch > 1 && prior?.prior_adequate === true && prior.behavior_stable === true &&
        prior.dependencies_stable === true && prior.material_risk === false) return;
    for (const lens of lenses) {
      const {role} = policy.required_lenses.find(l => l.name === lens);
      slots.set('file:' + i + ':' + lens, {scope:'file', focus, role, lens});
    }
  });
  return slots;
}

function observe(events, overrides = {}) {
  const input = {...fixture.defaults, ...overrides};
  const target = Math.max(required, input.requested_cleans ?? 0);
  const proofCurrent = input.proof?.head === input.head && input.proof?.status === 'passed';
  const wide = wideWave(input);
  const owed = new Set(wide.keys());
  const unfinished = new Set(wide.keys());
  const attempts = new Map();
  const active = new Set();
  const capacity = new Set();
  const selected = [...new Set([...wide.values()].map(entry => entry.focus).filter(Boolean))];
  const context = {head:input.head, focused_files:selected, required_consecutive_clean_attempts:target};
  let passed = false, invalid = false, superseding = false, cleans = 0;

  for (const event of events) {
    if (event.resume) {
      assert.deepEqual(event.resume, context, 'changed review context');
      continue;
    }
    if (event.supersede) {
      assert(invalid && passed && capacity.size && !input.must_finish, 'cannot supersede');
      superseding = true;
      continue;
    }
    const {id, slot} = event;
    if (event.dispatch) {
      assert(proofCurrent, 'unproved head');
      assert(input.scheduling !== 'serial' || !active.size, 'serial review still active');
      assert(id && !attempts.has(id), 'missing or duplicate attempt');
      const due = invalid ? unfinished : owed;
      const needWave = passed && due.size > 0;
      const permitted = needWave ? due.has(slot) : !invalid && cleans < target && slot === 'standard:' + (cleans + 1);
      assert(permitted && !active.has(slot) && !superseding, 'dispatch out of order: ' + slot);
      if (needWave) unfinished.add(slot);
      capacity.delete(slot);
      attempts.set(id, {slot, assignment:needWave ? wide.get(slot) : standard});
      active.add(slot);
      continue;
    }
    const attempt = attempts.get(id);
    assert(attempt, 'unknown attempt');
    if (event.terminal) {
      if (attempt.result) assert.deepEqual(event.terminal, attempt.result, 'conflicting replay');
      attempt.result = event.terminal;
      continue;
    }
    assert(event.fold && attempt.result, 'fold before terminal');
    if (attempt.folded) continue;
    attempt.folded = true;
    active.delete(attempt.slot);
    const r = attempt.result;
    const {scope, focus, role, lens} = r;
    if (r.findings.some(f => f.authority === 'entailed' && f.applicability === 'current')) {
      invalid = true;
      cleans = 0;
    }
    if (r.id !== id || r.head !== input.head || r.slot !== attempt.slot ||
        !isDeepStrictEqual({scope, focus, role, lens}, attempt.assignment)) continue;
    if (wide.has(r.slot) && r.execution_failure === 'capacity') capacity.add(r.slot);
    if (!['clean', 'findings'].includes(r.verdict)) continue;
    unfinished.delete(r.slot);
    capacity.delete(r.slot);
    if (invalid || r.credit_disposition !== 'credit') continue;
    if (attempt.assignment === standard) {
      if (r.complete_patch_observed !== true) continue;
      passed = true;
      cleans++;
    } else {
      owed.delete(r.slot);
    }
  }

  const folded = !active.size && input.sources.every(s => s.status !== 'unfolded');
  const ready = input.sources.every(s => !s.required || ['folded', 'non-current'].includes(s.status));
  const superseded = superseding && isDeepStrictEqual(input.incomplete_slots?.slice().sort(), [...unfinished].sort());
  const closed = invalid && folded && (!passed || !unfinished.size || superseded);
  const converged = !invalid && folded && !owed.size && cleans === target;
  const open = attempts.size > 0 && !closed && !converged;
  return {
    epoch_open:open,
    mutable:['implement', 'review-closeout', 'bare'].includes(input.route) && !open && folded,
    complete:['review-closeout', 'bare'].includes(input.route) && converged && proofCurrent && ready,
    wide_wave_unlocked:passed,
    clean_standards:cleans,
  };
}

const {standards:[first, second, third], auxiliaries, file_reviews, hold, defect, blocked, refuted, stable} = fixture;
const dispatch = ({id, slot}) => ({dispatch:true, id, slot});
const terminal = r => ({id:r.id, terminal:{...fixture.clean, ...r}});
const fold = ({id}) => ({fold:true, id});
const finish = r => [terminal(r), fold(r)];
const run = r => [dispatch(r), ...finish(r)];
const parallel = requests => [...requests.map(dispatch), ...requests.flatMap(finish)];
const repeat = r => ({...r, id:r.id + '-recovery'});
const gate = run(first);
const wave = [...gate, ...parallel([...auxiliaries, ...file_reviews])];
const confirmation = run({...second, ...refuted});
const confirm = [...wave, ...confirmation];
const full = [...confirm, ...run(third)];
const noFiles = {focused_files:[]};
const frozen = {epoch_open:true, mutable:false, complete:false, wide_wave_unlocked:false, clean_standards:0};
const passed = {...frozen, wide_wave_unlocked:true, clean_standards:1};
const failed = {...frozen, epoch_open:false, mutable:true};
const complete = {...failed, complete:true, wide_wave_unlocked:true, clean_standards:3};
const outOfOrder = (events, input) => assert.throws(() => observe(events, input), /dispatch out of order/);

assert.deepEqual(observe([], {route:'analyze'}), {...frozen, epoch_open:false});
assert.deepEqual(observe([dispatch(first)]), frozen);
assert.throws(() => observe(full, {proof:{head:'h0', status:'passed'}}), /unproved head/);
assert.deepEqual(observe(run({...first, ...defect})), failed);
outOfOrder([...run({...first, ...defect}), dispatch(auxiliaries[0])]);
assert.deepEqual(observe(run({...first, complete_patch_observed:false})), frozen);
const held = run({...first, ...hold, complete_patch_observed:false});
assert.deepEqual(observe(held), frozen);
outOfOrder([...held, dispatch(auxiliaries[0])]);
assert.deepEqual(observe([...held, ...run(repeat(first))]), passed);
assert.deepEqual(observe(gate), passed);
assert.deepEqual(observe(run({...first, ...refuted})), passed);
assert.deepEqual(observe(wave), passed);
assert.deepEqual(observe(full), complete);
assert.equal(observe(full, {requested_cleans:4}).complete, false);
assert.equal(observe([...full, ...run({...third, id:'std-4', slot:'standard:4'})], {requested_cleans:4}).complete, true);
assert.equal(observe(full, {sources:[{required:true, status:'missing'}]}).complete, false);
assert.equal(observe(full, {sources:[{required:true, status:'unfolded'}]}).mutable, false);

const serial = {...noFiles, scheduling:'serial'};
const serialized = [...gate, ...auxiliaries.flatMap(run), ...confirmation, ...run(third)];
assert.deepEqual(observe(serialized, serial), complete);
assert.throws(() => observe(full, {scheduling:'serial'}), /serial/);
const [a, ...others] = auxiliaries;
outOfOrder([...gate, dispatch(a), dispatch(repeat(a))]);
const beforeGateFold = [dispatch(first), terminal(first), dispatch(a), fold(first), ...finish(a)];
outOfOrder([...beforeGateFold, ...parallel([...others, ...file_reviews]), ...confirmation, ...run(third)]);
const beforeFileFold = [...gate, ...parallel([...auxiliaries, ...file_reviews.slice(1)])];
const file = file_reviews[0];
outOfOrder([...beforeFileFold, dispatch(file), terminal(file), dispatch(second), fold(file), ...finish(second), ...run(third)]);
outOfOrder([...wave, dispatch(second), dispatch(third), ...finish(second), ...finish(third)]);
outOfOrder([...wave, ...run({...second, ...hold}), dispatch(third), ...run(repeat(second)), ...finish(third)]);
for (const change of [{lens:'invariant-ace'}, {focus:{...file.focus, base_path:'src/b.js'}}, {role:'auxiliary'}, {scope:'changeset'}, hold]) {
  const gap = [...beforeFileFold, ...run({...file, ...change})];
  outOfOrder([...gap, dispatch(second)]);
  assert.deepEqual(observe([...gap, ...run(repeat(file)), ...run(second), ...run(third)]), complete);
}

const two = {...passed, clean_standards:2};
assert.deepEqual(observe([...confirm, ...finish({...second, ...refuted})]), two);
assert.throws(() => observe([...confirm, terminal(second)]), /conflicting replay/);
assert.throws(() => observe([...confirm, dispatch({...third, id:second.id})]), /duplicate attempt/);
for (const mismatch of [{id:second.id}, {slot:second.slot}]) {
  const result = terminal({...third, ...mismatch});
  assert.deepEqual(observe([...confirm, dispatch(third), {...result, id:third.id}, fold(third)]), two);
}
assert.deepEqual(observe([...confirm, dispatch(third), terminal(third)]), two);
for (const change of [{head:'h0'}, {complete_patch_observed:undefined}, {credit_disposition:undefined}, hold]) {
  const gap = [...confirm, ...run({...third, ...change})];
  assert.deepEqual(observe(gap), two);
  assert.deepEqual(observe([...gap, ...run(repeat(third))]), complete);
}

const auxOnly = [...gate, ...auxiliaries.flatMap(run)];
const later = {epoch:2, stability_filter:[stable]};
const resume = {resume:{head:'h1', focused_files:[], required_consecutive_clean_attempts:3}};
assert.deepEqual(observe([...gate, resume], later), passed);
assert.throws(() => observe([...gate, resume]), /changed review context/);
assert.throws(() => observe([...gate, resume], {...later, requested_cleans:5}), /changed review context/);
const callerChanged = {...later, stability_filter:[{...stable, dependencies_stable:false}]};
assert.throws(() => observe([...gate, resume], callerChanged), /changed review context/);
outOfOrder([...auxOnly, dispatch(second)], callerChanged);
assert.deepEqual(observe(full, callerChanged), complete);
assert.deepEqual(observe([...auxOnly, ...run(second), ...run(third)], later), complete);
outOfOrder([...auxOnly, dispatch(second)], {...later, epoch:1});
for (const key of ['prior_adequate', 'behavior_stable', 'dependencies_stable', 'material_risk']) {
  const uncertain = {...later, stability_filter:[{...stable, [key]:null}]};
  assert.deepEqual(observe(full, uncertain), complete);
  outOfOrder([...auxOnly, dispatch(second)], uncertain);
}

for (let mask = 0; mask < 2 ** auxiliaries.length; mask++) {
  const done = auxiliaries.filter((r, i) => mask & (1 << i));
  const pending = auxiliaries.filter(r => !done.includes(r));
  const prefix = [...gate, ...done.flatMap(run)];
  if (pending.length) outOfOrder([...prefix, dispatch(second)], noFiles);
  for (const r of done) outOfOrder([...prefix, dispatch(repeat(r))], noFiles);
  for (const next of pending) {
    const launched = [next, ...pending.filter(r => r !== next)];
    const events = [...prefix, ...launched.map(dispatch), ...launched.reverse().flatMap(finish), ...confirmation, ...run(third)];
    assert.deepEqual(observe(events, noFiles), complete);
  }
}

const rejected = {...failed, wide_wave_unlocked:true};
assert.deepEqual(observe([...wave, ...run({...second, ...hold, ...defect})]), rejected);
outOfOrder([...wave, ...run({...second, ...defect}), dispatch(third)]);
const [live, queued, last, missing] = others;
const invalidated = [...gate, dispatch(live), ...run({...a, ...defect})];
assert.deepEqual(observe(invalidated, noFiles), {...frozen, wide_wave_unlocked:true});
assert.deepEqual(observe([...invalidated, ...finish(live), ...[queued, last, missing].flatMap(run)], noFiles), rejected);
const heldRetry = [...gate, ...run({...missing, ...hold}), dispatch(repeat(missing)),
  ...run({...a, ...defect}), ...[live, queued, last].flatMap(run), ...finish({...repeat(missing), ...blocked})];
const mustFinish = {...noFiles, must_finish:true};
assert.equal(observe(heldRetry, mustFinish).mutable, false);
assert.deepEqual(observe([...heldRetry, ...run(repeat(repeat(missing)))], mustFinish), rejected);
const stalled = [...invalidated, ...run(queued), ...run(last), ...run({...missing, ...blocked})];
const supersede = {supersede:true};
const retain = {...noFiles, incomplete_slots:[missing.slot]};
assert.throws(() => observe([...invalidated, supersede], retain), /cannot supersede/);
assert.throws(() => observe([...stalled, supersede], {...retain, must_finish:true}), /cannot supersede/);
assert.throws(() => observe([...stalled, supersede, dispatch(repeat(missing))], retain), /dispatch out of order/);
assert.equal(observe([...stalled, ...finish(live)], retain).mutable, false);
assert.equal(observe([...stalled, supersede], retain).mutable, false);
assert.equal(observe([...stalled, supersede, terminal(live)], retain).mutable, false);
const drained = [...stalled, supersede, ...finish(live)];
assert.equal(observe(drained, noFiles).mutable, false);
assert.deepEqual(observe(drained, retain), rejected);

console.log('actuating: Adaptive Funnel dispatch, recovery, convergence and supersession scenarios passed');
JS
