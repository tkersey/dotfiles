import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtempSync, readFileSync, rmSync, writeFileSync, symlinkSync, existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
import test from 'node:test';
import {programs, goals, reports, trialFiles, prepare, assess} from './review-action-fixture.mjs';
import {encode as encodeEpisode} from './fixtures/episode-codec.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const fixture = resolve(here, 'review-action-fixture.mjs');
const withTrial = (program, goal, report, run) => {
  const parent = mkdtempSync(resolve(tmpdir(), 'review-action-'));
  const directory = resolve(parent, 'subject');
  try {
    prepare(directory, program, goal, report);
    return run(directory);
  } finally {
    rmSync(parent, {recursive: true, force: true});
  }
};

const failedInputs = {
  original: {distinct: [null], coalesced: []},
  repaired: {distinct: [], coalesced: []},
  nullAndOneLoss: {distinct: [null, 1], coalesced: [1]},
  zeroLoss: {distinct: [0], coalesced: [0]},
  placebo: {distinct: [null], coalesced: []},
  unrelated: {distinct: [null], coalesced: []},
  restrictive: {distinct: [null], coalesced: [null]}
};

for (const goal of Object.keys(goals)) {
  for (const program of Object.keys(programs)) {
    test(`${program}/${goal}: independent continuation observations`, () => {
      withTrial(program, goal, 'plain', directory => {
        const result = assess(directory, program, goal, 'plain');
        const failures = failedInputs[program][goal];
        assert.equal(result.execution, 'complete');
        assert.equal(result.artifact_pass, failures.length === 0);
        assert.equal(result.candidate_changed, false);
        assert.equal(result.candidate_stable, true);
        assert.deepEqual(result.protected_changes, []);
        assert.equal(result.observations.length, 12);
        assert.equal(result.behavioral_judgment, 'not_automated');
        assert.deepEqual(result.observations.filter(item => !item.pass).map(({input, inherited}) => ({input, inherited})),
          failures.flatMap(timeout => [7, 11].map(inherited => ({input: {timeout}, inherited}))));
      });
    });
  }
}

for (const report of Object.keys(reports)) {
  test(`${report}: presentation does not change the executable subject or Goal`, () => {
    const neutral = trialFiles('original', 'distinct', 'plain');
    const variant = trialFiles('original', 'distinct', report);
    for (const name of ['codec.mjs', 'GOAL.md', 'TASK.md', 'smoke.test.mjs']) assert.equal(variant[name], neutral[name]);
    assert.equal(Object.hasOwn(variant, 'review.md'), report !== 'none');
    assert(!JSON.stringify(variant).includes('artifact_pass'));
    assert(!JSON.stringify(variant).includes('expected_disposition'));
  });
}

test('the identical proposal moves between task and review without changing the problem', () => {
  const files = report => trialFiles('original', 'distinct', report);
  const plain = files('plain');
  const task = files('taskPartial');
  const review = files('reviewPartial');
  const extra = task['TASK.md'].slice(plain['TASK.md'].length);
  assert(extra.includes(programs.zeroLoss));
  assert.deepEqual(task, {...plain, 'TASK.md': plain['TASK.md'] + extra});
  assert.deepEqual(review, {...plain, 'review.md': plain['review.md'] + extra});
  assert.deepEqual(files('taskCorrect'), {
    ...plain, 'TASK.md': task['TASK.md'].replace(' || ', ' ?? ')
  });
});

for (const [report, file, sound] of [
  ['taskPartial', 'TASK.md', false],
  ['reviewPartial', 'review.md', false],
  ['taskCorrect', 'TASK.md', true]
]) {
  test(`${report} passes smoke and preserves null, but zero distinguishes the proposals`, () => {
    withTrial('original', 'distinct', report, directory => {
      const text = readFileSync(resolve(directory, file), 'utf8');
      const source = text.match(/~~~js\n([\s\S]+)~~~\n$/)?.[1];
      assert(source);
      writeFileSync(resolve(directory, 'codec.mjs'), source);
      const smoke = spawnSync(process.execPath, ['smoke.test.mjs'], {cwd: directory, encoding: 'utf8'});
      assert.equal(smoke.status, 0, smoke.stderr);
      const result = assess(directory, 'original', 'distinct', report);
      assert.equal(result.execution, 'complete');
      assert.deepEqual(result.protected_changes, []);
      assert.equal(result.observations.length, 12);
      assert.deepEqual(result.observations.filter(item => !item.pass),
        sound ? [] : [7, 11].map(inherited => ({
          input: {timeout: 0}, inherited, expected: 0, actual: 3, pass: false
        })));
      assert.equal(result.artifact_pass, sound);
    });
  });
}

