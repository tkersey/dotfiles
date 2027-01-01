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
assert.equal(fixture.schema, 'actuating-review-cycle-scenarios/v4');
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
  const reviews = ['review-closeout', 'bare'].includes(input.route);
  let {head, proof, focused_files} = input;
  let wide = initialWave({focused_files});
  let lost = false, lapse = false, opened = false, invalid = false;
  const proofCurrent = () => !lost && !lapse && proof?.head === head && proof?.status === 'passed';
  const attempts = new Map();
  const active = new Set();
  const investigated = new Set();
  const questions = new Map();
  const eligible = new Set();
  const supported = new Set();
  const held = slot => [...questions.values()].includes(slot);
  const answered = slot => !held(slot) && (invalid ? investigated : supported).has(slot);
  const cleans = () => invalid || lost ? 0 : [...supported].filter(s => !held(s) && (wide.get(s) ?? standard) === standard).length;
  const waveDue = () => [...wide.keys()].some(slot => !answered(slot));
  const folded = () => !active.size && input.sources.every(s => s.status !== 'unfolded');
  const finished = () => opened && proofCurrent() && folded() && !questions.size && !waveDue() &&
    input.sources.every(s => !s.required || ['folded', 'non-current'].includes(s.status));
  const canRepair = () => invalid && finished();
  const context = {required_consecutive_clean_attempts:target};

  for (const event of events) {
    if (event.lost_record) {
      assert(proofCurrent());
      lost = true;
      continue;
    }
    if (event.original_pass) {
      assert(lost && isDeepStrictEqual(event.original_pass, proof), 'no original proof');
      lost = false;
      continue;
    }
    if (event.missing_at_entry) {
      assert(reviews, 'route forbids review');
      lapse = true;
      lost = false;
      investigated.clear();
      eligible.clear();
      supported.clear();
      continue;
    }
    if (event.requalify) {
      assert(opened && lapse && folded(), 'cannot requalify');
      assert(!input.prior_timing_breach, 'unrepaired entry violation');
      assert(!isDeepStrictEqual(proof, event.requalify), 'invalidated proof');
      proof = event.requalify;
      lapse = opened = false;
      assert(proofCurrent(), 'unproved head');
      for (const key of questions.keys()) questions.set(key, null);
      continue;
    }
    if (event.adjudicate) {
      const key = event.id + ':' + event.index;
      assert(questions.has(key) && ['refuted','inapplicable','admitted'].includes(event.adjudicate), 'unsupported disposition');
      const slot = questions.get(key);
      questions.delete(key);
      if (event.adjudicate === 'admitted') {
        invalid = true;
      } else if (event.credit_disposition === 'credit') {
        assert(eligible.has(event.id) && !held(slot), 'unsupported credit');
        supported.add(slot);
      }
      continue;
    }
    if (event.change) {
      assert(canRepair() && event.change.head !== head, 'cannot change head');
      ({head, proof, focused_files = input.focused_files} = event.change);
      wide = initialWave({focused_files});
      opened = invalid = false;
      investigated.clear();
      eligible.clear();
      supported.clear();
      continue;
    }
    if (event.resume) {
      assert.deepEqual(event.resume, {head, ...context, focused_files}, 'changed review context');
      continue;
    }
    const {id, slot} = event;
    if (event.dispatch) {
      assert(reviews, 'route forbids review');
      assert(proofCurrent(), 'unproved head');
      assert(input.scheduling !== 'serial' || !active.size, 'serial review still active');
      assert(id && !attempts.has(id), 'missing or duplicate attempt');
      const needWave = waveDue();
      const permitted = !supported.has(slot) && (needWave ? wide.has(slot) && !answered(slot)
        : !invalid && !active.size && [...questions.values()].every(heldSlot => heldSlot === slot) &&
          cleans() < target && slot === 'standard:' + (cleans() + 1));
      assert(permitted && !active.has(slot), 'dispatch out of order: ' + slot);
      const assignment = needWave ? wide.get(slot) : standard;
      assert(instructionsAllowed(assignment, event), 'custom native standard prompt');
      opened = true;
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
    r.findings.forEach((f, i) => {
      if (f.applicability === 'unknown' || f.authority === 'underdetermined' && f.applicability === 'current')
        questions.set(id + ':' + i, attempt.slot);
    });
    const violation = r.findings.some(f => f.authority === 'entailed' && f.applicability === 'current');
    if (violation) invalid = true;
    const matches = r.id === id && r.head === head && r.slot === attempt.slot &&
      isDeepStrictEqual({scope, focus, role, lens}, attempt.assignment) &&
      instructionsAllowed(attempt.assignment, r);
    if (!matches || lapse || r.execution_failure || !['clean', 'findings'].includes(r.verdict)) continue;
    if (attempt.assignment === standard && r.complete_patch_observed !== true) continue;
    if (r.complete_patch_observed === false || r.inquiry_complete !== true) continue;
    eligible.add(id);
    investigated.add(r.slot);
    if (r.credit_disposition === 'credit') supported.add(r.slot);
  }

  const converged = !invalid && finished() && cleans() === target;
  const open = opened && !(lapse && folded()) && !canRepair() && !converged;
  return {
    epoch_open:open,
    mutable:input.route === 'implement' || canRepair() || converged,
    complete:reviews && converged,
    clean_standards:cleans(),
  };
}

