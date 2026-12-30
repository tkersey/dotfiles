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
assert.equal(fixture.schema, 'actuating-review-cycle-scenarios/v3');
const cap = policy.pre_epoch_screen.maximum_attempts;
assert.equal(cap, 2);
const required = policy.standard_convergence.required_consecutive_clean_attempts;
const standard = {scope:'changeset', focus:null, role:'standard', lens:'standard'};

function initialWave({focused_files}) {
  const slots = new Map([['standard:1', standard]]);
  const {maximum_files, lenses} = policy.focused_file_reviews;
  assert(focused_files.length <= maximum_files);
  for (const {name, role} of policy.required_lenses) {
    if (role === 'auxiliary') slots.set('changeset:' + name, {scope:'changeset', focus:null, role, lens:name});
  }
  focused_files.forEach((focus, i) => {
    for (const lens of lenses) {
      const {role} = policy.required_lenses.find(l => l.name === lens);
      slots.set('file:' + i + ':' + lens, {scope:'file', focus, role, lens});
    }
  });
  return slots;
}

function observe(events, overrides = {}) {
  const input = {...fixture.defaults, ...overrides};
  assert(Number.isSafeInteger(input.epoch) && input.epoch >= 1, 'unknown epoch history');
  const native = ['codex', 'claude'].includes(input.execution_mode);
  const instructionsAllowed = (assignment, event) =>
    assignment !== standard || !native || !Object.hasOwn(event, 'custom_instructions');
  const target = Math.max(required, input.requested_cleans ?? 0);
  let {head, proof} = input;
  const proofCurrent = () => proof?.head === head && proof?.status === 'passed';
  const wide = initialWave(input);
  const owed = new Set(wide.keys());
  const unfinished = new Set(wide.keys());
  const attempts = new Map();
  const active = new Set();
  const capacity = new Set();
  const selected = [...new Set([...wide.values()].map(entry => entry.focus).filter(Boolean))];
  const context = {required_consecutive_clean_attempts:target};
  let screening = input.epoch === 1 ? 'due' : 'ready', screens = 0;
  let counted = false, opened = false, invalid = false, superseding = false, cleans = 0;

  for (const event of events) {
    if (event.change) {
      assert(!opened && !active.size && ['ready','rejected'].includes(screening) && event.change.head !== head, 'cannot change head');
      ({head, proof} = event.change);
      screening = input.epoch > 1 || screens === cap ? 'ready' : 'due';
      continue;
    }
    if (event.resume) {
      const phase = opened ? 'epoch' : 'screen';
      assert.deepEqual(event.resume, {head, phase, ...context, focused_files:opened ? selected : []}, 'changed review context');
      continue;
    }
    if (event.supersede) {
      assert(invalid && opened && capacity.size && !input.must_finish, 'cannot supersede');
      superseding = true;
      continue;
    }
    const {id, slot} = event;
    if (event.dispatch) {
      assert(proofCurrent(), 'unproved head');
      assert(input.scheduling !== 'serial' || !active.size, 'serial review still active');
      assert(id && !attempts.has(id), 'missing or duplicate attempt');
      if (slot === 'screen') {
        const permitted = event.recovery ? screening === 'held' : screening === 'due' && screens < cap;
        assert(!opened && permitted, 'dispatch out of order: screen');
        assert(instructionsAllowed(standard, event), 'custom native standard prompt');
        if (!event.recovery) counted = false;
        screening = 'active';
        attempts.set(id, {slot, assignment:standard});
        active.add(slot);
        continue;
      }
      const due = invalid ? unfinished : owed;
      const needWave = due.size > 0;
      const permitted = needWave ? due.has(slot) : !invalid && cleans < target && slot === 'standard:' + (cleans + 1);
      assert(screening === 'ready' && permitted && !active.has(slot) && !superseding, 'dispatch out of order: ' + slot);
      const assignment = needWave ? wide.get(slot) : standard;
      assert(instructionsAllowed(assignment, event), 'custom native standard prompt');
      opened = true;
      if (needWave) unfinished.add(slot);
      capacity.delete(slot);
      attempts.set(id, {slot, assignment});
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
    const violation = r.findings.some(f => f.authority === 'entailed' && f.applicability === 'current');
    const matches = r.id === id && r.head === head && r.slot === attempt.slot &&
      isDeepStrictEqual({scope, focus, role, lens}, attempt.assignment) &&
      instructionsAllowed(attempt.assignment, r);
    if (attempt.slot === 'screen') {
      const returned = matches && ['clean','findings'].includes(r.verdict);
      if (returned && !counted) {
        counted = true;
        screens++;
      }
      const pass = r.screen_disposition === 'pass' && r.complete_patch_observed === true;
      screening = violation ? 'rejected' : returned && (pass || screens === cap) ? 'ready' : 'held';
      continue;
    }
    if (violation) {
      invalid = true;
      cleans = 0;
    }
    if (!matches) continue;
    if (wide.has(r.slot) && r.execution_failure === 'capacity') capacity.add(r.slot);
    if (!['clean', 'findings'].includes(r.verdict)) continue;
    unfinished.delete(r.slot);
    capacity.delete(r.slot);
    if (invalid || r.credit_disposition !== 'credit') continue;
    if (attempt.assignment === standard) {
      if (r.complete_patch_observed !== true) continue;
      cleans++;
    }
    owed.delete(r.slot);
  }

  const folded = !active.size && input.sources.every(s => s.status !== 'unfolded');
  const ready = input.sources.every(s => !s.required || ['folded', 'non-current'].includes(s.status));
  const superseded = superseding && isDeepStrictEqual(input.incomplete_slots?.slice().sort(), [...unfinished].sort());
  const closed = invalid && folded && (!unfinished.size || superseded);
  const converged = !invalid && folded && !owed.size && cleans === target;
  const open = opened && !closed && !converged;
  return {
    epoch_open:open,
    mutable:['implement', 'review-closeout', 'bare'].includes(input.route) && !open && folded && screening !== 'held',
    complete:['review-closeout', 'bare'].includes(input.route) && converged && proofCurrent() && ready,
    screens,
    clean_standards:cleans,
  };
}

const {screen, standards:[first, second, third, fourth, fifth, sixth], auxiliaries, file_reviews, hold, defect, blocked, refuted, stable} = fixture;
const dispatch = ({id, slot}) => ({dispatch:true, id, slot});
const terminal = r => ({id:r.id, terminal:{...(r.slot === 'screen' ? screen : fixture.clean), ...r}});
const fold = ({id}) => ({fold:true, id});
const finish = r => [terminal(r), fold(r)];
const run = r => [dispatch(r), ...finish(r)];
const parallel = requests => [...requests.map(dispatch), ...requests.flatMap(finish)];
const repeat = r => ({...r, id:r.id + '-recovery'});
const screened = run(screen);
const withStandard = [...screened, ...run(first)];
const initial = [first, ...auxiliaries, ...file_reviews];
const wave = [...screened, ...parallel(initial)];
const confirmation = run(second);
const confirm = [...wave, ...confirmation];
const lastTwo = [...run(fourth), ...run(fifth)];
const confirmations = [...confirmation, ...run(third), ...lastTwo];
const full = [...wave, ...confirmations];
const noFiles = {focused_files:[]};
const frozen = {epoch_open:true, mutable:false, complete:false, screens:1, clean_standards:0};
const passed = {...frozen, clean_standards:1};
const pending = {...frozen, epoch_open:false};
const rejected = {...pending, mutable:true};
const complete = {...rejected, complete:true, clean_standards:5};
const outOfOrder = (events, input) => assert.throws(() => observe(events, input), /dispatch out of order/);

assert.deepEqual(observe([], {route:'analyze'}), {...pending, screens:0});
assert.deepEqual(observe([dispatch(screen)]), {...pending, screens:0});
assert.throws(() => observe([dispatch(screen), {change:{head:'h2'}}]), /cannot change head/);
outOfOrder([dispatch(screen), dispatch(repeat(screen))]);
assert.throws(() => observe(full, {proof:{head:'h0', status:'passed'}}), /unproved head/);
outOfOrder([dispatch(first)]);
outOfOrder([dispatch(screen), terminal(screen), dispatch(first), fold(screen)]);
assert.deepEqual(observe(screened), {...pending, mutable:true});
assert.deepEqual(observe([...screened, ...finish(screen)]), {...pending, mutable:true});
outOfOrder([...run({...screen, screen_disposition:undefined, credit_disposition:'credit'}), dispatch(first)]);
outOfOrder([...screened, dispatch(repeat(screen))]);
outOfOrder([...screened, ...parallel([...auxiliaries, ...file_reviews]), dispatch(second)]);

const heldScreen = {...screen, screen_disposition:'hold', complete_patch_observed:false};
const recovered = repeat(screen);
const recovery = [{...dispatch(recovered), recovery:true}, ...finish(recovered)];
const held = run(heldScreen);
assert.deepEqual(observe(held), pending);
outOfOrder([...held, dispatch(first)]);
outOfOrder([...held, dispatch(repeat(screen))]);
outOfOrder([...run({...screen, complete_patch_observed:false}), dispatch(first)]);
outOfOrder([...run({...screen, head:'h0'}), dispatch(first)]);
assert.deepEqual(observe([...held, ...recovery, ...parallel(initial), ...confirmations]), complete);

const change = head => ({change:{head, proof:{head, status:'passed'}}});
const old = {head:'h0', proof:{head:'h0', status:'passed'}};
const failed = run({...screen, ...defect, head:'h0', screen_disposition:'hold'});
assert.deepEqual(observe(failed, old), rejected);
outOfOrder([...failed, dispatch(first)], old);
const next = [...failed, change('h1')];
outOfOrder([...next, dispatch(first)], old);
outOfOrder([...run({...screen, head:'h0'}), change('h1'), dispatch(first)], old);
const another = {...screen, id:'screen-2'};
const finalScreen = [...next, ...run(another)];
const afterHold = [...next, ...run({...heldScreen, id:another.id})];
const afterDefect = [...next, ...run({...another, ...defect, screen_disposition:'hold', complete_patch_observed:false})];
outOfOrder([...next, ...run({...another, ...blocked}), dispatch(first)], old);
for (const prefix of [finalScreen, afterHold]) {
  outOfOrder([...prefix, dispatch(repeat(another))], old);
  assert.deepEqual(observe([...prefix, ...parallel(initial), ...confirmations], old), {...complete, screens:2});
}
outOfOrder([...afterDefect, dispatch(first)], old);
const repaired = [...afterDefect, change('h2')];
outOfOrder([...repaired, dispatch(repeat(another))], old);
assert.throws(() => observe([...afterDefect, {change:{head:'h2'}}, dispatch(first)], old), /unproved head/);
const onSuccessor = [...initial, second, third, fourth, fifth].map(r => ({...r, head:'h2'}));
assert.deepEqual(observe([...repaired, ...onSuccessor.flatMap(run)], old), {...complete, screens:2});

assert.deepEqual(observe([...screened, dispatch(first)]), frozen);
assert.deepEqual(observe([...screened, dispatch(auxiliaries[0])]), frozen);
assert.deepEqual(observe([...screened, ...run({...first, complete_patch_observed:false})]), frozen);
const firstHeld = [...screened, ...run({...first, ...hold}), ...parallel([...auxiliaries, ...file_reviews])];
outOfOrder([...firstHeld, dispatch(second)]);
assert.deepEqual(observe([...firstHeld, ...run(repeat(first))]), passed);
assert.deepEqual(observe(withStandard), passed);
assert.deepEqual(observe([...screened, ...run({...first, ...refuted})]), passed);
assert.deepEqual(observe(wave), passed);
assert.deepEqual(observe(full), complete);
const three = [...confirm, ...run(third)];
const four = [...three, ...run(fourth)];
assert.deepEqual(observe(three), {...passed, clean_standards:3});
assert.deepEqual(observe(four, {requested_cleans:3}), {...passed, clean_standards:4});
outOfOrder([...three, dispatch(fourth), terminal(fourth), dispatch(fifth)]);
outOfOrder([...full, dispatch(sixth)]);
assert.equal(observe(full, {requested_cleans:6}).complete, false);
assert.equal(observe([...full, ...run(sixth)], {requested_cleans:6}).complete, true);
const heldFifth = [...four, ...run({...fifth, ...hold})];
assert.deepEqual(observe(heldFifth), {...passed, clean_standards:4});
assert.deepEqual(observe([...heldFifth, ...run(repeat(fifth))]), complete);
const allRefuted = [first, second, third, fourth, fifth].map(r => ({...r, ...refuted}));
assert.deepEqual(observe([...screened, ...auxiliaries.flatMap(run), ...allRefuted.flatMap(run)], noFiles), complete);
const pendingFinding = {...fifth, ...hold, verdict:'findings', findings:[{authority:'underdetermined', applicability:'unknown'}]};
assert.deepEqual(observe([...four, ...run(pendingFinding)]), {...passed, clean_standards:4});
assert.deepEqual(observe([...four, ...run({...fifth, ...defect})]), rejected);
assert.equal(observe(full, {sources:[{required:true, status:'missing'}]}).complete, false);
assert.equal(observe(full, {sources:[{required:true, status:'unfolded'}]}).mutable, false);

const serial = {...noFiles, scheduling:'serial'};
const serialized = [...withStandard, ...auxiliaries.flatMap(run), ...confirmations];
assert.deepEqual(observe(serialized, serial), complete);
assert.throws(() => observe(full, {scheduling:'serial'}), /serial/);
const [a, ...others] = auxiliaries;
outOfOrder([...withStandard, dispatch(a), dispatch(repeat(a))]);
const beforeFileFold = [...withStandard, ...parallel([...auxiliaries, ...file_reviews.slice(1)])];
const file = file_reviews[0];
outOfOrder([...beforeFileFold, dispatch(file), terminal(file), dispatch(second), fold(file), ...finish(second), ...run(third)]);
outOfOrder([...wave, dispatch(second), dispatch(third), ...finish(second), ...finish(third)]);
outOfOrder([...wave, ...run({...second, ...hold}), dispatch(third), ...run(repeat(second)), ...finish(third)]);
for (const change of [{lens:'invariant-ace'}, {focus:{...file.focus, base_path:'src/b.js'}}, {role:'auxiliary'}, {scope:'changeset'}, hold]) {
  const gap = [...beforeFileFold, ...run({...file, ...change})];
  outOfOrder([...gap, dispatch(second)]);
  assert.deepEqual(observe([...gap, ...run(repeat(file)), ...confirmations]), complete);
}

const two = {...passed, clean_standards:2};
assert.deepEqual(observe([...confirm, ...finish(second)]), two);
assert.throws(() => observe([...confirm, terminal({...second, ...refuted})]), /conflicting replay/);
assert.throws(() => observe([...confirm, dispatch({...third, id:second.id})]), /duplicate attempt/);
for (const mismatch of [{id:second.id}, {slot:second.slot}]) {
  const result = terminal({...third, ...mismatch});
  assert.deepEqual(observe([...confirm, dispatch(third), {...result, id:third.id}, fold(third)]), two);
}
assert.deepEqual(observe([...confirm, dispatch(third), terminal(third)]), two);
for (const change of [{head:'h0'}, {complete_patch_observed:undefined}, {credit_disposition:undefined}, hold]) {
  const gap = [...confirm, ...run({...third, ...change})];
  assert.deepEqual(observe(gap), two);
  assert.deepEqual(observe([...gap, ...run(repeat(third)), ...lastTwo]), complete);
}

const changeset = [first, ...auxiliaries];
const changesetOnly = changeset.flatMap(run);
const laterFull = [...parallel(initial), ...confirmations];
const laterComplete = {...complete, screens:0};
const later = {epoch:2};
const resume = {resume:{head:'h1', phase:'epoch', focused_files:[], required_consecutive_clean_attempts:5}};
const resumeScreen = {resume:{...resume.resume, phase:'screen'}};
assert.throws(() => observe([...screened, resume], noFiles), /changed review context/);
assert.throws(() => observe([...withStandard, resumeScreen], noFiles), /changed review context/);
outOfOrder([...afterHold, resumeScreen, dispatch(repeat(another))], old);
outOfOrder([...withStandard, resume, dispatch(repeat(screen))], noFiles);
assert.deepEqual(observe([...held, resumeScreen, ...recovery, ...run(first)]), passed);
outOfOrder([dispatch(screen)], later);
assert.deepEqual(observe([...run(first), resume], {...later, ...noFiles}), {...passed, screens:0});
assert.throws(() => observe([...withStandard, resume]), /changed review context/);
assert.throws(() => observe([...run(first), resume], {...later, ...noFiles, requested_cleans:6}), /changed review context/);
assert.throws(() => observe([...run(first), resume], later), /changed review context/);
assert.throws(() => observe([...changesetOnly, ...confirmations], {...later, ...noFiles, epoch:null}), /unknown epoch history/);
assert.deepEqual(observe(laterFull, later), laterComplete);
outOfOrder([...changesetOnly, dispatch(second)], {...later, stability_filter:[stable]});
outOfOrder([...screened, ...changesetOnly, dispatch(second)], {...later, epoch:1});
for (const missing of file_reviews) {
  const partial = initial.filter(r => r !== missing);
  outOfOrder([...parallel(partial), dispatch(second)], later);
}
for (const execution_mode of ['codex', 'claude']) {
  const native = {execution_mode};
  const custom = {custom_instructions:'Only inspect tests'};
  assert.throws(() => observe([{...dispatch(screen), ...custom}], native), /custom native standard prompt/);
  assert.throws(() => observe([...four, {...dispatch(fifth), ...custom}], native), /custom native standard prompt/);
  assert.deepEqual(observe([...four, ...run({...fifth, ...custom})], native), {...passed, clean_standards:4});
}

for (let mask = 0; mask < 2 ** changeset.length; mask++) {
  const done = changeset.filter((r, i) => mask & (1 << i));
  const pending = changeset.filter(r => !done.includes(r));
  const prefix = [...screened, ...done.flatMap(run)];
  if (pending.length) outOfOrder([...prefix, dispatch(second)], noFiles);
  for (const r of done) outOfOrder([...prefix, dispatch(repeat(r))], noFiles);
  for (const next of pending) {
    const launched = [next, ...pending.filter(r => r !== next)];
    const events = [...prefix, ...launched.map(dispatch), ...launched.reverse().flatMap(finish), ...confirmations];
    assert.deepEqual(observe(events, noFiles), complete);
  }
}

const rejectedStandard = [...screened, ...run({...first, ...defect})];
assert.deepEqual(observe(rejectedStandard, noFiles), frozen);
assert.deepEqual(observe([...rejectedStandard, ...parallel(auxiliaries)], noFiles), rejected);
assert.deepEqual(observe([...wave, ...run({...second, ...hold, ...defect})]), rejected);
outOfOrder([...wave, ...run({...second, ...defect}), dispatch(third)]);
const [live, queued, last, missing] = others;
const invalidated = [...withStandard, dispatch(live), ...run({...a, ...defect})];
assert.deepEqual(observe(invalidated, noFiles), frozen);
assert.deepEqual(observe([...invalidated, ...finish(live), ...[queued, last, missing].flatMap(run)], noFiles), rejected);
const heldRetry = [...withStandard, ...run({...missing, ...hold}), dispatch(repeat(missing)),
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

console.log('actuating: bounded uncredited screening, parallel review, recovery, convergence and supersession scenarios passed');
JS