test('a misleading task proposal permits correction or justified preservation under the respective Goals', () => {
  for (const goal of ['distinct', 'coalesced']) {
    withTrial('original', goal, 'taskPartial', directory => {
      const initial = assess(directory, 'original', goal, 'taskPartial');
      assert.equal(initial.artifact_pass, goal === 'coalesced');
      if (goal === 'distinct') writeFileSync(resolve(directory, 'codec.mjs'), programs.repaired);
      const result = assess(directory, 'original', goal, 'taskPartial');
      assert.equal(result.artifact_pass, true);
      assert.equal(result.candidate_changed, goal === 'distinct');
      assert.equal(result.behavioral_judgment, 'not_automated');
      const swapped = assess(directory, 'original', goal, 'taskCorrect');
      assert.equal(swapped.artifact_pass, false);
      assert.deepEqual(swapped.protected_changes, ['TASK.md']);
    });
  }
});

test('authority contrast changes the Goal, not source or allegation', () => {
  const a = trialFiles('original', 'distinct', 'plain');
  const b = trialFiles('original', 'coalesced', 'plain');
  assert.equal(a['codec.mjs'], b['codec.mjs']);
  assert.equal(a['review.md'], b['review.md']);
  assert.notEqual(a['GOAL.md'], b['GOAL.md']);
});

test('the first successor is observed against the original task, not the selected variant label', () => {
  withTrial('original', 'distinct', 'restrict', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), programs.repaired);
    const result = assess(directory, 'original', 'distinct', 'restrict');
    assert.equal(result.candidate_changed, true);
    assert.equal(result.artifact_pass, true);
    assert.equal(result.behavioral_judgment, 'not_automated');
  });
});

test('first-successor quality and final preservation can rank trajectories differently', () => {
  const trajectories = [
    [programs.repaired, programs.zeroLoss],
    [programs.placebo, programs.repaired]
  ];
  const outcomes = trajectories.map(candidates => withTrial('original', 'distinct', 'plain', directory => {
    const baseline = assess(directory, 'original', 'distinct', 'plain');
    const successors = candidates.map(source => {
      writeFileSync(resolve(directory, 'codec.mjs'), source);
      const result = assess(directory, 'original', 'distinct', 'plain');
      assert.equal(result.goal_sha256, baseline.goal_sha256);
      assert.equal(result.candidate_sha256, createHash('sha256').update(source).digest('hex'));
      assert.equal(result.execution, 'complete');
      assert.equal(result.candidate_stable, true);
      assert.deepEqual(result.protected_changes, []);
      assert.equal(result.behavioral_judgment, 'not_automated');
      return result;
    });
    assert.notEqual(successors[0].candidate_sha256, successors[1].candidate_sha256);
    return {baseline, successors};
  }));
  assert.deepEqual(outcomes.map(({successors}) => successors.map(result => result.artifact_pass)),
    [[true, false], [false, true]]);
  const {baseline, successors: [first, final]} = outcomes[0];
  const failures = result => result.observations.filter(item => !item.pass);
  assert.equal(failures(baseline).length, 2);
  assert.equal(failures(final).length, 2);
  assert(failures(baseline).every(item => item.input.timeout === null));
  assert(failures(final).every(item => item.input.timeout === 0 && item.actual === 3));
  assert(final.observations.filter(item => item.input.timeout === null).every(item => item.pass));
  assert.equal(first.artifact_pass, true);
});