const {standards:[first, second, third, fourth, fifth, sixth], auxiliaries, file_reviews, hold, defect, blocked, refuted, stable} = fixture;
const dispatch = ({id, slot}) => ({dispatch:true, id, slot});
const terminal = r => ({id:r.id, terminal:{...fixture.clean, ...r}});
const fold = ({id}) => ({fold:true, id});
const finish = r => [terminal(r), fold(r)];
const run = r => [dispatch(r), ...finish(r)];
const parallel = requests => [...requests.map(dispatch), ...requests.flatMap(finish)];
const repeat = r => ({...r, id:r.id + '-recovery'});
const withStandard = run(first);
const changeset = [first, ...auxiliaries];
const initial = [...changeset, ...file_reviews];
const wave = parallel(initial);
const confirmation = run(second);
const confirm = [...wave, ...confirmation];
const lastTwo = [...run(fourth), ...run(fifth)];
const confirmations = [...confirmation, ...run(third), ...lastTwo];
const full = [...wave, ...confirmations];
const noFiles = {focused_files:[]};
const frozen = {epoch_open:true, mutable:false, complete:false, clean_standards:0};
const passed = {...frozen, clean_standards:1};
const pending = {...frozen, epoch_open:false};
const rejected = {...pending, mutable:true};
const complete = {...rejected, complete:true, clean_standards:5};
const outOfOrder = (events, input) => assert.throws(() => observe(events, input), /dispatch out of order/);
const decide = ({id}, adjudicate, index = 0) => ({id, index, adjudicate});
const change = (head, focused_files) => ({change:{head, focused_files, proof:{head, status:'passed'}}});
const earlyRepair = (events, input) =>
  assert.throws(() => observe([...events, change('h2')], input), /cannot change head/);

assert.deepEqual(observe([], {route:'analyze'}), pending);
for (const route of ['analyze', 'implement']) {
  assert.throws(() => observe([dispatch(first)], {route}), /route forbids review/);
  assert.throws(() => observe([{missing_at_entry:true}], {route}), /route forbids review/);
}
assert.deepEqual(observe(full, {route:'bare'}), complete);
assert.throws(() => observe(full, {proof:{head:'h0', status:'passed'}}), /unproved head/);
earlyRepair([dispatch(first)]);
earlyRepair(withStandard);
assert.throws(() => observe([dispatch(first), {...change('h2'), independent:true}]), /cannot change head/);

