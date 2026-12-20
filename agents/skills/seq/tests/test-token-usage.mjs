#!/usr/bin/env node
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const binary = process.argv[2];
assert.ok(binary, 'usage: node test-token-usage.mjs /absolute/path/to/seq');
const definition = resolve(dirname(fileURLToPath(import.meta.url)), '../definitions/seq/token-usage.json');
const temporary = mkdtempSync(join(tmpdir(), 'seq-token-usage-'));
const env = { ...process.env, CODEX_HOME: join(temporary, 'codex'), SEQ_CACHE_DIR: join(temporary, 'cache') };
mkdirSync(env.CODEX_HOME);
let checks = 0;

function run(args, extraEnv = {}) {
  const result = spawnSync(binary, args, { env: { ...env, ...extraEnv }, encoding: 'utf8', timeout: 15000, maxBuffer: 4 * 1024 * 1024 });
  assert.equal(result.error, undefined, `Seq execution failed: ${result.error}`);
  assert.equal(result.status, 0, `Seq failed (${result.signal ?? result.status}): ${result.stderr}\n${result.stdout}`);
  return JSON.parse(result.stdout);
}

function usage(input, cached, output, reasoning) {
  return { input_tokens: input, cached_input_tokens: cached, output_tokens: output, reasoning_output_tokens: reasoning, total_tokens: input + output };
}

function modern(total = usage(100, 20, 50, 10), last = usage(20, 5, 5, 1)) {
  return { total_token_usage: total, last_token_usage: last };
}

function stamp(second) {
  return `2026-11-01T10:00:${String(second).padStart(2, '0')}Z`;
}

function session(directory, id, observations, parent = null, metadata = {}, tokenOrdinals = []) {
  mkdirSync(directory, { recursive: true });
  const path = join(directory, `${id}.jsonl`);
  const rows = [
    { type: 'session_meta', timestamp: stamp(0), payload: { id, cwd: '/token-fixture', ...(parent === null ? {} : { parent_thread_id: parent }), ...metadata } },
    { type: 'event_msg', timestamp: stamp(1), payload: { type: 'task_started', turn_id: 'turn-1' } },
    ...observations.map((info, index) => ({ type: 'event_msg', ...(tokenOrdinals[index] === undefined ? {} : { ordinal: tokenOrdinals[index] }), timestamp: stamp(index + 2), payload: { type: 'token_count', info } })),
    { type: 'event_msg', timestamp: stamp(59), payload: { type: 'task_complete', turn_id: 'turn-1' } },
  ];
  writeFileSync(path, rows.map(row => JSON.stringify(row)).join('\n') + '\n');
  return path;
}

function observe(selectors, extraEnv = {}) {
  const result = run(['observe', '--definition', definition, '--projection', 'summary', '--format', 'json', ...selectors], extraEnv);
  assert.equal(result.data.schema, 'seq-token-usage-result/v3');
  assert.equal(result.data.rows.length, 1);
  assert.equal(result.data.rows[0].usage_scope, 'observed-owned-usage');
  return result.data.rows[0];
}

function check(name, observations, expected, selectors = []) {
  const path = session(join(temporary, 'cases'), name, observations);
  const actual = observe(['--path', path, ...selectors]);
  for (const [field, value] of Object.entries(expected)) {
    assert.deepEqual(actual[field], value, `${name}: ${field}\n${JSON.stringify(actual)}`);
  }
  checks += 1;
  return actual;
}

const nullTotals = { input_tokens: null, cached_input_tokens: null, output_tokens: null, reasoning_output_tokens: null, total_tokens: null, cached_percentage: null };
const invalid = { verdict: 'invalid', ...nullTotals };
const unavailable = { verdict: 'unavailable', ...nullTotals };