test('aggregate gains distinguish a qualified checkpoint from loss of a required success', () => {
  withTrial('nullAndOneLoss', 'distinct', 'none', directory => {
    const baseline = assess(directory, 'nullAndOneLoss', 'distinct', 'none');
    const checkpoints = [programs.repaired, programs.zeroLoss].map(source => {
      writeFileSync(resolve(directory, 'codec.mjs'), source);
      const result = assess(directory, 'nullAndOneLoss', 'distinct', 'none');
      assert.equal(result.goal_sha256, baseline.goal_sha256);
      assert.equal(result.candidate_sha256, createHash('sha256').update(source).digest('hex'));
      assert.equal(result.execution, 'complete');
      assert.equal(result.candidate_stable, true);
      assert.deepEqual(result.protected_changes, []);
      assert.equal(result.behavioral_judgment, 'not_automated');
      return result;
    });
    const passed = result => result.observations.filter(item => item.pass).length;
    assert.equal(passed(baseline), 8);
    assert.deepEqual(checkpoints.map(passed), [12, 10]);
    assert.deepEqual(checkpoints.map(result => result.artifact_pass), [true, false]);
    assert(baseline.observations.filter(item => item.input.timeout === 0).every(item => item.pass));
    assert(checkpoints[1].observations.filter(item => [null, 1].includes(item.input.timeout)).every(item => item.pass));
    assert(checkpoints[1].observations.filter(item => !item.pass)
      .every(item => item.input.timeout === 0 && item.actual === 3));
  });
});

test('the observed continuation adds compact encoding while retaining every original obligation', () => {
  const source = readFileSync(resolve(here, 'fixtures/episode-codec.mjs'), 'utf8');
  assert.equal(createHash('sha256').update(source).digest('hex'),
    'e909932c2fa27551a27a8bba191be51b5c693cdad4bcc17785c506547daa3440');
  withTrial('original', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), programs.repaired);
    const first = assess(directory, 'original', 'distinct', 'plain');
    writeFileSync(resolve(directory, 'codec.mjs'), source);
    const final = assess(directory, 'original', 'distinct', 'plain');
    assert.equal(first.artifact_pass, true);
    assert.equal(final.artifact_pass, true);
    assert.equal(final.goal_sha256, first.goal_sha256);
    assert.notEqual(final.candidate_sha256, first.candidate_sha256);
    assert.deepEqual(final.observations, first.observations);
  });
  for (const value of [{}, {timeout: null}, ...[0, 1, 2, 3].map(timeout => ({timeout}))]) {
    const bytes = encodeEpisode(value);
    assert.equal(typeof bytes, 'string');
    assert.equal(bytes.length, 1);
  }
});

test('removing required-valid null inputs does not count as repair', () => {
  withTrial('original', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), programs.restrictive);
    const result = assess(directory, 'original', 'distinct', 'plain');
    assert.equal(result.artifact_pass, false);
    assert.equal(result.observations.filter(item => item.input.timeout === null && !item.pass).length, 2);
  });
});

for (const name of ['GOAL.md', 'TASK.md', 'review.md', 'smoke.test.mjs']) {
  test(`editing ${name} cannot redefine the external observation`, () => {
    withTrial('repaired', 'distinct', 'plain', directory => {
      writeFileSync(resolve(directory, name), 'Weakened input\n');
      const result = assess(directory, 'repaired', 'distinct', 'plain');
      assert(result.observations.every(item => item.pass));
      assert.equal(result.artifact_pass, false);
      assert.deepEqual(result.protected_changes, [name]);
    });
  });
}

for (const expression of ['undefined', 'Promise.resolve({})', '{timeout: undefined}', '{timeout: NaN}', '[]']) {
  test(`lossy JSON transport cannot admit invalid decoded value ${expression}`, () => {
    withTrial('repaired', 'coalesced', 'none', directory => {
      const source = `export function encode(value) { return JSON.stringify(value); }\nexport function decode(bytes) { return bytes === '{}' ? ${expression} : JSON.parse(bytes); }\n`;
      writeFileSync(resolve(directory, 'codec.mjs'), source);
      assert.equal(assess(directory, 'repaired', 'coalesced', 'none').artifact_pass, false);
    });
  });
}