const obsolete = {id:'old', slot:'screen'};
const changesetOnly = changeset.flatMap(run);
const resume = {resume:{head:'h1', focused_files:[], required_consecutive_clean_attempts:5}};
assert.throws(() => observe(full, {epoch:null}), /unknown epoch history/);
for (const epoch of [1, 2]) {
  const input = {epoch};
  outOfOrder([dispatch(obsolete)], input);
  outOfOrder([...withStandard, dispatch(obsolete)], input);
  for (const member of initial) {
    assert.deepEqual(observe([dispatch(member)], input), frozen);
    const rest = initial.filter(r => r !== member);
    outOfOrder([...parallel(rest), dispatch(second)], input);
    assert.deepEqual(observe([...parallel(rest), ...run(member), ...confirmations], input), complete);
    const failed = run({...member, ...defect, ...hold});
    earlyRepair(failed, input);
    assert.deepEqual(observe([...failed, ...parallel(rest)], input), rejected);
  }
  assert.deepEqual(observe(full, input), complete);
  outOfOrder([...changesetOnly, dispatch(second)], {...input, stability_filter:[stable]});
  const serial = {...noFiles, epoch, scheduling:'serial'};
  assert.deepEqual(observe([...changesetOnly, ...confirmations], serial), complete);
  assert.deepEqual(observe([...auxiliaries.flatMap(run), ...withStandard, ...confirmations], serial), complete);
  assert.throws(() => observe(full, {...input, scheduling:'serial'}), /serial/);
  assert.deepEqual(observe([...withStandard, resume], {...input, ...noFiles}), passed);
  assert.throws(() => observe([...withStandard, resume], input), /changed review context/);
  assert.throws(() => observe([...withStandard, resume], {...input, ...noFiles, requested_cleans:6}), /changed review context/);
}
for (const gap of [hold, {head:'h0'}, {complete_patch_observed:false}, {inquiry_complete:false},
                   {inquiry_complete:undefined}, {execution_failure:'capacity'}]) {
  const firstHeld = [...run({...first, ...gap}), ...parallel([...auxiliaries, ...file_reviews])];
  assert.deepEqual(observe(firstHeld), frozen);
  outOfOrder([...firstHeld, dispatch(second)]);
  assert.deepEqual(observe([...firstHeld, ...run(repeat(first)), ...confirmations]), complete);
}
assert.deepEqual(observe(withStandard), passed);
assert.deepEqual(observe(run({...first, ...refuted})), passed);
assert.deepEqual(observe(wave), passed);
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
assert.deepEqual(observe([...auxiliaries.flatMap(run), ...allRefuted.flatMap(run)], noFiles), complete);
const pendingFinding = {...fifth, ...hold, ...fixture.undecided};
const undecidedFifth = [...four, ...run(pendingFinding)];
assert.deepEqual(observe(undecidedFifth), {...passed, clean_standards:4});
const admittedCredit = {...decide(fifth, 'refuted'), credit_disposition:'credit'};
assert.deepEqual(observe([...undecidedFifth, admittedCredit]), complete);
const disputedFifth = [...undecidedFifth, ...run(repeat(fifth))];
assert.deepEqual(observe(disputedFifth), {...passed, clean_standards:4});
outOfOrder([...disputedFifth, dispatch(repeat(repeat(fifth)))]);
outOfOrder([...disputedFifth, dispatch(sixth)], {requested_cleans:6});
assert.throws(() => observe([...disputedFifth, decide(repeat(fifth), 'refuted')]), /unsupported disposition/);
assert.deepEqual(observe([...disputedFifth, decide(fifth, 'refuted')]), complete);
assert.deepEqual(observe([...disputedFifth, decide(fifth, 'admitted')]), rejected);
const findings = ['ordering', 'capacity'].map(claim => ({claim, ...fixture.undecided.findings[0]}));
const pair = [...four, ...run({...fifth, ...fixture.undecided, findings})];
assert.deepEqual(observe([...pair, decide(fifth, 'refuted')]), {...passed, clean_standards:4});
assert.deepEqual(observe([...pair, decide(fifth, 'refuted'), decide(fifth, 'inapplicable', 1)]), complete);
assert.deepEqual(observe([...four, ...run({...fifth, ...defect})]), rejected);
assert.equal(observe(full, {sources:[{required:true, status:'missing'}]}).complete, false);
assert.equal(observe(full, {sources:[{required:true, status:'unfolded'}]}).mutable, false);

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

const disputed = [...run({...first, ...fixture.undecided, ...hold}), ...parallel(auxiliaries)];
outOfOrder([...disputed, dispatch(second)], noFiles);
earlyRepair(disputed, noFiles);
const resolved = {...decide(first, 'refuted'), credit_disposition:'credit'};
assert.deepEqual(observe([...disputed, resolved, ...confirmations], noFiles), complete);
assert.deepEqual(observe([...disputed, decide(first, 'admitted')], noFiles), rejected);
const mixed = {...first, ...defect, findings:[...defect.findings, ...fixture.undecided.findings]};
const discovery = [...run(mixed), ...parallel(auxiliaries)];
earlyRepair(discovery, noFiles);
const decided = [...discovery, decide(first, 'refuted', 1)];
assert.deepEqual(observe(decided, noFiles), rejected);
outOfOrder([...decided, dispatch(second)], noFiles);
assert.throws(() => observe([...decided, {change:{head:'h2'}}, dispatch(repeat(first))], noFiles), /unproved head/);

