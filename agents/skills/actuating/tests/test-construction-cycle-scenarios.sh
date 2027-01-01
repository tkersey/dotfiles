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
  const reviews = ['review-closeout', 'bare'].includes(input.route);
  let {head, proof} = input;
  let lost = false, lapse = false, everOpened = input.epoch > 1, screens = 0;
  const proofCurrent = () => !lost && !lapse && proof?.head === head && proof?.status === 'passed';
  const nextScreen = () => everOpened || screens === cap ? 'ready' : 'due';
  let screening = nextScreen(), counted = false, opened = false, invalid = false, superseding = false;
  const wide = initialWave(input);
  const unfinished = new Set(wide.keys());
  const attempts = new Map();
  const active = new Set();
  const capacity = new Set();
  const questions = new Map();
  const eligible = new Set();
  const supported = new Set();
  const held = slot => [...questions.values()].includes(slot);
  const credited = slot => supported.has(slot) && !held(slot);
  const cleans = () => invalid || lost ? 0 : [...supported].filter(s => !held(s) && (wide.get(s) ?? standard) === standard).length;
  const waveDue = () => [...wide.keys()].some(slot => !credited(slot));
  const folded = () => !active.size && input.sources.every(s => s.status !== 'unfolded');
  const selected = [...new Set([...wide.values()].map(entry => entry.focus).filter(Boolean))];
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
      eligible.clear();
      supported.clear();
      continue;
    }
    if (event.requalify || (lapse && event.change)) {
      const screened = screening !== 'due' && (everOpened || counted) &&
        [...attempts.values()].every(a => a.slot !== 'screen' || a.conforming);
      const repair = event.change && event.change.head !== head;
      assert(lapse && folded() && screened && !held('screen') &&
        (repair || (!invalid && screening !== 'rejected')), 'cannot requalify');
      assert(!input.prior_timing_breach, 'unrepaired entry violation');
      if (repair) ({head, proof} = event.change);
      else {
        assert(!isDeepStrictEqual(proof, event.requalify), 'invalidated proof');
        proof = event.requalify;
      }
      lapse = opened = invalid = superseding = false;
      assert(proofCurrent(), 'unproved head');
      screening = nextScreen();
      for (const key of questions.keys()) questions.set(key, null);
      capacity.clear();
      for (const slot of wide.keys()) unfinished.add(slot);
      continue;
    }
    if (event.adjudicate) {
      const key = event.id + ':' + event.index;
      assert(questions.has(key) && ['refuted','inapplicable','admitted'].includes(event.adjudicate), 'unsupported disposition');
      const slot = questions.get(key);
      questions.delete(key);
      if (event.adjudicate === 'admitted') {
        if (slot === 'screen') screening = 'rejected';
        else invalid = true;
      } else if (slot === 'screen' && screening === 'held' && !held(slot) && event.screen_disposition === 'pass') {
        const source = attempts.get(event.id);
        assert(source.returned && source.result.complete_patch_observed);
        screening = 'ready';
      } else if (event.credit_disposition === 'credit') {
        assert(eligible.has(event.id) && !held(slot), 'unsupported credit');
        supported.add(slot);
      }
      continue;
    }
    if (event.change) {
      assert((reviews || input.route === 'implement') && !opened && !active.size && !lost && !questions.size &&
        ['ready','rejected'].includes(screening) && event.change.head !== head, 'cannot change head');
      ({head, proof} = event.change);
      screening = nextScreen();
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
      assert(reviews, 'route forbids review');
      assert(proofCurrent(), 'unproved head');
      assert(input.scheduling !== 'serial' || !active.size, 'serial review still active');
      assert(id && !attempts.has(id), 'missing or duplicate attempt');
      if (slot === 'screen') {
        const permitted = event.recovery ? screening === 'held' : screening === 'due' && screens < cap;
        assert(!everOpened && permitted && !held('screen'), 'dispatch out of order: screen');
        assert(instructionsAllowed(standard, event), 'custom native standard prompt');
        if (!event.recovery) counted = false;
        screening = 'active';
        attempts.set(id, {slot, assignment:standard});
        active.add(slot);
        continue;
      }
      const needWave = invalid ? unfinished.size > 0 : waveDue();
      const permitted = invalid ? unfinished.has(slot) : !supported.has(slot) && (needWave ? wide.has(slot)
        : !active.size && [...questions.values()].every(heldSlot => heldSlot === slot) &&
          cleans() < target && slot === 'standard:' + (cleans() + 1));
      assert(screening === 'ready' && !held('screen') && permitted && !active.has(slot) && !superseding, 'dispatch out of order: ' + slot);
      const assignment = needWave ? wide.get(slot) : standard;
      assert(instructionsAllowed(assignment, event), 'custom native standard prompt');
      opened = everOpened = true;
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
    r.findings.forEach((f, i) => {
      if (f.applicability === 'unknown' || f.authority === 'underdetermined' && f.applicability === 'current')
        questions.set(id + ':' + i, attempt.slot);
    });
    const violation = r.findings.some(f => f.authority === 'entailed' && f.applicability === 'current');
    const matches = r.id === id && r.head === head && r.slot === attempt.slot &&
      isDeepStrictEqual({scope, focus, role, lens}, attempt.assignment) &&
      instructionsAllowed(attempt.assignment, r);
    if (attempt.slot === 'screen') {
      attempt.conforming = matches;
      attempt.returned = matches && ['clean','findings'].includes(r.verdict);
      if (attempt.returned && !counted) {
        counted = true;
        screens++;
      }
      const pass = r.screen_disposition === 'pass' && r.complete_patch_observed === true;
      screening = violation ? 'rejected' : attempt.returned && (pass || screens === cap) ? 'ready' : 'held';
      continue;
    }
    if (violation) invalid = true;
    if (!matches) continue;
    if (wide.has(r.slot) && r.execution_failure === 'capacity') capacity.add(r.slot);
    if (!['clean', 'findings'].includes(r.verdict)) continue;
    unfinished.delete(r.slot);
    capacity.delete(r.slot);
    if (invalid || lapse) continue;
    if (attempt.assignment === standard && r.complete_patch_observed !== true) continue;
    eligible.add(id);
    if (r.credit_disposition === 'credit') supported.add(r.slot);
  }

  const ready = input.sources.every(s => !s.required || ['folded', 'non-current'].includes(s.status));
  const superseded = superseding && isDeepStrictEqual(input.incomplete_slots?.slice().sort(), [...unfinished].sort());
  const closed = folded() && (lapse || invalid && (!unfinished.size || superseded));
  const converged = !invalid && folded() && !questions.size && !waveDue() && cleans() === target;
  const open = opened && !closed && !converged;
  return {
    epoch_open:open,
    mutable:(reviews || input.route === 'implement') && !open && folded() && !questions.size && screening !== 'held',
    complete:reviews && converged && proofCurrent() && ready,
    screens,
    clean_standards:cleans(),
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
const decide = ({id}, adjudicate, index = 0) => ({id, index, adjudicate});

assert.deepEqual(observe([], {route:'analyze'}), {...pending, screens:0});
for (const route of ['analyze', 'implement']) {
  assert.throws(() => observe([dispatch(screen)], {route}), /route forbids review/);
  assert.throws(() => observe([dispatch(first)], {route, epoch:2}), /route forbids review/);
  assert.throws(() => observe([{missing_at_entry:true}], {route, epoch:2}), /route forbids review/);
}
assert.deepEqual(observe(full, {route:'bare'}), complete);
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
for (const [prefix, request, input] of [[[], screen], [next, another, old]]) {
  const disputed = [...prefix, ...run({...request, ...fixture.undecided, screen_disposition:'hold'})];
  outOfOrder([...disputed, dispatch(first)], input);
  assert.throws(() => observe([...disputed, change('h2')], input), /cannot change head/);
  const resolved = {...decide(request, 'refuted'), screen_disposition:'pass'};
  assert.equal(observe([...disputed, resolved, ...run(first)], input).clean_standards, 1);
  outOfOrder([...disputed, decide(request, 'admitted'), dispatch(first)], input);
}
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
assert.throws(() => observe([...screened, late, {requalify:old.proof}]), /unproved head/);
assert.throws(() => observe([...screened, late, {requalify:fixture.defaults.proof}]), /invalidated proof/);
assert.throws(() => observe([...wave, late, restored], {prior_timing_breach:true}), /unrepaired entry violation/);
assert.throws(() => observe([late, restored]), /cannot requalify/);
const wrongPrompt = run({...another, custom_instructions:'Only inspect tests'});
assert.throws(() => observe([...next, ...wrongPrompt, late, restored], {...old, execution_mode:'codex'}), /cannot requalify/);
const wrongRecovery = [...held, recovery[0], ...finish({...recovered, custom_instructions:'Only inspect tests'})];
assert.throws(() => observe([...wrongRecovery, late, restored], {execution_mode:'codex'}), /cannot requalify/);
const repairScreen = [...failed, late, change('h1')];
outOfOrder([...repairScreen, dispatch(first)], old);
assert.deepEqual(observe([...repairScreen, ...run(another), ...laterFull], old), {...complete, screens:2});
const firstLate = [...screened, late, restored];
outOfOrder([...firstLate, dispatch(first)]);
assert.deepEqual(observe([...firstLate, ...run(another), ...laterFull]), {...complete, screens:2});
const secondLate = [...finalScreen, late, restored];
outOfOrder([...secondLate, dispatch(repeat(another))], old);
assert.deepEqual(observe([...secondLate, ...laterFull], old), {...complete, screens:2});
const draining = [...withStandard, dispatch(a), late];
assert.deepEqual(observe(draining), frozen);
assert.deepEqual(observe([...draining, ...finish(a)]), rejected);
assert.throws(() => observe([...draining, dispatch(others[0])]), /unproved head/);
assert.throws(() => observe([...draining, terminal(a), restored]), /cannot requalify/);
assert.throws(() => observe([...draining, ...finish({...a, ...defect}), restored]), /cannot requalify/);
const repairWave = [...draining, ...finish({...a, ...defect}), change('h2')];
outOfOrder([...repairWave, dispatch(another)]);
assert.deepEqual(observe([...repairWave, ...onSuccessor.map(repeat).flatMap(run)]), complete);
const fresh = [...draining, ...finish(a), restored];
outOfOrder([...fresh, dispatch(repeat(screen))]);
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