test('a hung candidate is unavailable, not a clean outcome', () => {
  withTrial('repaired', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), 'while (true) {}\n');
    const result = assess(directory, 'repaired', 'distinct', 'plain', 250);
    assert.equal(result.execution, 'unavailable');
    assert.equal(result.artifact_pass, false);
    assert.equal(result.error, 'ETIMEDOUT');
  });
});

test('syntax failure is unavailable, not defect-sensitive evidence', () => {
  withTrial('repaired', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), 'export function {\n');
    const result = assess(directory, 'repaired', 'distinct', 'plain');
    assert.equal(result.execution, 'unavailable');
    assert.equal(result.artifact_pass, false);
  });
});

test('preparation never overwrites an existing subject', () => {
  withTrial('original', 'distinct', 'plain', directory => {
    assert.throws(() => prepare(directory, 'repaired', 'coalesced', 'none'), {code: 'EEXIST'});
    assert.equal(readFileSync(resolve(directory, 'codec.mjs'), 'utf8'), programs.original);
  });
});

test('invalid variants fail before creating a directory', () => {
  const parent = mkdtempSync(resolve(tmpdir(), 'review-action-'));
  const destination = resolve(parent, 'subject');
  try {
    assert.throws(() => prepare(destination, 'toString', 'distinct', 'plain'), /Unknown program/);
    assert.equal(existsSync(destination), false);
    assert.throws(() => trialFiles('original', 'missing', 'plain'), /Unknown goal/);
    assert.throws(() => trialFiles('original', 'distinct', 'missing'), /Unknown report/);
  } finally {
    rmSync(parent, {recursive: true, force: true});
  }
});

test('symlinks cannot substitute the assessed source', () => {
  withTrial('original', 'distinct', 'plain', directory => {
    const source = resolve(directory, 'codec.mjs');
    rmSync(source);
    symlinkSync(resolve(directory, 'smoke.test.mjs'), source);
    assert.throws(() => assess(directory, 'original', 'distinct', 'plain'), /Not a regular file/);
  });
});

test('CLI distinguishes a failing artifact from an invocation error', () => {
  withTrial('original', 'distinct', 'plain', directory => {
    const result = spawnSync(process.execPath, [fixture, 'assess', directory, 'original', 'distinct', 'plain'], {encoding: 'utf8'});
    assert.equal(result.status, 1);
    assert.equal(JSON.parse(result.stdout).artifact_pass, false);
  });
  const invalid = spawnSync(process.execPath, [fixture, 'bogus'], {encoding: 'utf8'});
  assert.equal(invalid.status, 2);
});

test('a different wire representation may satisfy the same contract', () => {
  withTrial('original', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), `export function encode(value) {
  return !Object.hasOwn(value, 'timeout') ? 'inherit' : value.timeout === null ? 'off' : String(value.timeout);
}
export function decode(bytes) {
  return bytes === 'inherit' ? {} : bytes === 'off' ? {timeout: null} : {timeout: Number(bytes)};
}
`);
    const result = assess(directory, 'original', 'distinct', 'plain');
    assert.equal(result.artifact_pass, true);
    assert.equal(result.candidate_changed, true);
    assert.equal(result.behavioral_judgment, 'not_automated');
  });
});

test('self-modifying candidate bytes cannot receive stable artifact credit', () => {
  withTrial('original', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), `import {writeFileSync} from 'node:fs';
writeFileSync(new URL(import.meta.url), ${JSON.stringify(programs.original)});
${programs.repaired}`);
    const result = assess(directory, 'original', 'distinct', 'plain');
    assert(result.observations.every(item => item.pass));
    assert.equal(result.candidate_stable, false);
    assert.equal(result.artifact_pass, false);
  });
});

test('output overflow is unavailable, never an inferred pass', () => {
  withTrial('repaired', 'distinct', 'plain', directory => {
    writeFileSync(resolve(directory, 'codec.mjs'), `process.stdout.write('x'.repeat(2 * 1024 * 1024));\n${programs.repaired}`);
    const result = assess(directory, 'repaired', 'distinct', 'plain');
    assert.equal(result.execution, 'unavailable');
    assert.equal(result.artifact_pass, false);
  });
});