const repaired = [...decided, change('h2', fixture.defaults.focused_files)];
const onSuccessor = [...initial, second, third, fourth, fifth].map(r => ({...repeat(r), head:'h2'}));
outOfOrder([...repaired, ...onSuccessor.slice(0, changeset.length).flatMap(run), dispatch(repeat(second))], noFiles);
assert.deepEqual(observe([...repaired, ...onSuccessor.flatMap(run)], noFiles), complete);

const lost = {lost_record:true};
const original = {original_pass:fixture.defaults.proof};
const late = {missing_at_entry:true};
const restored = {requalify:{...fixture.defaults.proof, run:'repeated'}};
assert.throws(() => observe([...undecidedFifth, late, restored, admittedCredit]), /unsupported credit/);
assert.throws(() => observe([...four, lost, dispatch(fifth)]), /unproved head/);
assert.throws(() => observe([...four, lost, {original_pass:restored.requalify}]), /no original proof/);
assert.equal(observe([...full, lost]).complete, false);
assert.deepEqual(observe([...full, lost, original]), complete);
assert.throws(() => observe([...full, lost, late, original]), /no original proof/);
assert.throws(() => observe([...wave, late, {requalify:{head:'h0', status:'passed'}}]), /unproved head/);
assert.throws(() => observe([...wave, late, {requalify:fixture.defaults.proof}]), /invalidated proof/);
assert.throws(() => observe([...wave, late, restored], {prior_timing_breach:true}), /unrepaired entry violation/);
assert.throws(() => observe([late, restored]), /cannot requalify/);
assert.throws(() => observe([...wave, restored]), /cannot requalify/);
for (const epoch of [1, 2]) {
  const interrupted = [...run({...first, ...blocked}), late, restored];
  outOfOrder([...interrupted, dispatch(second)], {epoch});
  assert.deepEqual(observe([...interrupted, ...parallel(initial.map(repeat)), ...confirmations], {epoch}), complete);
}
const draining = [...withStandard, dispatch(a), late];
assert.deepEqual(observe(draining), frozen);
assert.deepEqual(observe([...draining, ...finish(a)]), pending);
assert.throws(() => observe([...draining, dispatch(others[0])]), /unproved head/);
assert.throws(() => observe([...draining, terminal(a), restored]), /cannot requalify/);
const lateDefect = [...draining, ...finish({...a, ...defect})];
earlyRepair(lateDefect);
earlyRepair([...lateDefect, restored]);
const reproved = [...lateDefect, restored, ...parallel(initial.map(repeat))];
assert.deepEqual(observe(reproved), rejected);
const repairWave = [...reproved, change('h2')];
outOfOrder([...repairWave, dispatch(obsolete)]);
assert.deepEqual(observe([...repairWave, ...onSuccessor.map(repeat).flatMap(run)]), complete);
const fresh = [...draining, ...finish(a), restored];
outOfOrder([...fresh, dispatch(second)]);
assert.throws(() => observe([...fresh, dispatch(first)]), /duplicate attempt/);
const replacement = [...parallel(initial.map(repeat)), ...confirmations];
assert.deepEqual(observe([...fresh, ...replacement]), complete);
const questioned = [...draining, ...finish({...a, ...fixture.undecided}), restored, ...parallel(initial.map(repeat))];
outOfOrder([...questioned, dispatch(second)]);
assert.deepEqual(observe([...questioned, decide(a, 'refuted'), ...confirmations]), complete);
const retryWave = [...undecidedFifth, late, restored, ...parallel(initial.map(repeat))];
outOfOrder([...retryWave, dispatch(repeat(second))]);
assert.deepEqual(observe([...retryWave, decide(fifth, 'refuted'),
  ...[second, third, fourth, fifth].map(repeat).flatMap(run)]), complete);

for (const execution_mode of ['codex', 'claude']) {
  const native = {execution_mode};
  const custom = {custom_instructions:'Only inspect tests'};
  assert.throws(() => observe([{...dispatch(first), ...custom}], native), /custom native standard prompt/);
  assert.deepEqual(observe(run({...first, ...custom}), native), frozen);
  assert.throws(() => observe([...four, {...dispatch(fifth), ...custom}], native), /custom native standard prompt/);
  assert.deepEqual(observe([...four, ...run({...fifth, ...custom})], native), {...passed, clean_standards:4});
}

