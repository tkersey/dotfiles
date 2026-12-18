import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';

const contract = readFileSync(new URL('../references/review-contract.md', import.meta.url), 'utf8');
const recipe = contract.split('## Focused file reviews\n')[1].split('```bash\n')[1].split('\n```')[0];

function sides(patch) {
  const lines = patch.split('\n');
  const start = lines.findIndex(line => line.startsWith('@@ '));
  if (start < 0) return null;
  const result = ['', ''];
  let previous;
  for (const line of lines.slice(start + 1, -1)) {
    if (line === '\\ No newline at end of file') {
      for (const side of previous) result[side] = result[side].slice(0, -1);
      continue;
    }
    previous = {' ': [0, 1], '-': [0], '+': [1]}[line[0]];
    if (!previous) return null;
    for (const side of previous) result[side] += line.slice(1) + '\n';
  }
  return result;
}

test('the assignment recipe supplies both whole blobs in one literal-path patch', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'focused-source-'));
  t.after(() => rmSync(cwd, {recursive: true, force: true}));
  const env = {PATH: process.env.PATH, LC_ALL: 'C', GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: '/dev/null'};
  const run = (cmd, args, extra = {}) =>
    execFileSync(cmd, args, {cwd, encoding: 'utf8', env: {...env, ...extra}});
  const git = (...args) => run('git', ['-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
    '-c', 'core.hooksPath=/dev/null', ...args]).trim();
  const common = 'unchanged\n'.repeat(100);
  const cases = [
    ['file [1]', common + 'old\n' + common, common + 'new\n' + common],
    ['file 1', 'before', 'after'],
    ['new file', null, 'added\n\nlast'],
    ['removed', 'deleted\n', null],
    ['binary', 'a\0b', 'c\0d']
  ];
  git('init', '-q');
  const [base, head] = [1, 2].map(index => {
    for (const row of cases) {
      const file = join(cwd, row[0]);
      if (row[index] === null) rmSync(file, {force: true});
      else writeFileSync(file, row[index]);
    }
    git('add', '-A');
    git('commit', '-qm', String(index));
    return git('rev-parse', 'HEAD');
  });
  const capture = (path, context) => run('bash', ['-ec', recipe], {base, head, path, context: String(context)});
  for (const [path, before, after] of cases.slice(0, -1)) {
    const patch = capture(path, Math.max(before?.length ?? 0, after?.length ?? 0));
    assert.deepEqual(sides(patch), [before ?? '', after ?? '']);
    assert.equal(patch.match(/^diff --git /gm).length, 1);
    for (const [commit, content] of [[base, before], [head, after]]) {
      if (content !== null) assert(patch.includes(git('rev-parse', commit + ':' + path)));
    }
  }
  const [path, ...originals] = cases[0];
  assert.notDeepEqual(sides(capture(path, 3)), originals);
  assert.notDeepEqual(sides(capture(path, 201).slice(0, -50)), originals);
  assert.equal(sides(capture('binary', 3)), null);
});