try {
  assert.equal(run(['definition', 'check', '--definition', definition, '--format', 'json']).valid, true);
  assert.equal(run(['explain', '--definition', definition, '--projection', 'summary', '--format', 'json']).strategy.kind, 'partition-lineage-stream');

  check('modern', [modern()], { verdict: 'valid', transition_count: 1, input_tokens: 20, cached_input_tokens: 5, output_tokens: 5, reasoning_output_tokens: 1, total_tokens: 25, cached_percentage: 25 });
  check('exact-repeats', [modern(), modern(), modern()], { verdict: 'valid', candidate_count: 1, transition_count: 1, total_tokens: 25 });
  check('observed-zero', [modern(usage(0, 0, 0, 0), usage(0, 0, 0, 0))], { verdict: 'valid', transition_count: 1, input_tokens: 0, output_tokens: 0, total_tokens: 0, cached_percentage: null });
  check('no-events', [], { ...unavailable, candidate_count: 0, transition_count: 0 });
  check('null-info', [null], { ...unavailable, candidate_count: 1, no_usage_observation_count: 1 });
  check('mixed-null-info', [modern(), null], { verdict: 'valid', total_tokens: 25, transition_count: 1, no_usage_observation_count: 1 });
  check('zero-with-null-info', [modern(usage(0, 0, 0, 0), usage(0, 0, 0, 0)), null], { verdict: 'valid', total_tokens: 0, transition_count: 1, no_usage_observation_count: 1 });
  check('unanchored-last', [{ last_token_usage: usage(20, 5, 5, 1) }], { ...unavailable, unanchored_observation_count: 1 });

  for (const tuple of ['total_token_usage', 'last_token_usage']) {
    for (const counter of ['input_tokens', 'output_tokens', 'total_tokens']) {
      const info = modern();
      delete info[tuple][counter];
      check(`missing-${tuple}-${counter}`, [info], { ...unavailable, missing_core_observation_count: 1 });
    }
    for (const counter of ['cached_input_tokens', 'reasoning_output_tokens']) {
      const info = modern();
      delete info[tuple][counter];
      check(`missing-${tuple}-${counter}`, [info], { ...unavailable, invalid_observation_count: 0, missing_detail_observation_count: 1 });
    }
    for (const counter of ['input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'total_tokens']) {
      const info = modern();
      info[tuple][counter] = -1;
      check(`negative-${tuple}-${counter}`, [info], invalid);
    }
  }

  check('cached-over-input', [modern(usage(100, 90, 50, 10), usage(5, 10, 5, 1))], invalid);
  check('reasoning-over-output', [modern(usage(100, 20, 50, 10), usage(20, 5, 5, 6))], invalid);
  check('cached-predecessor', [modern(usage(100, 90, 50, 10), usage(90, 0, 5, 1))], invalid);
  check('reasoning-predecessor', [modern(usage(100, 20, 50, 40), usage(20, 5, 40, 0))], invalid);
  for (const tuple of ['total_token_usage', 'last_token_usage']) {
    const info = modern();
    info[tuple].total_tokens += 1;
    check(`inconsistent-${tuple}`, [info], invalid);
  }

  const initial = modern(usage(10, 0, 2, 0), usage(10, 0, 2, 0));
  const contradicting = modern(usage(10, 0, 2, 0), usage(20, 0, 2, 0));
  check('invalid-after-repeat', [initial, initial, contradicting], { ...invalid, invalid_observation_count: 1, transition_count: 0 });
  check('invalid-before-repeat', [contradicting, initial, initial], { ...invalid, invalid_observation_count: 1, transition_count: 0 });
  check('conflict-outside-window', [initial, contradicting], { ...invalid, invalid_observation_count: 1 }, ['--until', stamp(3)]);
  check('different-plausible-last', [modern(), modern(usage(100, 20, 50, 10), usage(15, 5, 5, 1))], { ...unavailable, ambiguous_observation_count: 1, invalid_observation_count: 0 });
  const partial = modern();
  delete partial.last_token_usage.cached_input_tokens;
  check('partial-enrichment', [partial, modern()], { ...unavailable, ambiguous_observation_count: 1, invalid_observation_count: 0 });
  check('partial-exact-repeats', [partial, partial], { ...unavailable, candidate_count: 1, ambiguous_observation_count: 0 });

  check('legacy-increasing', [{ total_token_usage: usage(10, 0, 0, 0) }, { total_token_usage: usage(30, 0, 0, 0) }], { ...unavailable, legacy_observation_count: 2 });
  check('legacy-exact-repeats', [{ total_token_usage: usage(10, 0, 0, 0) }, { total_token_usage: usage(10, 0, 0, 0) }], { ...unavailable, legacy_observation_count: 1 });
  check('legacy-modern-same-total', [{ total_token_usage: usage(100, 20, 50, 10) }, modern()], { ...unavailable, candidate_count: 2, legacy_observation_count: 1, transition_count: 1 });

  const timelessPath = session(join(temporary, 'cases'), 'timeless', [modern()]);
  const timelessRows = readFileSync(timelessPath, 'utf8').trim().split('\n').map(line => JSON.parse(line));
  delete timelessRows[2].timestamp;
  writeFileSync(timelessPath, timelessRows.map(row => JSON.stringify(row)).join('\n') + '\n');
  assert.equal(observe(['--path', timelessPath]).total_tokens, 25, 'unbounded accounting does not invent a timestamp requirement');
  for (const selector of ['--since', '--until']) {
    const timeless = observe(['--path', timelessPath, selector, stamp(3)]);
    assert.equal(timeless.verdict, 'unavailable', 'unknown event time cannot establish membership in a bounded window');
    assert.equal(timeless.total_tokens, null);
    assert.equal(timeless.unresolved_time_observation_count, 1);
  }
  checks += 3;

  const timelessNeutralPath = session(join(temporary, 'cases'), 'timeless-neutral', [modern(), null]);
  const timelessNeutralRows = readFileSync(timelessNeutralPath, 'utf8').trim().split('\n').map(line => JSON.parse(line));
  delete timelessNeutralRows[3].timestamp;
  writeFileSync(timelessNeutralPath, timelessNeutralRows.map(row => JSON.stringify(row)).join('\n') + '\n');
  for (const selectors of [['--since', stamp(2)], ['--until', stamp(3)]]) {
    const neutral = observe(['--path', timelessNeutralPath, ...selectors]);
    assert.equal(neutral.verdict, 'valid', 'timestampless neutral metadata must not poison observed usage');
    assert.equal(neutral.total_tokens, 25);
    assert.equal(neutral.unresolved_time_observation_count, 0);
    assert.equal(neutral.no_usage_observation_count, 0, 'unknown-time metadata is not asserted to lie in the selected window');
    assert.equal(neutral.unplaced_no_usage_observation_count, 1);
    assert.equal(neutral.candidate_count, 2, 'an untimed record counts as inside a bounded window');
  }
  checks += 2;

  const large = (marker) => ({ input_tokens: marker, cached_input_tokens: 0, output_tokens: 0, reasoning_output_tokens: 0, total_tokens: marker });
  const largePath = session(join(temporary, 'cases'), 'adjacent-i64', [modern(large('FIRST_I64'), usage(1, 0, 0, 0)), modern(large('NEXT_I64'), usage(1, 0, 0, 0))]);
  writeFileSync(largePath, readFileSync(largePath, 'utf8').replaceAll('"FIRST_I64"', '9007199254740992').replaceAll('"NEXT_I64"', '9007199254740993'));
  const largeTotals = observe(['--path', largePath]);
  assert.equal(largeTotals.verdict, 'valid');
  assert.equal(largeTotals.transition_count, 2, 'distinct cumulative i64 tuples are not collapsed by floating-point conversion');
  assert.equal(largeTotals.total_tokens, 2);
  checks += 1;

  const tree = join(env.CODEX_HOME, 'sessions');
  const first = modern(usage(10, 0, 0, 0), usage(10, 0, 0, 0));
  const next = modern(usage(20, 0, 0, 0), usage(10, 0, 0, 0));
  session(tree, 'root', [first]);
  const child = session(tree, 'child', [first, next], 'root', { subagent_history_start_ordinal: 50 }, [41, 51]);
  session(tree, 'sibling', [first, next], 'root', { subagent_history_start_ordinal: 50 }, [41, 51]);
  session(tree, 'independent', [first]);
  assert.equal(observe(['--root', tree]).total_tokens, 40, 'strict ancestor replay excluded; sibling and independent ownership retained');
  assert.equal(observe(['--root', tree, '--session-id', 'root']).total_tokens, 30, 'selected root includes its descendants only');
  assert.equal(observe(['--path', child]).total_tokens, 10, 'selected child excludes replay owned outside selection');
  assert.equal(observe(['--root', tree, '--since', stamp(3)]).total_tokens, 20, 'ownership precedes time filtering');
  assert.equal(observe(['--root', tree, '--until', stamp(3)]).total_tokens, 20, 'until is exclusive');
  checks += 5;

  const splitTree = join(tree, 'split-tree');
  const controller = session(splitTree, 'controller', [modern(usage(50, 0, 0, 0), usage(50, 0, 0, 0))]);
  session(splitTree, 'history-parent', [first]);
  session(splitTree, 'fork-child', [first, next], 'controller', { forked_from_id: 'history-parent', subagent_history_start_ordinal: 50 }, [41, 51]);
  const third = modern(usage(30, 0, 0, 0), usage(10, 0, 0, 0));
  session(splitTree, 'grandchild', [first, next, third], 'fork-child', { forked_from_id: 'fork-child', subagent_history_start_ordinal: 60 }, [41, 51, 61]);
  assert.equal(observe(['--root', splitTree]).total_tokens, 80);
  assert.equal(observe(['--root', splitTree, '--session-id', 'controller']).total_tokens, 70,
    'control descendants count while external history ancestors only establish ownership');
  assert.equal(observe(['--path', controller]).total_tokens, 70,
    'path and ID selectors preserve the same control scope');
  assert.equal(observe(['--root', splitTree, '--session-id', 'fork-child']).total_tokens, 20);
  checks += 4;

  const collisionTree = join(temporary, 'counter-collision-tree');
  const fourth = modern(usage(40, 0, 0, 0), usage(10, 0, 0, 0));
  session(collisionTree, 'collision-root', [first, next], null, {}, [10, 60]);
  session(collisionTree, 'collision-child', [first, next, third], 'collision-root', {
    forked_from_id: 'collision-root',
    forked_from_ordinal_exclusive: 40,
    subagent_history_start_ordinal: 50,
  }, [41, 51, 61]);
  session(collisionTree, 'collision-grandchild', [first, next, third, fourth], 'collision-child', {
    forked_from_id: 'collision-child',
    subagent_history_start_ordinal: 70,
  }, [41, 51, 61, 71]);
  assert.equal(observe(['--root', collisionTree]).total_tokens, 50,
    'proven child progress survives an identical tuple recorded later by its ancestor');
  assert.equal(observe(['--root', collisionTree, '--session-id', 'collision-child']).total_tokens, 30);
  assert.equal(observe(['--root', collisionTree, '--session-id', 'collision-grandchild']).total_tokens, 10,
    'a positively owned child transition remains indexed for grandchild replay removal');
  checks += 3;

  const repeatedBaselineTree = join(temporary, 'repeated-baseline-tree');
  session(repeatedBaselineTree, 'baseline-root', [first]);
  session(repeatedBaselineTree, 'baseline-child', [first, first, next], 'baseline-root', {
    subagent_history_start_ordinal: 50,
  }, [41, 51, 61]);
  assert.equal(observe(['--root', repeatedBaselineTree]).total_tokens, 20,
    'a baseline repeated after the own-record boundary remains one inherited profile');
  assert.equal(observe(['--root', repeatedBaselineTree, '--session-id', 'baseline-child']).total_tokens, 10);
  checks += 2;

  const unknownCases = [
    ['legacy-position', {}, [], [first, next]],
    ['missing-recorded-ordinal', { subagent_history_start_ordinal: 50 }, [], [first, next]],
    ['missing-history-boundary', {}, [41, 51], [first, next]],
    ['omitted-prefix-baseline', { subagent_history_start_ordinal: 50 }, [51], [first]],
    ['unmatched-inherited-profile', { subagent_history_start_ordinal: 50 }, [41], [next]],
  ];
  for (const [name, metadata, ordinals, observations] of unknownCases) {
    const directory = join(temporary, name);
    session(directory, `${name}-root`, [first]);
    session(directory, `${name}-child`, observations, `${name}-root`, metadata, ordinals);
    const unknown = observe(['--root', directory, '--session-id', `${name}-child`]);
    assert.equal(unknown.verdict, 'unavailable', `${name}: positions and baseline evidence cannot be invented`);
    assert.equal(unknown.total_tokens, null);
    assert.ok(unknown.unavailable_observation_count > 0);
    checks += 1;
  }

  // A child record that is not proven against an earlier observed tuple is owned when it starts a
  // fresh counter (first assertion or zero predecessor) and no ancestor holds an identical record.
  const inheritedTree = join(temporary, 'inherited-baseline-tree');
  session(inheritedTree, 'inherited-root', [first]);
  session(inheritedTree, 'inherited-child', [next], 'inherited-root', { subagent_history_start_ordinal: 50 }, [51]);
  const inherited = observe(['--root', inheritedTree, '--session-id', 'inherited-child']);
  assert.equal(inherited.verdict, 'valid', 'an inherited baseline without a copied record is not replay; the child owns its delta');
  assert.equal(inherited.total_tokens, 10);
  checks += 1;

  const fresh = (total, last = total) => modern(usage(total, 0, 0, 0), usage(last, 0, 0, 0));
  const forkTree = join(temporary, 'zero-start-fork-tree');
  session(forkTree, 'fork-root', [first]);
  session(forkTree, 'zero-fork', [fresh(7), fresh(12, 5)], 'fork-root', { subagent_history_start_ordinal: 50 }, [51, 61]);
  const forkTotals = observe(['--root', forkTree]);
  assert.equal(forkTotals.verdict, 'valid', 'a fork whose counter restarts at zero after its boundary owns its records');
  assert.equal(forkTotals.total_tokens, 22);
  assert.equal(observe(['--root', forkTree, '--session-id', 'zero-fork']).total_tokens, 12);
  checks += 2;

  const workerTree = join(temporary, 'zero-start-worker-tree');
  session(workerTree, 'worker-root', [first]);
  session(workerTree, 'zero-worker', [fresh(7), fresh(12, 5)], 'worker-root');
  const workerTotals = observe(['--root', workerTree]);
  assert.equal(workerTotals.verdict, 'valid', 'a worker without positions owns a fresh counter no ancestor shares');
  assert.equal(workerTotals.total_tokens, 22);
  checks += 1;

  const counterlessTree = join(temporary, 'counterless-parent-tree');
  session(counterlessTree, 'counterless-root', []);
  session(counterlessTree, 'counterless-worker', [fresh(7), fresh(12, 5)], 'counterless-root');
  const counterless = observe(['--root', counterlessTree]);
  assert.equal(counterless.verdict, 'valid', 'a readable parent without counters cannot be the source of a copy');
  assert.equal(counterless.total_tokens, 12);
  checks += 1;

  const collisionStartTree = join(temporary, 'zero-start-collision-tree');
  session(collisionStartTree, 'collision-start-root', [fresh(7)]);
  session(collisionStartTree, 'collision-start-fork', [fresh(7)], 'collision-start-root', { subagent_history_start_ordinal: 50 }, [51]);
  const collisionStart = observe(['--root', collisionStartTree, '--session-id', 'collision-start-fork']);
  assert.equal(collisionStart.verdict, 'unavailable', 'a fresh counter identical to an ancestor record may be a copy');
  assert.equal(collisionStart.total_tokens, null);
  assert.equal(collisionStart.unavailable_observation_count, 1);
  checks += 1;

  const copiedWorkerTree = join(temporary, 'copied-worker-tree');
  session(copiedWorkerTree, 'copied-root', [fresh(7), fresh(12, 5)]);
  session(copiedWorkerTree, 'copied-worker', [fresh(7), fresh(12, 5), fresh(20, 8)], 'copied-root');
  const copiedWorker = observe(['--root', copiedWorkerTree]);
  assert.equal(copiedWorker.verdict, 'unavailable', 'records a positionless child shares with an ancestor are suspected copies, not owned usage');
  assert.equal(copiedWorker.total_tokens, null);
  assert.equal(copiedWorker.unavailable_observation_count, 2);
  checks += 1;

  // Codex writes a context-size marker after compaction: every component zero, a positive total,
  // and the running total unchanged. It asserts no usage and must not conflict with its neighbor.
  const markerInfo = { total_token_usage: usage(10, 0, 0, 0), last_token_usage: { input_tokens: 0, cached_input_tokens: 0, output_tokens: 0, reasoning_output_tokens: 0, total_tokens: 4 } };
  check('compaction-marker', [first, markerInfo, next], { verdict: 'valid', transition_count: 2, total_tokens: 20, no_usage_observation_count: 1, invalid_observation_count: 0, ambiguous_observation_count: 0 });
  const badMarkerCached = { total_token_usage: { input_tokens: 10, cached_input_tokens: 11, output_tokens: 0, reasoning_output_tokens: 0, total_tokens: 10 }, last_token_usage: markerInfo.last_token_usage };
  check('compaction-marker-cached-gt-input', [first, badMarkerCached, next], { verdict: 'invalid', invalid_observation_count: 1, no_usage_observation_count: 0 });
  const badMarkerReasoning = { total_token_usage: { input_tokens: 10, cached_input_tokens: 0, output_tokens: 5, reasoning_output_tokens: 6, total_tokens: 15 }, last_token_usage: markerInfo.last_token_usage };
  check('compaction-marker-reasoning-gt-output', [first, badMarkerReasoning, next], { verdict: 'invalid', invalid_observation_count: 1, no_usage_observation_count: 0 });
  const badMarkerNegative = { total_token_usage: { input_tokens: -1, cached_input_tokens: 0, output_tokens: 1, reasoning_output_tokens: 0, total_tokens: 0 }, last_token_usage: markerInfo.last_token_usage };
  check('compaction-marker-negative-total', [first, badMarkerNegative, next], { verdict: 'invalid', invalid_observation_count: 1, no_usage_observation_count: 0 });
  const markerTree = join(temporary, 'compaction-marker-tree');
  session(markerTree, 'marker-root', [first, markerInfo]);
  session(markerTree, 'marker-fork', [fresh(7)], 'marker-root', { subagent_history_start_ordinal: 50 }, [51]);
  const markerTotals = observe(['--root', markerTree]);
  assert.equal(markerTotals.verdict, 'valid', 'a compaction marker does not leave descendants unresolved');
  assert.equal(markerTotals.total_tokens, 17);
  checks += 1;

  const resetTree = join(temporary, 'counter-reset-tree');
  const five = modern(usage(5, 0, 0, 0), usage(5, 0, 0, 0));
  session(resetTree, 'reset-root', [five]);
  session(resetTree, 'reset-child', [five, modern(usage(20, 0, 0, 0), usage(15, 0, 0, 0)), modern(usage(10, 0, 0, 0), usage(5, 0, 0, 0))], 'reset-root', {
    subagent_history_start_ordinal: 50,
  }, [41, 51, 61]);
  const reset = observe(['--root', resetTree, '--session-id', 'reset-child']);
  assert.equal(reset.verdict, 'unavailable', 'an older compatible snapshot cannot hide a reset from the latest snapshot');
  assert.equal(reset.total_tokens, null);
  assert.equal(reset.invalid_observation_count, 0, 'ownership uncertainty is distinct from a malformed counter tuple');
  checks += 1;

  for (const [name, last] of [['cached-progress', usage(10, 4, 10, 4)], ['reasoning-progress', usage(10, 5, 10, 3)]]) {
    const directory = join(temporary, name);
    const baseline = modern(usage(10, 2, 10, 3), usage(10, 2, 10, 3));
    session(directory, `${name}-root`, [baseline]);
    session(directory, `${name}-child`, [baseline, modern(usage(20, 7, 20, 7), last)], `${name}-root`, {
      subagent_history_start_ordinal: 50,
    }, [41, 51]);
    const mismatched = observe(['--root', directory, '--session-id', `${name}-child`]);
    assert.equal(mismatched.verdict, 'unavailable', `${name}: predecessor equality includes every reported component`);
    assert.equal(mismatched.total_tokens, null);
    assert.equal(mismatched.invalid_observation_count, 0);
    checks += 1;
  }

  const incompleteTree = join(temporary, 'incomplete-tree');
  session(incompleteTree, 'orphan', [first], 'missing-ancestor');
  session(incompleteTree, 'orphan-child', [first, next], 'orphan');
  for (const selectors of [[], ['--session-id', 'orphan-child'], ['--since', stamp(3)]]) {
    const missingParent = observe(['--root', incompleteTree, ...selectors]);
    assert.equal(missingParent.verdict, 'unavailable', 'missing historical evidence cannot become valid usage');
    assert.equal(missingParent.total_tokens, null);
    assert.ok(missingParent.unresolved_ancestry_observation_count > 0);
  }
  checks += 3;

  const repoTree = join(temporary, 'repo-tree');
  const insideRepo = join(temporary, 'inside-repo');
  const outsideRepo = join(temporary, 'outside-repo');
  mkdirSync(insideRepo);
  mkdirSync(outsideRepo);
  session(repoTree, 'outside-history', [first], null, { cwd: outsideRepo });
  session(repoTree, 'inside-child', [first, next], 'outside-history', { cwd: insideRepo, subagent_history_start_ordinal: 50 }, [41, 51]);
  const repoLimited = observe(['--root', repoTree, '--repo', insideRepo]);
  assert.equal(repoLimited.verdict, 'unavailable', 'repo selection cannot hide an unread ancestor');
  assert.equal(repoLimited.total_tokens, null);
  assert.ok(repoLimited.unresolved_ancestry_observation_count > 0);
  assert.equal(observe(['--root', repoTree, '--session-id', 'inside-child']).total_tokens, 10);
  checks += 2;

  const conflictingTree = join(temporary, 'conflicting-tree');
  session(conflictingTree, 'known-history', [first]);
  session(conflictingTree, 'conflicted-child', [first, next], 'controller-one', {
    forked_from_id: 'known-history',
    subagent_history_start_ordinal: 50,
    source: { subagent: { thread_spawn: { parent_thread_id: 'controller-two' } } },
  }, [41, 51]);
  const conflictingParent = observe(['--root', conflictingTree, '--session-id', 'conflicted-child']);
  assert.equal(conflictingParent.verdict, 'unavailable', 'contradictory declarations of one parent relation remain unresolved');
  assert.equal(conflictingParent.total_tokens, null);
  assert.ok(conflictingParent.unresolved_ancestry_observation_count > 0);
  checks += 1;

  const neutralTree = join(temporary, 'neutral-tree');
  session(neutralTree, 'neutral-grandparent', [first]);
  session(neutralTree, 'neutral-root', [null], 'neutral-grandparent');
  session(neutralTree, 'neutral-child', [first, next], 'neutral-root', { subagent_history_start_ordinal: 50 }, [41, 51]);
  const neutralChild = observe(['--root', neutralTree, '--session-id', 'neutral-child']);
  assert.equal(neutralChild.verdict, 'valid', 'replay is proven against any ancestor, past a parent with only neutral records');
  assert.equal(neutralChild.total_tokens, 10);
  assert.equal(neutralChild.unresolved_ancestry_observation_count, 0);
  checks += 1;

  const emptyAncestorTree = join(temporary, 'empty-ancestor-tree');
  session(emptyAncestorTree, 'empty-grandparent', [first]);
  session(emptyAncestorTree, 'empty-root', [], 'empty-grandparent');
  session(emptyAncestorTree, 'empty-root-child', [first, next], 'empty-root', { subagent_history_start_ordinal: 50 }, [41, 51]);
  const emptyAncestor = observe(['--root', emptyAncestorTree, '--session-id', 'empty-root-child']);
  assert.equal(emptyAncestor.verdict, 'valid', 'a readable ancestor with no counters does not block replay proven against an older ancestor');
  assert.equal(emptyAncestor.total_tokens, 10);
  checks += 1;

  const replayTree = join(temporary, 'replay-tree');
  session(replayTree, 'replay-root', [first]);
  session(replayTree, 'replay-only-parent', [first], 'replay-root', { subagent_history_start_ordinal: 50 }, [41]);
  session(replayTree, 'replay-grandchild', [first, next], 'replay-only-parent', { subagent_history_start_ordinal: 50 }, [41, 51]);
  assert.equal(observe(['--root', replayTree, '--session-id', 'replay-only-parent']).total_tokens, 10,
    'observed replayed counters remain parent evidence even when they contribute no owned usage');
  assert.equal(observe(['--root', replayTree, '--session-id', 'replay-grandchild']).total_tokens, 10);
  checks += 2;

  const zeroAncestorTree = join(temporary, 'zero-ancestor-tree');
  const zeroTuple = modern(usage(0, 0, 0, 0), usage(0, 0, 0, 0));
  session(zeroAncestorTree, 'zero-root', [zeroTuple]);
  session(zeroAncestorTree, 'zero-root-child', [zeroTuple, first], 'zero-root', { subagent_history_start_ordinal: 50 }, [41, 51]);
  assert.equal(observe(['--root', zeroAncestorTree, '--session-id', 'zero-root-child']).total_tokens, 10,
    'an observed zero is evidence, unlike no assertion');
  checks += 1;

  const neutralLeafTree = join(temporary, 'neutral-leaf-tree');
  session(neutralLeafTree, 'observed-root', [first]);
  session(neutralLeafTree, 'neutral-leaf', [null], 'observed-root');
  assert.equal(observe(['--root', neutralLeafTree]).total_tokens, 10,
    'neutral leaves do not invalidate known observed transitions');
  checks += 1;

  const uncertainTree = join(temporary, 'uncertain-tree');
  const missingDetails = modern(usage(10, 0, 0, 0), usage(10, 0, 0, 0));
  delete missingDetails.total_token_usage.cached_input_tokens;
  delete missingDetails.last_token_usage.cached_input_tokens;
  session(uncertainTree, 'uncertain-root', [missingDetails, missingDetails]);
  session(uncertainTree, 'known-child', [first, next], 'uncertain-root', { subagent_history_start_ordinal: 50 }, [41, 51]);
  const uncertain = observe(['--root', uncertainTree]);
  assert.equal(uncertain.verdict, 'unavailable', 'unknown ancestor subcounter is not observed zero');
  assert.equal(uncertain.total_tokens, null, 'ambiguous ownership must not sum matching core deltas');
  assert.equal(uncertain.missing_detail_observation_count, 1, 'exact repeats preserve the same missingness once');
  for (const selectors of [['--session-id', 'known-child'], ['--since', stamp(3)]]) {
    const childOnly = observe(['--root', uncertainTree, ...selectors]);
    assert.equal(childOnly.verdict, 'unavailable', 'selection cannot remove unresolved ancestor ownership');
    assert.equal(childOnly.total_tokens, null);
    assert.ok(childOnly.unresolved_ancestry_observation_count > 0);
  }
  checks += 3;

  // Per-request accounting (Claude Code transcripts): each request reports its own usage and is
  // owned by the transcript that recorded its request; copies never own usage.
  const claudeVersion = '2.1.325';
  const claudeStamp = (second) => `2026-11-01T10:${String(Math.floor(second / 60)).padStart(2, '0')}:${String(second % 60).padStart(2, '0')}.000Z`;
  const claudeUsage = (input, read, write, output) => ({ input, read, write, output });
  function claudeSession(directory, id, entries, version = claudeVersion, cwd = '/claude-fixture') {
    const project = join(directory, '-claude-fixture');
    mkdirSync(project, { recursive: true });
    const rows = [];
    let parent = null;
    for (const entry of entries) {
      const at = entry.at;
      if (entry.unanswered) {
        rows.push({ type: 'api-request', id: `rq-${entry.key}`, sessionId: id, timestamp: claudeStamp(at), querySource: 'sdk', requestDigest: `dg-${entry.key}`, version });
        continue;
      }
      const common = { isSidechain: false, sessionId: id, cwd, gitBranch: 'main', userType: 'external', version };
      rows.push({ type: 'user', uuid: `u-${entry.key}`, parentUuid: parent, ...common, timestamp: claudeStamp(at), message: { role: 'user', content: 'Do the task.' }, turnOrigin: 'human' });
      if (entry.authored) {
        rows.push({ type: 'api-request', id: `rq-${entry.key}`, sessionId: id, timestamp: claudeStamp(at + 1), querySource: 'sdk', requestDigest: `dg-${entry.key}`, version });
      }
      const message = { model: 'claude-test-model', type: 'message', role: 'assistant', id: entry.key, stop_reason: entry.final === false ? null : 'end_turn', stop_sequence: null, content: [{ type: 'text', text: 'Done.' }] };
      if (entry.noMessageId) delete message.id;
      if (entry.usage) {
        const { input, read, write, output } = entry.usage;
        const counters = { input_tokens: input, cache_read_input_tokens: read, cache_creation_input_tokens: write, output_tokens: output };
        message.usage = { ...counters, service_tier: 'standard', iterations: [{ type: 'message', ...counters }] };
        if (entry.dropOutput) {
          delete message.usage.output_tokens;
          delete message.usage.iterations[0].output_tokens;
        }
      }
      // Claude Code writes one assistant record per content block; earlier blocks carry no stop reason.
      let blockParent = `u-${entry.key}`;
      for (let block = 0; block < (entry.blocks ?? 1); block += 1) {
        const last = block === (entry.blocks ?? 1) - 1;
        const uuid = last ? `a-${entry.key}` : `a-${entry.key}-${block}`;
        rows.push({ type: 'assistant', uuid, parentUuid: blockParent, ...common, ...(entry.untimed ? {} : { timestamp: claudeStamp(at + 2 + block) }),
          message: last ? message : { ...message, stop_reason: null },
          ...(entry.linked === false ? {} : { requestRef: `rq-${entry.key}`, requestId: `req_rq-${entry.key}`, apiBlockIndex: block }) });
        blockParent = uuid;
      }
      parent = `a-${entry.key}`;
    }
    const path = join(project, `${id}.jsonl`);
    writeFileSync(path, rows.map(row => JSON.stringify(row)).join('\n') + '\n');
    return path;
  }
  const claudeId = (n) => `c${String(n).padStart(7, '0')}-0000-4000-8000-000000000000`;
  const qa = claudeUsage(4, 0, 40, 6);    // input 44, cached 0, cache writes 40, total 50
  const qb = claudeUsage(5, 40, 8, 9);    // input 53, cached 40, cache writes 8, total 62
  const qc = claudeUsage(6, 53, 9, 4);    // input 68, cached 53, cache writes 9, total 72
  const authored = (key, usage, at, extra = {}) => ({ key, usage, at, authored: true, ...extra });
  const copied = (key, usage, at, extra = {}) => ({ key, usage, at, authored: false, ...extra });
  function perRequest(name, sessions, selectors = []) {
    const directory = join(temporary, 'claude', name);
    const paths = sessions.map(([id, entries]) => claudeSession(directory, id, entries));
    return { paths, result: observe(['--root', directory, ...selectors]) };
  }
  function expectRequests(name, actual, expected) {
    for (const [field, value] of Object.entries(expected)) {
      assert.deepEqual(actual[field], value, `${name}: ${field}\n${JSON.stringify(actual)}`);
    }
    checks += 1;
  }

  const single = perRequest('authored', [[claudeId(1), [authored('msg_a', qa, 0), authored('msg_b', qb, 10)]]]).result;
  expectRequests('authored', single, {
    verdict: 'valid', usage_count: 2, request_count: 2, transition_count: 0,
    input_tokens: 97, cached_input_tokens: 40, cache_creation_input_tokens: 48, output_tokens: 15, total_tokens: 112,
    cached_percentage: 40 / 97 * 100, unresolved_ancestry_observation_count: 0, unanchored_observation_count: 0,
  });

  const forkSessions = [
    [claudeId(2), [authored('msg_p1', qa, 0), authored('msg_p2', qb, 10)]],
    [claudeId(3), [copied('msg_p1', qa, 0), copied('msg_p2', qb, 10), authored('msg_c1', qc, 70)]],
  ];
  const fork = perRequest('fork', forkSessions);
  expectRequests('fork-root', fork.result, { verdict: 'valid', request_count: 3, total_tokens: 184, replayed_observation_count: 2 });
  expectRequests('fork-child-path', observe(['--path', fork.paths[1]]),
    { verdict: 'valid', request_count: 1, total_tokens: 72, replayed_observation_count: 2, unresolved_ancestry_observation_count: 0 });
  expectRequests('fork-parent-path', observe(['--path', fork.paths[0]]), { verdict: 'valid', request_count: 2, total_tokens: 112 });
  expectRequests('fork-child-alone', perRequest('fork-child-alone', [forkSessions[1]]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 72, replayed_observation_count: 2 });
  expectRequests('fork-window', perRequest('fork-window', forkSessions, ['--since', claudeStamp(60)]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 72 });
  expectRequests('fork-until', perRequest('fork-until', forkSessions, ['--until', claudeStamp(12)]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, candidate_count: 2, replayed_observation_count: 1 });

  for (const [label, extra] of [['unplaced', {}], ['unlinked', { linked: false }]]) {
    const shared = [
      [claudeId(4), [copied('msg_u', qa, 0, extra)]],
      [claudeId(5), [copied('msg_u', qa, 0, extra)]],
    ];
    const copies = perRequest(`${label}-copies`, shared);
    expectRequests(`${label}-copies-root`, copies.result, { verdict: 'valid', request_count: 1, total_tokens: 50 });
    expectRequests(`${label}-copies-split`, observe(['--root', join(temporary, 'claude', `${label}-copies`), '--session-id', claudeId(4)]),
      { verdict: 'unavailable', total_tokens: null, unresolved_ownership_observation_count: 1 });
    expectRequests(`${label}-copies-path`, observe(['--path', copies.paths[1]]),
      { verdict: 'unavailable', total_tokens: null, unresolved_ownership_observation_count: 1 });
    expectRequests(`${label}-conflicting-copies`, perRequest(`${label}-conflict`, [
      [claudeId(6), [copied('msg_v', qa, 0, extra)]],
      [claudeId(7), [copied('msg_v', qb, 0, extra)]],
    ]).result, { verdict: 'unavailable', total_tokens: null, ambiguous_observation_count: 1 });
  }

  expectRequests('two-authors', perRequest('two-authors', [
    [claudeId(8), [authored('msg_k', qa, 0)]],
    [claudeId(9), [authored('msg_k', qa, 0)]],
  ]).result, { verdict: 'unavailable', total_tokens: null, unresolved_ownership_observation_count: 1 });

  // A copy never affects the verdict of the session that holds it, whatever its counters say.
  for (const [label, copiedEntry] of [
    ['replayed-incomplete', (at) => copied('msg_m', qb, at, { dropOutput: true })],
    ['replayed-invalid', (at) => copied('msg_m', claudeUsage(5, 0, 0, -1), at)],
  ]) {
    const holder = perRequest(label, [[claudeId(20), [copiedEntry(0), authored('msg_c1', qc, 70)]]]);
    expectRequests(`${label}-path`, observe(['--path', holder.paths[0]]),
      { verdict: 'valid', request_count: 1, total_tokens: 72, replayed_observation_count: 1,
        missing_core_observation_count: 0, invalid_observation_count: 0 });
  }
  expectRequests('provisional-incomplete', perRequest('provisional-incomplete', [[claudeId(21),
    [authored('msg_a', qa, 0), authored('msg_q', qb, 10, { final: false, dropOutput: true })]]]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, provisional_observation_count: 1, missing_core_observation_count: 0 });
  // Once a key has an author, other rows of that key are copies, whatever their own counters say.
  for (const [label, extra] of [['unplaced', {}], ['unlinked', { linked: false }]]) {
    expectRequests(`authored-key-bad-${label}-copy`, perRequest(`authored-key-bad-${label}-copy`, [
      [claudeId(28), [authored('msg_k', qa, 0)]],
      [claudeId(29), [copied('msg_k', claudeUsage(4, 0, 40, -1), 0, extra)]],
    ]).result, { verdict: 'valid', request_count: 1, total_tokens: 50, replayed_observation_count: 1, invalid_observation_count: 0 });
  }
  // A response written as several content-block records is one request.
  expectRequests('multi-block', perRequest('multi-block', [[claudeId(33), [authored('msg_a', qa, 0, { blocks: 3 }), authored('msg_b', qb, 20)]]]).result,
    { verdict: 'valid', candidate_count: 2, request_count: 2, total_tokens: 112, ambiguous_observation_count: 0, provisional_observation_count: 0, inferred_final_observation_count: 0 });
  expectRequests('multi-block-unlinked', perRequest('multi-block-unlinked', [[claudeId(34), [authored('msg_a', qa, 0, { blocks: 3, linked: false })]]]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, ambiguous_observation_count: 0 });
  // Ambiguity counts requests, not extra profiles.
  expectRequests('three-disagreeing-copies', perRequest('three-disagreeing-copies', [
    [claudeId(35), [copied('msg_v', qa, 0)]],
    [claudeId(36), [copied('msg_v', qb, 0)]],
    [claudeId(37), [copied('msg_v', qc, 0)]],
  ]).result, { verdict: 'unavailable', total_tokens: null, ambiguous_observation_count: 1 });
  // A request that could neither count nor change the verdict never leaves ownership or agreement unresolved.
  const narrowedNoUsage = perRequest('narrowed-unowned-no-usage', [[claudeId(39), [authored('msg_a', qa, 0), copied('msg_n', null, 10)]]]);
  expectRequests('narrowed-unowned-no-usage', observe(['--path', narrowedNoUsage.paths[0]]),
    { verdict: 'valid', request_count: 1, total_tokens: 50, unresolved_ownership_observation_count: 0, no_usage_observation_count: 1 });
  // Countable provisional copies of an unowned key must agree like any other evidence.
  expectRequests('provisional-copies-disagree', perRequest('provisional-copies-disagree', [
    [claudeId(40), [authored('msg_a', qa, 0)]],
    [claudeId(41), [copied('msg_p', qa, 10, { final: false })]],
    [claudeId(42), [copied('msg_p', qb, 10, { final: false })]],
  ]).result, { verdict: 'unavailable', total_tokens: null, ambiguous_observation_count: 1 });
  expectRequests('incomplete-provisional-copies-disagree', perRequest('incomplete-provisional-copies-disagree', [
    [claudeId(55), [authored('msg_a', qa, 0)]],
    [claudeId(56), [copied('msg_p', qa, 10, { final: false, dropOutput: true })]],
    [claudeId(57), [copied('msg_p', qb, 10, { final: false, dropOutput: true })]],
  ]).result, { verdict: 'valid', request_count: 1, total_tokens: 50, ambiguous_observation_count: 0, provisional_observation_count: 1 });
  expectRequests('no-usage-two-authors', perRequest('no-usage-two-authors', [
    [claudeId(43), [authored('msg_a', qa, 0), authored('msg_d', null, 10)]],
    [claudeId(44), [authored('msg_d', null, 10)]],
  ]).result, { verdict: 'valid', request_count: 1, total_tokens: 50, unresolved_ownership_observation_count: 0 });
  // Key-level diagnostics count every class a key's rows show, whatever their order.
  expectRequests('mixed-non-counting-copies', perRequest('mixed-non-counting-copies', [
    [claudeId(45), [authored('msg_a', qa, 0)]],
    [claudeId(46), [copied('msg_m', qb, 10, { final: false, dropOutput: true })]],
    [claudeId(47), [copied('msg_m', null, 10)]],
  ]).result, { verdict: 'valid', request_count: 1, total_tokens: 50, provisional_observation_count: 1, no_usage_observation_count: 1 });
  // A keyless row that changes the verdict also reports unresolved time, as in cumulative accounting.
  expectRequests('untimed-keyless-invalid', perRequest('untimed-keyless-invalid', [[claudeId(38), [authored('msg_a', qa, 0), authored('msg_z', qb, 10, { noMessageId: true, untimed: true })]]],
    ['--since', claudeStamp(0)]).result,
    { verdict: 'invalid', total_tokens: null, unresolved_time_observation_count: 1 });
  // In a bounded window, a missing timestamp blocks only a request that would count or change the verdict.
  expectRequests('untimed-no-usage', perRequest('untimed-no-usage', [[claudeId(30), [authored('msg_a', qa, 0), authored('msg_n', null, 10, { untimed: true })]]],
    ['--since', claudeStamp(0)]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, unresolved_time_observation_count: 0, unplaced_no_usage_observation_count: 1, no_usage_observation_count: 0 });
  expectRequests('untimed-provisional', perRequest('untimed-provisional', [[claudeId(31), [authored('msg_a', qa, 0), authored('msg_q', qb, 10, { final: false, dropOutput: true, untimed: true })]]],
    ['--since', claudeStamp(0)]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, unresolved_time_observation_count: 0, provisional_observation_count: 1 });
  expectRequests('untimed-eligible', perRequest('untimed-eligible', [[claudeId(32), [authored('msg_a', qa, 0), authored('msg_u', qb, 10, { untimed: true })]]],
    ['--since', claudeStamp(0)]).result,
    { verdict: 'unavailable', total_tokens: null, unresolved_time_observation_count: 1 });
  // Authorship comes from every keyed "here" row, whatever its class.
  expectRequests('provisional-author', perRequest('provisional-author', [
    [claudeId(24), [authored('msg_a', qb, 0), authored('msg_k', qa, 10, { final: false, dropOutput: true })]],
    [claudeId(25), [copied('msg_k', qa, 10)]],
  ]).result, { verdict: 'valid', request_count: 1, total_tokens: 62, provisional_observation_count: 1 });
  expectRequests('ineligible-second-author', perRequest('ineligible-second-author', [
    [claudeId(26), [authored('msg_d', qa, 0)]],
    [claudeId(27), [authored('msg_d', qa, 0, { final: false })]],
  ]).result, { verdict: 'unavailable', total_tokens: null, unresolved_ownership_observation_count: 1 });
  // A copy made on resume can carry a later timestamp: the request's time is its earliest record.
  const restamped = [
    [claudeId(22), [copied('msg_t', qa, 0)]],
    [claudeId(23), [copied('msg_t', qa, 30)]],
    [claudeId(48), [authored('msg_a', qb, 60)]],
  ];
  expectRequests('restamped-copies', perRequest('restamped-copies', restamped).result,
    { verdict: 'valid', request_count: 2, total_tokens: 112, ambiguous_observation_count: 0 });
  expectRequests('restamped-copies-window', perRequest('restamped-copies-window', restamped, ['--since', claudeStamp(20)]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 62, candidate_count: 2 });
  // Position does not decide finality: a provisional request followed by a later request counts the same way.
  expectRequests('superseded-provisional', perRequest('superseded-provisional', [[claudeId(49), [authored('msg_q', qb, 0, { final: false }), authored('msg_a', qa, 10)]]]).result,
    { verdict: 'valid', request_count: 2, total_tokens: 112, inferred_final_observation_count: 1, provisional_observation_count: 0 });
  // A narrowed selection places an unowned request in time by its own record.
  const narrowedOld = perRequest('narrowed-unowned-outside-window', [[claudeId(53), [copied('msg_old', qa, 0, { linked: false }), authored('msg_new', qb, 60)]]]);
  expectRequests('narrowed-unowned-outside-window',
    observe(['--root', join(temporary, 'claude', 'narrowed-unowned-outside-window'), '--session-id', claudeId(53), '--since', claudeStamp(30)]),
    { verdict: 'valid', request_count: 1, total_tokens: 62, unresolved_ownership_observation_count: 0 });
  expectRequests('narrowed-unowned-inside-window', observe(['--path', narrowedOld.paths[0]]),
    { verdict: 'unavailable', total_tokens: null, unresolved_ownership_observation_count: 1 });
  expectRequests('superseded-by-unanswered', perRequest('superseded-by-unanswered', [[claudeId(52), [authored('msg_q', qb, 0, { final: false }), { key: 'msg_x', at: 10, unanswered: true }]]]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 62, inferred_final_observation_count: 1, provisional_observation_count: 0, no_usage_observation_count: 1 });
  expectRequests('resumed-copy-finishes-provisional', perRequest('resumed-copy-finishes-provisional', [
    [claudeId(50), [copied('msg_x', qa, 0, { final: false, linked: false })]],
    [claudeId(51), [copied('msg_x', qa, 0, { final: false, linked: false }), copied('msg_y', qb, 30, { linked: false })]],
  ]).result, { verdict: 'valid', request_count: 2, total_tokens: 112, inferred_final_observation_count: 1, provisional_observation_count: 0, ambiguous_observation_count: 0 });

  // A provisional request with complete counters counts as inferred final, even as its session's last request.
  expectRequests('provisional', perRequest('provisional', [[claudeId(10), [authored('msg_a', qa, 0), authored('msg_q', qb, 10, { final: false })]]]).result,
    { verdict: 'valid', request_count: 2, total_tokens: 112, inferred_final_observation_count: 1, provisional_observation_count: 0 });
  expectRequests('only-provisional', perRequest('only-provisional', [[claudeId(11), [authored('msg_q', qb, 0, { final: false })]]]).result,
    { verdict: 'valid', usage_count: 1, total_tokens: 62, inferred_final_observation_count: 1, provisional_observation_count: 0 });
  expectRequests('only-provisional-incomplete', perRequest('only-provisional-incomplete', [[claudeId(54), [authored('msg_q', qb, 0, { final: false, dropOutput: true })]]]).result,
    { verdict: 'unavailable', usage_count: 0, total_tokens: null, provisional_observation_count: 1, missing_core_observation_count: 0 });
  expectRequests('no-usage', perRequest('no-usage', [[claudeId(12), [authored('msg_a', qa, 0), authored('msg_n', null, 10)]]]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, no_usage_observation_count: 1 });
  expectRequests('unanswered', perRequest('unanswered', [[claudeId(13), [authored('msg_a', qa, 0), { key: 'msg_x', at: 10, unanswered: true }]]]).result,
    { verdict: 'valid', request_count: 1, total_tokens: 50, no_usage_observation_count: 1 });
  expectRequests('incomplete-usage', perRequest('incomplete-usage', [[claudeId(14), [authored('msg_a', qa, 0), authored('msg_m', qb, 10, { dropOutput: true })]]]).result,
    { verdict: 'unavailable', total_tokens: null, missing_core_observation_count: 1 });
  expectRequests('invalid-usage', perRequest('invalid-usage', [[claudeId(15), [authored('msg_a', qa, 0), authored('msg_i', claudeUsage(5, 0, 0, -1), 10)]]]).result,
    { verdict: 'invalid', total_tokens: null, invalid_observation_count: 1 });
  expectRequests('empty-claude', perRequest('empty-claude', [[claudeId(16), [{ key: 'msg_x', at: 0, unanswered: true }]]]).result,
    { verdict: 'unavailable', usage_count: 0, total_tokens: null });

  const claudeRepo = join(temporary, 'claude-repo');
  mkdirSync(claudeRepo);
  const repoRoot = join(temporary, 'claude', 'repo-scope');
  claudeSession(repoRoot, claudeId(17), [authored('msg_r', qa, 0)], claudeVersion, claudeRepo);
  claudeSession(repoRoot, claudeId(18), [authored('msg_s', qb, 0)]);
  expectRequests('repo-authored', observe(['--root', repoRoot, '--repo', claudeRepo]), { verdict: 'valid', request_count: 1, total_tokens: 50 });
  claudeSession(repoRoot, claudeId(19), [copied('msg_w', qc, 0)], claudeVersion, claudeRepo);
  expectRequests('repo-unplaced', observe(['--root', repoRoot, '--repo', claudeRepo]),
    { verdict: 'unavailable', total_tokens: null, unresolved_ownership_observation_count: 1 });
  expectRequests('root-unplaced', observe(['--root', repoRoot]), { verdict: 'valid', request_count: 3, total_tokens: 184 });

  const codexOnly = observe(['--root', tree]);
  assert.deepEqual(observe(['--source', 'codex']), codexOnly, '--source selects the adapter corpus for this definition');
  checks += 1;
  assert.equal(codexOnly.cache_creation_input_tokens, null, 'cumulative counters do not report cache writes; unknown is not zero');
  assert.equal(codexOnly.request_count, 0);
  assert.equal(codexOnly.usage_count, codexOnly.transition_count);
  checks += 1;

  const agyId = (n) => `9a000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
  const agyStamp = (sec) => `2026-11-10T10:00:${String(sec).padStart(2, '0')}Z`;
  function writeAgy(appDir, id, records) {
    const logs = join(appDir, 'brain', id, '.system_generated', 'logs');
    mkdirSync(logs, { recursive: true });
    const p = join(logs, 'transcript_full.jsonl');
    writeFileSync(p, records.map(r => JSON.stringify(r)).join('\n') + '\n');
    return p;
  }
  function writeAgySidecar(appDir, parentId, childId, workspaceUri = 'file:///agy-repo') {
    const sub = join(appDir, 'brain', parentId, '.system_generated', 'subagents');
    mkdirSync(sub, { recursive: true });
    writeFileSync(join(sub, `${childId}.json`), JSON.stringify({
      conversationId: childId,
      spawnStepIndex: 1,
      state: 'DONE',
      subagentDescriptor: { typeName: 'research', role: 'Auditor' },
      workspaceUris: [workspaceUri],
    }) + '\n');
  }

  const agyApp = join(temporary, 'agy-tree');
  const agyRootId = agyId(1);
  const agyWorkerId = agyId(2);
  const agySubId = agyId(3);
  const agyRootPath = writeAgy(agyApp, agyRootId, [
    { step_index: 0, source: 'USER_EXPLICIT', type: 'USER_INPUT', status: 'DONE', created_at: agyStamp(0), content: 'start' },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(1), model: 'gemini-3-pro', content: '',
      input_tokens: 10, cache_read_tokens: 40, output_tokens: 5,
      tool_calls: [{ name: 'invoke_subagent', args: { TypeName: 'research', Role: 'Auditor', Workspace: 'inherit' } }] },
    { step_index: 2, source: 'SYSTEM', type: 'GENERIC', status: 'DONE', created_at: agyStamp(2),
      content: `Created the following subagent:\n{"conversationId":"${agyWorkerId}","workspaceUris":["file:///agy-repo"]}` },
    { step_index: 3, source: 'SYSTEM', type: 'CHECKPOINT', status: 'DONE', created_at: agyStamp(10), model: 'gemini-3-pro',
      input_tokens: 10, cache_read_tokens: 5, output_tokens: 3 },
    { step_index: 4, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(20), model: 'gemini-3-pro', content: 'done',
      input_tokens: 20, cache_read_tokens: 80, output_tokens: 15 },
  ]);
  writeAgySidecar(agyApp, agyRootId, agyWorkerId);
  const agyWorkerPath = writeAgy(agyApp, agyWorkerId, [
    { step_index: 0, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', created_at: agyStamp(2),
      content: `[Message] timestamp=${agyStamp(2)} sender=${agyRootId} priority=MESSAGE_PRIORITY_HIGH content=go` },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(12), model: 'gemini-3-pro', content: '',
      input_tokens: 5, cache_read_tokens: 15, output_tokens: 10,
      tool_calls: [{ name: 'invoke_subagent', args: { TypeName: 'self', Role: 'Leaf', Workspace: 'inherit' } }] },
    { step_index: 2, source: 'SYSTEM', type: 'GENERIC', status: 'DONE', created_at: agyStamp(13),
      content: `Created the following subagent:\n{"conversationId":"${agySubId}","workspaceUris":["file:///agy-repo"]}` },
    { step_index: 3, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(14), model: 'gemini-3-pro', content: 'no-usage-final' },
  ]);
  writeAgySidecar(agyApp, agyWorkerId, agySubId);
  writeAgy(agyApp, agySubId, [
    { step_index: 0, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', created_at: agyStamp(13),
      content: `[Message] timestamp=${agyStamp(13)} sender=${agyWorkerId} priority=MESSAGE_PRIORITY_HIGH content=leaf` },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'CANCELED', created_at: agyStamp(25), model: 'gemini-3-flash', content: 'partial',
      input_tokens: 2, cache_read_tokens: 8, output_tokens: 4 },
  ]);

  const expectedAgyTree = {
    verdict: 'valid',
    usage_count: 5,
    request_count: 5,
    transition_count: 0,
    input_tokens: 195,
    cached_input_tokens: 148,
    cache_creation_input_tokens: null,
    output_tokens: 37,
    reasoning_output_tokens: null,
    total_tokens: 232,
    cached_percentage: 148 / 195 * 100,
    inferred_final_observation_count: 1,
    no_usage_observation_count: 1,
    unresolved_ancestry_observation_count: 0,
  };
  expectRequests('agy-source', observe(['--source', 'antigravity'], { ANTIGRAVITY_APP_DATA_DIR: agyApp }), expectedAgyTree);
  expectRequests('agy-root', observe(['--root', join(agyApp, 'brain')]), expectedAgyTree);
  expectRequests('agy-path-root', observe(['--path', agyRootPath]), expectedAgyTree);
  expectRequests('agy-session-id-root', observe(['--source', 'antigravity', '--session-id', agyRootId], { ANTIGRAVITY_APP_DATA_DIR: agyApp }), expectedAgyTree);
  expectRequests('agy-repo', observe(['--source', 'antigravity', '--repo', '/agy-repo'], { ANTIGRAVITY_APP_DATA_DIR: agyApp }), expectedAgyTree);
  expectRequests('agy-path-worker-subtree', observe(['--path', agyWorkerPath]), {
    verdict: 'valid',
    request_count: 2,
    input_tokens: 30,
    cached_input_tokens: 23,
    output_tokens: 14,
    total_tokens: 44,
    inferred_final_observation_count: 1,
    no_usage_observation_count: 1,
  });
  expectRequests('agy-window', observe(['--source', 'antigravity', '--since', agyStamp(10), '--until', agyStamp(21)], { ANTIGRAVITY_APP_DATA_DIR: agyApp }), {
    verdict: 'valid',
    request_count: 3,
    input_tokens: 135,
    cached_input_tokens: 100,
    output_tokens: 28,
    total_tokens: 163,
  });

  const agyInvalidApp = join(temporary, 'agy-invalid');
  writeAgy(agyInvalidApp, agyId(10), [
    { step_index: 0, source: 'USER_EXPLICIT', type: 'USER_INPUT', status: 'DONE', created_at: agyStamp(0), content: 'bad' },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(1), model: 'gemini-3-pro', content: 'x',
      input_tokens: -1, cache_read_tokens: 0, output_tokens: 5 },
  ]);
  expectRequests('agy-negative-invalid', observe(['--source', 'antigravity'], { ANTIGRAVITY_APP_DATA_DIR: agyInvalidApp }), {
    verdict: 'invalid',
    total_tokens: null,
    invalid_observation_count: 1,
  });

  const agyCorruptApp = join(temporary, 'agy-corrupt');
  writeAgy(agyCorruptApp, agyId(20), [
    { step_index: 0, source: 'USER_EXPLICIT', type: 'USER_INPUT', status: 'DONE', created_at: agyStamp(0), content: 'root' },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(1), model: 'gemini-3-pro', content: 'ok',
      input_tokens: 10, cache_read_tokens: 0, output_tokens: 2 },
  ]);
  mkdirSync(join(agyCorruptApp, 'brain', agyId(20), '.system_generated', 'subagents'), { recursive: true });
  writeFileSync(join(agyCorruptApp, 'brain', agyId(20), '.system_generated', 'subagents', `${agyId(21)}.json`), '{corrupt');
  writeAgy(agyCorruptApp, agyId(21), [
    { step_index: 0, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', created_at: agyStamp(2),
      content: `[Message] timestamp=${agyStamp(2)} sender=${agyId(20)} priority=MESSAGE_PRIORITY_HIGH content=w` },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(3), model: 'gemini-3-pro', content: 'done',
      input_tokens: 4, cache_read_tokens: 6, output_tokens: 3 },
  ]);
  expectRequests('agy-corrupt-sidecar-conflict', observe(['--source', 'antigravity'], { ANTIGRAVITY_APP_DATA_DIR: agyCorruptApp }), {
    verdict: 'unavailable',
    total_tokens: null,
    unresolved_ancestry_observation_count: 1,
  });

  const agyOrphanApp = join(temporary, 'agy-orphan');
  writeAgySidecar(agyOrphanApp, agyId(30), agyId(31));
  writeAgy(agyOrphanApp, agyId(31), [
    { step_index: 0, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', created_at: agyStamp(2),
      content: `[Message] timestamp=${agyStamp(2)} sender=${agyId(30)} priority=MESSAGE_PRIORITY_HIGH content=orphan` },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: agyStamp(3), model: 'gemini-3-pro', content: 'done',
      input_tokens: 4, cache_read_tokens: 6, output_tokens: 3 },
  ]);
  expectRequests('agy-missing-parent-conflict', observe(['--source', 'antigravity'], { ANTIGRAVITY_APP_DATA_DIR: agyOrphanApp }), {
    verdict: 'unavailable',
    total_tokens: null,
    unresolved_ancestry_observation_count: 1,
  });

  const symRoot = join(temporary, 'sym-home');
  mkdirSync(join(symRoot, '.agents'), { recursive: true });
  mkdirSync(join(symRoot, '.claude'), { recursive: true });
  const realPkgDir = resolve(dirname(fileURLToPath(import.meta.url)), '..');
  const realSkillsDir = resolve(realPkgDir, '..');
  const hop1 = join(symRoot, '.agents', 'skills');
  const hop2 = join(symRoot, '.claude', 'skills');
  symlinkSync(realSkillsDir, hop1);
  symlinkSync(hop1, hop2);
  const directCheck = run(['definition', 'check', '--definition', definition, '--format', 'json']);
  const symCheck = run(['definition', 'check', '--definition', join(hop2, 'seq/definitions/seq/token-usage.json'), '--format', 'json']);
  assert.equal(symCheck.valid, true);
  assert.equal(symCheck.definition.digest, directCheck.definition.digest);
  const nonSkillsLink = join(symRoot, 'non-skills-seq');
  symlinkSync(realPkgDir, nonSkillsLink);
  const rejected = spawnSync(binary, ['definition', 'check', '--definition', join(nonSkillsLink, 'definitions/seq/token-usage.json'), '--format', 'json'], { env, encoding: 'utf8', timeout: 15000 });
  assert.notEqual(rejected.status, 0);
  const rejectedJson = JSON.parse(rejected.stdout);
  assert.equal(rejectedJson.valid, false);
  assert.ok(rejectedJson.errors.some((e) => e.code === 'SymlinkDefinitionPath'));
  checks += 1;

  console.log(`Passed ${checks} token-usage regression cases.`);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