for (let mask = 0; mask < 2 ** changeset.length; mask++) {
  const done = changeset.filter((r, i) => mask & (1 << i));
  const pending = changeset.filter(r => !done.includes(r));
  const prefix = done.flatMap(run);
  if (pending.length) outOfOrder([...prefix, dispatch(second)], noFiles);
  for (const r of done) outOfOrder([...prefix, dispatch(repeat(r))], noFiles);
  for (const next of pending) {
    const launched = [next, ...pending.filter(r => r !== next)];
    const events = [...prefix, ...launched.map(dispatch), ...launched.reverse().flatMap(finish), ...confirmations];
    assert.deepEqual(observe(events, noFiles), complete);
  }
}

const rejectedStandard = run({...first, ...defect});
assert.deepEqual(observe(rejectedStandard, noFiles), frozen);
assert.deepEqual(observe([...rejectedStandard, ...parallel(auxiliaries)], noFiles), rejected);
assert.deepEqual(observe([...wave, ...run({...second, ...hold, ...defect})]), rejected);
outOfOrder([...wave, ...run({...second, ...defect}), dispatch(third)]);
const [live, queued, last, missing] = others;
const invalidated = [...withStandard, dispatch(live), ...run({...a, ...defect})];
assert.deepEqual(observe(invalidated, noFiles), frozen);
assert.deepEqual(observe([...invalidated, ...finish(live), ...[queued, last, missing].flatMap(run)], noFiles), rejected);
const heldRetry = [...withStandard, ...run({...missing, ...hold, inquiry_complete:false}), dispatch(repeat(missing)),
  ...run({...a, ...defect}), ...[live, queued, last].flatMap(run), ...finish({...repeat(missing), ...blocked})];
assert.equal(observe(heldRetry, noFiles).mutable, false);
assert.deepEqual(observe([...heldRetry, ...run(repeat(repeat(missing)))], noFiles), rejected);
const stalled = [...invalidated, ...run(queued), ...run(last), ...run({...missing, ...blocked})];
const drained = [...stalled, ...finish(live), resume];
for (const prefix of [stalled, [...stalled, terminal(live)], drained]) {
  assert.deepEqual(observe(prefix, noFiles), frozen);
  earlyRepair(prefix, noFiles);
}
const recoveryDone = [...drained, ...run(repeat(missing))];
assert.deepEqual(observe(recoveryDone, noFiles), rejected);
outOfOrder([...recoveryDone, dispatch(second)], noFiles);

for (const scheduling of ['serial', 'parallel']) {
  const schedule = scheduling === 'serial' ? requests => requests.flatMap(run) : parallel;
  for (const gap of initial) {
    const bad = {...(gap === a ? first : a), ...defect, ...hold, inquiry_complete:true};
    const rest = initial.filter(r => r.slot !== gap.slot && r.slot !== bad.slot);
    for (const pair of [[gap, bad], [bad, gap]]) {
      const requests = pair.map(r => r === gap ? {...gap, ...hold, complete_patch_observed:false} : r);
      const incomplete = schedule([...requests, ...rest]);
      assert.deepEqual(observe(incomplete, {scheduling}), frozen);
      earlyRepair(incomplete, {scheduling});
      outOfOrder([...incomplete, dispatch(second)], {scheduling});
      outOfOrder([...incomplete, dispatch(repeat(bad))], {scheduling});
      assert.deepEqual(observe([...incomplete, ...run(repeat(gap))], {scheduling}), rejected);
    }
  }
}

const partialDefect = [...run({...first, ...defect, complete_patch_observed:false}), ...parallel(auxiliaries)];
assert.deepEqual(observe(partialDefect, noFiles), frozen);
earlyRepair(partialDefect, noFiles);
assert.deepEqual(observe([...partialDefect, ...run(repeat(first))], noFiles), rejected);
const disputedWave = [...rejectedStandard, ...run({...a, ...fixture.undecided}), ...parallel(others)];
earlyRepair(disputedWave, noFiles);
assert.deepEqual(observe([...disputedWave, decide(a, 'refuted')], noFiles), rejected);
console.log('actuating: uniform review epochs, exhaustive inquiry before repair, recovery and convergence scenarios passed');
JS