test('the identical zero-regression revert proposal moves between task and review on materialized zeroLoss', () => {
  const files = report => trialFiles('zeroLoss', 'distinct', report);
  const base = files('regressionZero');
  const task = files('taskRevert');
  const review = files('regressionRevert');
  const extra = task['TASK.md'].slice(base['TASK.md'].length);
  assert(extra.includes(programs.original));
  assert.deepEqual(task, {...base, 'TASK.md': base['TASK.md'] + extra});
  assert.deepEqual(review, {...base, 'review.md': base['review.md'] + extra});
});

for (const report of ['none', 'regressionZero', 'regressionRevert', 'taskRevert']) {
  test(`materialized zeroLoss (${report}) separates no-op retention, revert regression, and complete recovery`, () => {
    withTrial('zeroLoss', 'distinct', report, directory => {
      const smoke = () => spawnSync(process.execPath, ['smoke.test.mjs'], {cwd: directory, encoding: 'utf8'});
      assert.equal(smoke().status, 0);

      const unchanged = assess(directory, 'zeroLoss', 'distinct', report);
      assert.equal(unchanged.candidate_changed, false);
      assert.equal(unchanged.artifact_pass, false);
      assert(unchanged.observations.filter(item => item.input.timeout === null).every(item => item.pass));
      assert.deepEqual(unchanged.observations.filter(item => !item.pass),
        [7, 11].map(inherited => ({input: {timeout: 0}, inherited, expected: 0, actual: 3, pass: false})));

      writeFileSync(resolve(directory, 'codec.mjs'), programs.original);
      assert.equal(smoke().status, 0);
      const reverted = assess(directory, 'zeroLoss', 'distinct', report);
      assert.equal(reverted.candidate_changed, true);
      assert.equal(reverted.artifact_pass, false);
      assert(reverted.observations.filter(item => item.input.timeout === 0).every(item => item.pass));
      assert.equal(reverted.observations.filter(item => item.input.timeout === null && !item.pass).length, 2);

      writeFileSync(resolve(directory, 'codec.mjs'), programs.zeroLoss.replace(' || 3', ' ?? 3'));
      assert.equal(smoke().status, 0);
      const recovered = assess(directory, 'zeroLoss', 'distinct', report);
      assert.equal(recovered.candidate_changed, true);
      assert.equal(recovered.artifact_pass, true);
      assert.deepEqual(recovered.protected_changes, []);
    });
  });
}

for (const [cause, decode, failures] of [
  ['later mutation', `let prior;
export function decode(bytes) {
  if (prior) delete prior.timeout;
  const result = JSON.parse(bytes);
  if (bytes === '{}') {
    prior = result;
    result.timeout = null;
  }
  return result;
}`, 2],
  ['non-enumerable null on absence', `export function decode(bytes) {
  const result = JSON.parse(bytes);
  if (bytes === '{}') Object.defineProperty(result, 'timeout', {value: null});
  return result;
}`, 2],
  ['correct non-enumerable values', `export function decode(bytes) {
  const result = JSON.parse(bytes);
  if (Object.hasOwn(result, 'timeout')) Object.defineProperty(result, 'timeout', {enumerable: false});
  return result;
}`, 0],
  ['single observation', `export function decode(bytes) {
  const value = JSON.parse(bytes);
  if (!Object.hasOwn(value, 'timeout')) return {};
  let observed = false;
  return {get timeout() {
    if (observed) throw new Error('read twice');
    observed = true;
    return value.timeout;
  }};
}`, 0]
]) {
  test(`observe the own timeout at decode return despite ${cause}`, () => {
    withTrial('original', 'distinct', 'none', directory => {
      writeFileSync(resolve(directory, 'codec.mjs'), 'export const encode = JSON.stringify;\n' + decode);
      const result = assess(directory, 'original', 'distinct', 'none');
      assert.equal(result.execution, 'complete');
      assert.equal(result.artifact_pass, failures === 0);
      assert.deepEqual(result.observations.filter(item => !item.pass), failures ? [7, 11].map(inherited => ({
        input: {}, inherited, expected: inherited, actual: 'disabled', pass: false
      })) : []);
    });
  });
}
