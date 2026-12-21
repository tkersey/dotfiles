#!/usr/bin/env node
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const binary = process.argv[2];
assert.ok(binary, 'usage: node test-continuation.mjs /absolute/path/to/seq');
const skillRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const catalogDefinition = join(skillRoot, 'definitions/seq/session-catalog.json');
const briefDefinition = join(skillRoot, 'definitions/seq/session-brief.json');
const execWrapperPath = join(skillRoot, 'tests/fixtures/tool-evidence.jsonl');

const temporary = mkdtempSync(join(tmpdir(), 'seq-continuation-'));
const home = join(temporary, 'home');
const codexHome = join(home, '.codex');
const claudeHome = join(home, '.claude');
const antigravityApp = join(home, '.gemini', 'antigravity-cli');
const piAgent = join(home, '.pi', 'agent');
const piWorkspace = join(temporary, 'pi-repo');
const codexCorpus = join(codexHome, 'sessions');
const claudeCorpus = join(claudeHome, 'projects');
const detached = join(temporary, 'detached');
const workspace = '/continuation-fixture';

const inheritedHarnessVariables = [
  'CODEX_THREAD_ID',
  'CLAUDE_CODE_SESSION_ID',
  'ANTIGRAVITY_CONVERSATION_ID',
  'PI_SESSION_ID',
  'PI_SESSION_FILE',
  'PI_CODING_AGENT_SESSION_DIR',
];
const env = {
  ...Object.fromEntries(Object.entries(process.env).filter(([name]) => !inheritedHarnessVariables.includes(name))),
  HOME: home,
  CODEX_HOME: codexHome,
  CLAUDE_CONFIG_DIR: claudeHome,
  ANTIGRAVITY_APP_DATA_DIR: antigravityApp,
  PI_CODING_AGENT_DIR: piAgent,
  SEQ_CACHE_DIR: join(temporary, 'cache'),
};
for (const directory of [codexCorpus, claudeCorpus, join(antigravityApp, 'brain'), join(piAgent, 'sessions'), detached]) {
  mkdirSync(directory, { recursive: true });
}
let invocations = 0;

const lineageFields = [
  'is_external_worker',
  'is_inline_worker',
  'root_session_id',
  'parent_session_id',
  'parent_relation',
  'control_parent_session_id',
  'forked_from_session_id',
  'subagent_history_start_ordinal',
  'lineage_conflict',
  'has_non_linear_branches',
];
const summaryFields = [
  'session_id',
  'path',
  'source_adapter',
  'start_time',
  'end_time',
  'cwd',
  'git_branch',
  'git_commit_hash',
  'git_repository_url',
  'model',
  'model_provider',
  'thread_name',
  'turn_count',
  'total_tokens',
  'is_ongoing',
  'status_reason',
  'spawned_worker_count',
  'first_user_prompt',
  'last_user_prompt',
  'workspace_paths_json',
  'artifact_paths_json',
  ...lineageFields,
];

function run(args, identities) {
  const result = spawnSync(binary, args, { env: { ...env, ...identities }, encoding: 'utf8', timeout: 30000, maxBuffer: 32 * 1024 * 1024 });
  assert.equal(result.error, undefined, `Seq execution failed: ${result.error}`);
  assert.equal(result.status, 0, `Seq failed (${result.signal ?? result.status}): ${result.stderr}\n${result.stdout}`);
  invocations += 1;
  return JSON.parse(result.stdout);
}

function observe(definition, projection, schema, selectors, parameters = {}, identities) {
  const bindings = Object.entries(parameters).flatMap(([name, value]) => ['--param', `${name}=${value}`]);
  const envelope = run(['observe', '--definition', definition, ...selectors, ...bindings, '--projection', projection, '--format', 'json'], identities);
  assert.strictEqual(envelope.authority_granted, false);
  assert.equal(envelope.data.schema, schema);
  return envelope;
}

function brief(projection, path, parameters) {
  return observe(briefDefinition, projection, `seq-session-brief-${projection}/v1`, ['--path', path], parameters);
}

function briefRows(projection, path, parameters) {
  return brief(projection, path, parameters).data.rows;
}

function projectionDigest(path) {
  const digests = ['summary', 'turns', 'activity', 'turn-detail'].map(projection => brief(projection, path).corpus.digest);
  assert.equal(typeof digests[0], 'string');
  assert.equal(new Set(digests).size, 1, 'an unchanged session keeps one corpus digest across projections');
  return digests[0];
}

function catalogRows(parameters, selectors = [], identities) {
  return observe(catalogDefinition, 'rows', 'seq-session-catalog-result/v1', ['--source', 'all', ...selectors], parameters, identities).data.rows;
}

function writeJsonl(path, records) {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, records.map(record => JSON.stringify(record)).join('\n') + '\n');
  return path;
}

function secondsFrom(start) {
  const epoch = Date.parse(start);
  return position => new Date(epoch + position * 1000).toISOString();
}

function asciiText(label, bytes) {
  const head = `${label}-head `;
  const tail = ` ${label}-tail`;
  return head + 'x'.repeat(bytes - head.length - tail.length) + tail;
}

function codexSession(directory, id, startedAt, records = [], metadata = {}) {
  return writeJsonl(join(directory, `${id}.jsonl`), [
    { type: 'session_meta', timestamp: startedAt, payload: { id, cwd: workspace, ...metadata } },
    ...records,
  ]);
}

function codexTurn(index, timestamps, { user, answer = null, compacted = false, error = null }) {
  const turnId = `turn-${index}`;
  const at = offset => timestamps(index * 10 + offset);
  const records = [
    { type: 'event_msg', timestamp: at(0), payload: { type: 'task_started', turn_id: turnId } },
    { type: 'response_item', timestamp: at(1), payload: { type: 'message', role: 'user', content: [{ type: 'input_text', text: user }] } },
    { type: 'event_msg', timestamp: at(1), payload: { type: 'user_message', message: user } },
  ];
  if (compacted) {
    records.push({ type: 'compacted', timestamp: at(2), payload: { message: 'Earlier fixture history was compacted.' } });
    records.push({ type: 'event_msg', timestamp: at(2), payload: { type: 'context_compacted' } });
  }
  if (error !== null) {
    records.push({ type: 'event_msg', timestamp: at(3), payload: { type: 'error', message: error } });
  }
  if (answer !== null) {
    records.push({ type: 'response_item', timestamp: at(4), payload: { type: 'message', role: 'assistant', content: [{ type: 'output_text', text: answer }] } });
    records.push({ type: 'event_msg', timestamp: at(4), payload: { type: 'agent_message', message: answer } });
  }
  records.push({ type: 'event_msg', timestamp: at(5), payload: { type: 'task_complete', turn_id: turnId, last_agent_message: answer } });
  return records;
}

function claudeChain(sessionId, timestamps, turnOrigin = 'human') {
  const shared = { isSidechain: false, sessionId, cwd: workspace, gitBranch: 'main', userType: 'external', version: '2.1.325' };
  const records = [];
  let leaf = null;
  const append = (type, uuid, fields, parentUuid = leaf) => {
    records.push({ type, uuid, parentUuid, ...shared, timestamp: timestamps(records.length), ...fields });
    leaf = uuid;
  };
  const assistantMessage = (id, stopReason, content) => ({
    model: 'claude-test-model', type: 'message', role: 'assistant', id, stop_reason: stopReason, stop_sequence: null, content,
  });
  return {
    records,
    prompt(uuid, text, parentUuid) {
      append('user', uuid, { message: { role: 'user', content: text }, turnOrigin }, parentUuid);
    },
    answer(uuid, text) {
      append('assistant', uuid, { message: assistantMessage(`msg-${uuid}`, 'end_turn', [{ type: 'text', text }]) });
    },
    toolCall(callId, name, input, result, isError = false) {
      append('assistant', `call-${callId}`, { message: assistantMessage(`msg-${callId}`, 'tool_use', [{ type: 'tool_use', id: callId, name, input }]) });
      const toolResult = { type: 'tool_result', tool_use_id: callId, content: result, ...(isError && { is_error: true }) };
      append('user', `result-${callId}`, { message: { role: 'user', content: [toolResult] } });
    },
  };
}

function claudeSession(corpus, sessionId, chain) {
  return writeJsonl(join(corpus, '-continuation-fixture', `${sessionId}.jsonl`), chain.records);
}

function antigravityTranscript(conversationId, records) {
  return writeJsonl(join(antigravityApp, 'brain', conversationId, '.system_generated', 'logs', 'transcript_full.jsonl'), records);
}

function antigravityCommandResult(startedAt, completedAt, exitCode, output) {
  return `Created At: ${startedAt}\nCompleted At: ${completedAt}\nCommand exited with code ${exitCode}.\n\nCommand output:\n${output}`;
}

const codexOffsetId = 'catalog-codex-offset';
const codexForkOriginId = 'catalog-codex-fork-origin';
const codexForkId = 'catalog-codex-fork';
const claudeFractionalId = 'c0000001-0000-4000-8000-000000000000';
const claudeFloodId = 'c0000002-0000-4000-8000-000000000000';
const claudeBranchId = 'c0000003-0000-4000-8000-000000000000';
const claudeSdkId = 'c0000004-0000-4000-8000-000000000000';
const antigravityRootId = '7a000000-0000-4000-8000-000000000001';
const antigravityWorkerId = '7a000000-0000-4000-8000-000000000002';
const piId = 'a0000001-0000-4000-8000-000000000000';

const foundingPrompt = 'FOUNDING RULE: never force-push to main.';
const multibyte300 = 'é'.repeat(150);
const answer300 = asciiText('answer-300', 300);
const user600 = asciiText('user-600', 600);
const answer600 = asciiText('answer-600', 600);
const user2500 = asciiText('user-2500', 2500);
const answer2500 = asciiText('answer-2500', 2500);
const userAtBound = asciiText('user-1600', 1600);
const answerAtBound = asciiText('answer-2000', 2000);
const userOverBound = asciiText('user-1601', 1601);
const answerOverBound = asciiText('answer-2001', 2001);
const abandonedPrompt = 'Try the approach that will be rewound.';
const readCallIds = Array.from({ length: 120 }, (_, index) => `toolu_read_${String(index).padStart(3, '0')}`);

function writePiSession() {
  const stamp = secondsFrom('2026-11-01T09:00:00Z');
  mkdirSync(piWorkspace, { recursive: true });
  const records = [{ type: 'session', version: 3, id: piId, timestamp: stamp(0), cwd: piWorkspace }];
  const append = (id, message, parentId = records.at(-1).id) => {
    const timestamp = stamp(records.length);
    records.push({ type: 'message', id, parentId, timestamp, message: { ...message, timestamp: Date.parse(timestamp) } });
  };
  const answer = text => ({ role: 'assistant', content: [{ type: 'text', text }], stopReason: 'stop', model: 'pi-model' });
  append('u1', { role: 'user', content: 'Start a Pi branch.' }, null);
  append('a1', answer('Started.'));
  append('u2', { role: 'user', content: abandonedPrompt });
  append('a2', answer('Abandoned.'));
  append('u3', { role: 'user', content: 'Edit on the active branch.' }, 'a1');
  for (const [label, name, args, failure] of [
    ['bash', 'bash', { command: 'echo π' }],
    ['edit', 'edit', { path: 'plan.md', oldText: 'before', newText: 'after' }],
    ['failed', 'bash', { command: 'exit 3' }, '(no output)\n\nCommand exited with code 3'],
  ]) {
    const id = `pi-${label}`;
    append(`call-${label}`, { role: 'assistant', model: 'pi-model', stopReason: 'toolUse', content: [{ type: 'toolCall', id, name, arguments: args }] });
    append(`result-${label}`, { role: 'toolResult', toolCallId: id, toolName: name, content: [{ type: 'text', text: failure ?? 'ok' }], isError: failure !== undefined });
  }
  append('a3', answer('Edited.'));
  return writeJsonl(join(piAgent, 'sessions', `${piId}.jsonl`), records);
}

function writeCatalogCorpus() {
  const offsetStamp = '2026-11-01T02:00:01-08:00';
  codexSession(codexCorpus, codexOffsetId, offsetStamp, codexTurn(0, () => offsetStamp, { user: 'Offset session request.', answer: 'Offset session answer.' }));
  codexSession(codexCorpus, codexForkOriginId, '2026-11-01T08:00:00Z',
    codexTurn(0, () => '2026-11-01T08:00:00Z', { user: 'Fork origin request.', answer: 'Fork origin answer.' }));
  const forkPath = codexSession(codexCorpus, codexForkId, '2026-11-01T08:30:00Z',
    codexTurn(0, () => '2026-11-01T08:30:00Z', { user: 'Forked request.', answer: 'Forked answer.' }),
    { forked_from_id: codexForkOriginId, subagent_history_start_ordinal: 50 });

  const fractional = claudeChain(claudeFractionalId, position => ['2026-11-01T10:00:00.250Z', '2026-11-01T10:00:00.500Z'][position]);
  fractional.prompt('u-fractional', 'Fractional session request.');
  fractional.answer('a-fractional', 'Fractional session answer.');
  claudeSession(claudeCorpus, claudeFractionalId, fractional);

  const rootPath = antigravityTranscript(antigravityRootId, [
    { step_index: 0, source: 'USER_EXPLICIT', type: 'USER_INPUT', status: 'DONE', created_at: '2026-11-01T09:59:00Z', content: '<USER_REQUEST>Plan the continuation fixture.</USER_REQUEST>' },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: '2026-11-01T09:59:01Z', model: 'gemini-3-pro', content: '',
      tool_calls: [
        { name: 'run_command', args: { CommandLine: 'echo continuation-ok' } },
        { name: 'invoke_subagent', args: { TypeName: 'research', Role: 'Auditor' } },
      ] },
    { step_index: 2, source: 'SYSTEM', type: 'GENERIC', status: 'DONE', created_at: '2026-11-01T09:59:02Z',
      content: antigravityCommandResult('2026-11-01T09:59:01Z', '2026-11-01T09:59:02Z', 0, 'continuation-ok') },
    { step_index: 3, source: 'SYSTEM', type: 'GENERIC', status: 'DONE', created_at: '2026-11-01T09:59:02Z',
      content: `Created At: 2026-11-01T09:59:01Z\nCompleted At: 2026-11-01T09:59:02Z\nCreated the following subagent:\n{"conversationId":"${antigravityWorkerId}"}` },
    { step_index: 4, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: '2026-11-01T09:59:30Z', model: 'gemini-3-pro', content: '',
      tool_calls: [{ name: 'run_command', args: { CommandLine: 'false-step --fail' } }] },
    { step_index: 5, source: 'SYSTEM', type: 'GENERIC', status: 'DONE', created_at: '2026-11-01T09:59:31Z',
      content: antigravityCommandResult('2026-11-01T09:59:30Z', '2026-11-01T09:59:31Z', 2, 'step failed') },
    { step_index: 6, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: '2026-11-01T10:00:00Z', model: 'gemini-3-pro', content: 'Plan recorded.' },
  ]);
  writeFileSync(join(antigravityApp, 'brain', antigravityRootId, 'implementation_plan.md'), '# Implementation plan\n');
  const sidecars = join(antigravityApp, 'brain', antigravityRootId, '.system_generated', 'subagents');
  mkdirSync(sidecars, { recursive: true });
  writeFileSync(join(sidecars, `${antigravityWorkerId}.json`), JSON.stringify({
    conversationId: antigravityWorkerId,
    spawnStepIndex: 1,
    state: 'DONE',
    subagentDescriptor: { typeName: 'research', role: 'Auditor' },
    workspaceUris: [`file://${workspace}`],
  }) + '\n');
  const stamp = secondsFrom('2026-11-01T09:59:02Z');
  const workerPath = antigravityTranscript(antigravityWorkerId, Array.from({ length: 5 }, (_, i) => [
    { step_index: 2 * i, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', created_at: stamp(2 * i),
      content: `[Message] timestamp=${stamp(2 * i)} sender=${antigravityRootId} priority=MESSAGE_PRIORITY_HIGH content=Audit step ${i}.` },
    { step_index: 2 * i + 1, source: 'MODEL', type: 'PLANNER_RESPONSE', created_at: stamp(2 * i + 1), model: 'gemini-3-pro',
      ...(i === 1 ? { status: 'ERROR', error: 'Audit failed.', content: '' } : { status: 'DONE', content: `Checked step ${i}.` }) },
  ]).flat());
  return { forkPath, rootPath, workerPath, piPath: writePiSession() };
}

function writeArcSession() {
  const timestamps = secondsFrom('2026-11-03T10:00:00Z');
  const turns = [
    { user: foundingPrompt, answer: 'Acknowledged the founding rule.' },
    { user: multibyte300, answer: answer300 },
    { user: 'Continue after compaction.', answer: 'Continued.', compacted: true },
    { user: user600, answer: answer600 },
    { user: 'Run the failing step.', error: 'fixture stream failure' },
    { user: user2500, answer: answer2500 },
    { user: userAtBound, answer: answerAtBound },
    { user: userOverBound, answer: answerOverBound },
    ...Array.from({ length: 10 }, (_, index) => ({ user: `Later step ${index + 8}.`, answer: `Finished later step ${index + 8}.` })),
  ];
  return codexSession(join(detached, 'codex'), 'continuation-arc', timestamps(0),
    turns.flatMap((turn, index) => codexTurn(index, position => timestamps(position + 1), turn)));
}

function writeFloodSession() {
  const flood = claudeChain(claudeFloodId, secondsFrom('2026-11-02T10:00:00Z'));
  flood.prompt('u-flood', 'Edit two files, then survey the tree.');
  flood.toolCall('toolu_edit_first', 'Edit', { file_path: `${workspace}/src/first.js`, old_string: 'a', new_string: 'b' }, 'The file was updated.');
  flood.toolCall('toolu_edit_second', 'Edit', { file_path: `${workspace}/src/second.js`, old_string: 'c', new_string: 'd' }, 'The file was updated.');
  flood.toolCall('toolu_status', 'Bash', { command: 'git status --short', description: 'Show working tree status' }, ' M src/first.js\n M src/second.js');
  flood.toolCall('toolu_failed', 'Bash', { command: 'npm test', description: 'Run the test suite' }, 'Exit code 1\n1 test failed', true);
  for (const [index, callId] of readCallIds.entries()) {
    flood.toolCall(callId, 'Read', { file_path: `${workspace}/docs/page-${index}.md` }, `page ${index}`);
  }
  flood.answer('a-flood', 'Edited two files and surveyed the tree.');
  return claudeSession(join(detached, 'claude-flood'), claudeFloodId, flood);
}

function writeBranchSession() {
  const branch = claudeChain(claudeBranchId, secondsFrom('2026-11-04T10:00:00Z'));
  for (let turn = 0; turn < 6; turn += 1) {
    branch.prompt(`u-${turn}`, `Linear request ${turn}.`);
    branch.answer(`a-${turn}`, `Linear answer ${turn}.`);
  }
  branch.prompt('u-abandoned', abandonedPrompt);
  branch.answer('a-abandoned', 'Completed the abandoned approach.');
  branch.prompt('u-resumed', 'Rewound: take the other approach.', 'a-5');
  branch.answer('a-resumed', 'Took the other approach.');
  branch.prompt('u-final', 'Finish the active branch.');
  branch.answer('a-final', 'Active branch finished.');
  return claudeSession(join(detached, 'claude-branch'), claudeBranchId, branch);
}

function writeSdkSession() {
  const sdk = claudeChain(claudeSdkId, secondsFrom('2026-11-06T10:00:00Z'), 'sdk');
  for (let turn = 1; turn <= 7; turn += 1) {
    sdk.prompt(`u-sdk-${turn}`, `SDK request ${turn}.`);
    sdk.answer(`a-sdk-${turn}`, `SDK answer ${turn}.`);
  }
  return claudeSession(join(detached, 'claude-sdk'), claudeSdkId, sdk);
}

function checkDefinitions() {
  for (const [definition, id] of [[catalogDefinition, 'seq/session-catalog'], [briefDefinition, 'seq/session-brief']]) {
    const checked = run(['definition', 'check', '--definition', definition, '--format', 'json']);
    assert.equal(checked.valid, true, JSON.stringify(checked));
    assert.equal(checked.definition.id, id);
    assert.strictEqual(checked.passive, true);
    assert.strictEqual(checked.authority_granted, false);
  }
  const brief = JSON.parse(readFileSync(briefDefinition, 'utf8'));
  const distinct = brief.pipeline.find(stage => stage.as === 'unique_activity_rows');
  assert.deepEqual(distinct.keys, ['session_id', 'declared_line', 'finalized_line', 'call_id']);
}

function checkCatalog({ piPath }) {
  const rows = catalogRows();
  const chronological = [codexOffsetId, claudeFractionalId, antigravityRootId, antigravityWorkerId, piId, codexForkId, codexForkOriginId];
  assert.deepEqual(rows.map(row => row.session_id), chronological, JSON.stringify(rows.map(row => [row.session_id, row.start_time, row.end_time])));
  const instants = rows.map(row => Date.parse(row.end_time ?? row.start_time));
  assert.ok(instants.every(Number.isFinite), JSON.stringify(instants));
  assert.deepEqual(instants, [...instants].sort((left, right) => right - left));
  assert.equal(new Set(rows.slice(0, 3).map(row => row.source_adapter)).size, 3, 'the three latest sessions come from three harnesses');
  assert.equal(new Set(rows.map(row => row.source_adapter)).size, 4);

  for (const row of rows) {
    for (const field of lineageFields) assert.ok(Object.hasOwn(row, field), `${row.session_id}: ${field}`);
    assert.equal(row.has_non_linear_branches, row.session_id === piId, row.session_id);
  }
  const byId = new Map(rows.map(row => [row.session_id, row]));
  const worker = byId.get(antigravityWorkerId);
  assert.equal(worker.control_parent_session_id, antigravityRootId);
  assert.equal(worker.root_session_id, antigravityRootId);
  assert.equal(worker.parent_session_id, null);
  assert.equal(byId.get(piId).source_adapter, 'pi-session-jsonl/v1');
  const fork = byId.get(codexForkId);
  assert.equal(fork.forked_from_session_id, codexForkOriginId);
  assert.equal(fork.subagent_history_start_ordinal, 50);
  assert.equal(fork.parent_session_id, codexForkOriginId);
  assert.equal(fork.control_parent_session_id, null);
  assert.equal(fork.is_external_worker, false);

  assert.deepEqual(catalogRows({ limit: 2 }).map(row => row.session_id), chronological.slice(0, 2));
  const ids = (selectors, identities) => catalogRows({}, selectors, identities).map(row => row.session_id);
  assert.deepEqual(ids(['--roots-only']), chronological.filter(id => id !== antigravityWorkerId && id !== codexForkId));
  assert.deepEqual(ids(['--repo', piWorkspace]), [piId]);
  for (const identity of [{ PI_SESSION_FILE: piPath }, { PI_SESSION_ID: piId }]) {
    assert.deepEqual(ids(['--exclude-current'], { CODEX_THREAD_ID: codexOffsetId, ...identity }),
      chronological.filter(id => id !== codexOffsetId && id !== piId));
  }
  assert.deepEqual(ids(['--exclude-current']), chronological);
}

function checkSummary({ forkPath, rootPath, piPath }, branchPath, floodPath) {
  const sessionSummary = (path, sessionId) => {
    const rows = briefRows('summary', path);
    assert.equal(rows.length, 1, `${sessionId}: one summary row`);
    assert.equal(rows[0].session_id, sessionId);
    assert.equal(realpathSync(rows[0].path), realpathSync(path), `${sessionId}: summary path`);
    for (const field of summaryFields) assert.ok(Object.hasOwn(rows[0], field), `${sessionId}: ${field}`);
    return rows[0];
  };

  const root = sessionSummary(rootPath, antigravityRootId);
  assert.equal(root.has_non_linear_branches, false);
  assert.equal(root.lineage_conflict, false);
  assert.ok(Array.isArray(root.artifact_paths_json), JSON.stringify(root.artifact_paths_json));
  assert.ok(JSON.stringify(root.artifact_paths_json).includes('implementation_plan.md'));

  const fork = sessionSummary(forkPath, codexForkId);
  assert.equal(fork.forked_from_session_id, codexForkOriginId);
  assert.equal(fork.subagent_history_start_ordinal, 50);
  assert.equal(sessionSummary(piPath, piId).has_non_linear_branches, true);
  assert.equal(sessionSummary(floodPath, claudeFloodId).has_non_linear_branches, false);
  assert.equal(sessionSummary(branchPath, claudeBranchId).has_non_linear_branches, true);
}

function checkTurnArc(arcPath) {
  const rows = briefRows('turns', arcPath);
  assert.deepEqual(rows.map(row => row.turn_index), Array.from({ length: 18 }, (_, index) => index + 1));
  for (const row of rows) {
    assert.ok(!Object.hasOwn(row, 'user_message') && !Object.hasOwn(row, 'final_answer'));
    assert.equal(row.is_human_turn, true);
    assert.equal(row.is_boundary_turn, [3, 5].includes(row.turn_index));
    assert.notEqual(row.is_active_branch, false, `turn ${row.turn_index} is on the active branch`);
  }
  const excerpt = (row, side) => ({
    bytes: row[`${side}_bytes`], text: row[`${side}_text`], tail: row[`${side}_tail`], truncated: row[`${side}_truncated`],
  });
  const whole = text => ({ bytes: Buffer.byteLength(text), text, tail: null, truncated: false });
  const absent = { bytes: null, text: null, tail: null, truncated: false };
  const split = (text, headBytes, tailBytes) => ({
    bytes: Buffer.byteLength(text), text: text.slice(0, headBytes), tail: text.slice(-tailBytes), truncated: true,
  });

  assert.deepEqual(excerpt(rows[0], 'user'), whole(foundingPrompt));
  assert.deepEqual(excerpt(rows[1], 'user'), { ...whole(multibyte300), bytes: 300 });
  assert.deepEqual(excerpt(rows[1], 'answer'), whole(answer300));
  assert.equal(rows[2].has_compaction, true);
  assert.deepEqual(excerpt(rows[3], 'user'), whole(user600));
  assert.deepEqual(excerpt(rows[3], 'answer'), whole(answer600));
  assert.notEqual(rows[4].error, null);
  assert.deepEqual(excerpt(rows[4], 'answer'), absent);
  assert.deepEqual(excerpt(rows[5], 'user'), { ...split(user2500, 1200, 400), bytes: 2500 });
  assert.deepEqual(excerpt(rows[5], 'answer'), { ...split(answer2500, 1200, 800), bytes: 2500 });
  assert.deepEqual(excerpt(rows[6], 'user'), whole(userAtBound));
  assert.deepEqual(excerpt(rows[6], 'answer'), whole(answerAtBound));
  assert.deepEqual(excerpt(rows[7], 'user'), split(userOverBound, 1200, 400));
  assert.deepEqual(excerpt(rows[7], 'answer'), split(answerOverBound, 1200, 800));

  const bounded = briefRows('turns', arcPath, { founding_turns: 2, recent_turns: 3, recent_nonhuman_turns: 1 });
  assert.deepEqual(bounded.map(row => row.turn_index), [1, 2, 16, 17, 18], 'founding and latest human turns survive a small bound');
  const overlapping = briefRows('turns', arcPath, { founding_turns: 12, recent_turns: 12 });
  assert.deepEqual(overlapping.map(row => row.turn_index), rows.map(row => row.turn_index), 'overlapping bounds return each turn once');

  const [detail] = briefRows('turn-detail', arcPath, { from_turn: 6, to_turn: 6 });
  assert.equal(detail.turn_index, 6);
  assert.equal(detail.user_message, user2500);
  assert.equal(detail.final_answer, answer2500);
  assert.ok(!Object.hasOwn(detail, 'user_text'));
  const founding = briefRows('turn-detail', arcPath, { from_turn: 1, to_turn: 5 });
  assert.deepEqual(founding.map(row => row.turn_index), [1, 2, 3, 4, 5]);
  assert.equal(founding[0].user_message, foundingPrompt);
  assert.deepEqual(briefRows('turn-detail', arcPath).map(row => row.turn_index), [9, 10, 11, 12, 13, 14, 15, 16, 17, 18]);
  assert.deepEqual(briefRows('turn-detail', arcPath, { detail_limit: 3 }).map(row => row.turn_index), [16, 17, 18]);

  projectionDigest(arcPath);
}

function checkRootTurns(rootPath) {
  const rows = briefRows('turns', rootPath);
  assert.deepEqual(rows.map(row => [row.turn_index, row.origin, row.is_human_turn, row.user_text]),
    [[1, 'user', true, 'Plan the continuation fixture.']], 'an Antigravity USER_INPUT turn is a human turn');
}

function checkWorkerTurns(workerPath) {
  const rows = briefRows('turns', workerPath);
  assert.deepEqual(rows.map(row => [row.turn_index, row.is_human_turn, row.is_boundary_turn]), [
    [1, false, false], [2, false, true], [3, false, false], [4, false, false], [5, false, false],
  ]);
  assert.equal(rows[1].error, 'Audit failed.');
  for (const cap of [1, 2, 3]) {
    const bounded = briefRows('turns', workerPath, { recent_nonhuman_turns: cap });
    assert.deepEqual(bounded, [rows[1], ...rows.slice(-cap)]);
  }
}

function checkSdkTurns(sdkPath) {
  const rows = briefRows('turns', sdkPath);
  assert.deepEqual(rows.map(row => row.turn_index), [1, 2, 3, 4, 5, 6, 7], 'SDK turns are not cut to recent_nonhuman_turns');
  for (const row of rows) {
    assert.deepEqual([row.origin, row.is_human_turn, row.is_human_turn || row.is_boundary_turn], ['sdk', true, true]);
  }
  assert.deepEqual([rows[0].is_boundary_turn, rows[0].user_text], [false, 'SDK request 1.'], 'the ordinary founding SDK turn survives');
  assert.equal(rows.at(-1).user_text, 'SDK request 7.');
  const bounded = briefRows('turns', sdkPath, { founding_turns: 1, recent_turns: 1, recent_nonhuman_turns: 1 });
  assert.deepEqual(bounded.map(row => row.turn_index), [1, 7], 'SDK turns count against the arc bounds');
}

function checkPi(piPath) {
  const turns = briefRows('turns', piPath);
  assert.deepEqual(turns.map(row => row.is_active_branch), [true, false, true]);
  assert.equal(turns[1].user_text, abandonedPrompt);
  assert.equal(turns[1].is_boundary_turn, true);
  const activity = briefRows('activity', piPath);
  assert.deepEqual(activity.map(row => [row.tool_name, row.is_command, row.is_mutation, row.is_failure]),
    [['bash', true, false, false], ['edit', false, true, false], ['bash', true, false, true]]);
  const [bash, edit, failed] = activity;
  assert.equal(failed.request_excerpt, 'exit 3');
  assert.equal(edit.file_op, 'edit');
  assert.equal(edit.request_excerpt, null);
  assert.equal(bash.request_excerpt, 'echo π');
  assert.equal(bash.request_bytes, 7);
  assert.equal(bash.request_truncated, false);
  for (const [bytes, prefix] of [[5, 'echo '], [6, 'echo '], [7, 'echo π']]) {
    const [row] = briefRows('activity', piPath, { command_excerpt_bytes: bytes });
    assert.deepEqual([row.request_bytes, row.request_excerpt, row.request_truncated], [7, prefix, bytes < 7]);
  }
}

function checkActivity(floodPath, rootPath) {
  const flood = briefRows('activity', floodPath);
  const edits = flood.filter(row => row.file_op === 'edit');
  assert.deepEqual(edits.map(row => row.call_id), ['toolu_edit_first', 'toolu_edit_second'], 'both edits survive the read flood');
  assert.ok(edits.every(row => row.tool_name === 'Edit'));
  assert.ok(JSON.stringify(edits[0].touched_paths_json).includes('src/first.js'));
  assert.ok(JSON.stringify(edits[1].touched_paths_json).includes('src/second.js'));
  assert.deepEqual(flood.filter(row => row.file_op === 'read').map(row => row.call_id), readCallIds.slice(-30));
  assert.ok(flood.some(row => row.call_id === 'toolu_status' && row.tool_name === 'Bash'), 'the command before the flood survives');
  assert.ok(flood.some(row => row.call_id === 'toolu_failed' && row.is_failure === true), 'the failed call before the flood survives');
  for (const row of flood) {
    assert.deepEqual([row.is_mutation, row.is_failure, row.is_command, row.is_read],
      [row.file_op === 'edit', row.call_id === 'toolu_failed', row.tool_name === 'Bash', row.file_op === 'read']);
    for (const field of ['output_text', 'command_text', 'input_text', 'arguments_json', 'request_source', 'failure_output_source']) {
      assert.ok(!Object.hasOwn(row, field));
    }
    if (row.file_op) assert.deepEqual([row.request_excerpt, row.request_bytes, row.request_truncated], [null, null, false]);
  }
  const narrowed = briefRows('activity', floodPath, { max_reads: 5 });
  assert.deepEqual(narrowed.filter(row => row.file_op === 'read').map(row => row.call_id), readCallIds.slice(-5));
  assert.equal(narrowed.filter(row => row.file_op === 'edit').length, 2);
  assert.ok(narrowed.some(row => row.call_id === 'toolu_failed' && row.is_failure === true));

  const activity = briefRows('activity', rootPath);
  const spawn = activity.find(row => row.tool_name === 'invoke_subagent');
  assert.equal(spawn.kind, 'spawn_agent');
  assert.equal(spawn.is_command, true);
  assert.equal(spawn.is_failure, false);
  assert.deepEqual(JSON.parse(spawn.request_excerpt), { TypeName: 'research', Role: 'Auditor' });
  assert.equal(spawn.request_bytes, Buffer.byteLength(spawn.request_excerpt));
  assert.equal(spawn.request_truncated, false);
  const commands = activity.filter(row => row.tool_name === 'run_command');
  assert.deepEqual(commands.map(row => [row.request_excerpt, row.exit_code]), [['echo continuation-ok', 0], ['false-step --fail', 2]]);
  assert.equal(commands[0].output_excerpt, null);
  const clipped = briefRows('activity', rootPath, { command_excerpt_bytes: 4 }).filter(row => row.tool_name === 'run_command');
  assert.deepEqual(clipped.map(row => row.request_excerpt), ['echo', 'fals']);
}

function checkWrappers() {
  const calls = run(['tool-lifecycle', '--path', execWrapperPath, '--format', 'json']);
  const rows = briefRows('activity', execWrapperPath);
  assert.deepEqual(rows.map(row => row.call_id), ['batch', 'progress', 'readback', 'quoted']);
  const wrappers = new Map(rows.map(row => [row.call_id, row]));
  for (const call of calls) {
    const row = wrappers.get(call.call_id);
    assert.equal(row.is_command, true);
    assert.equal(row.request_excerpt, call.input_text);
    assert.equal(row.request_bytes, Buffer.byteLength(call.input_text));
    assert.equal(row.request_truncated, false);
    assert.equal(row.output_truncated, false);
    if (row.is_failure) {
      assert.equal(row.output_excerpt, call.output_text);
      assert.equal(row.output_bytes, Buffer.byteLength(call.output_text));
    }
  }
  for (const callId of ['batch', 'progress']) {
    const failedInside = wrappers.get(callId);
    assert.ok(failedInside, `${callId}: an exec wrapper with a failed inner process surfaces`);
    assert.equal(failedInside.lifecycle_status, 'completed');
    assert.equal(failedInside.has_failed_output_part, true);
    assert.equal(failedInside.is_failure, true);
    assert.ok(failedInside.output_excerpt.length > 0);
  }
  assert.equal(wrappers.get('batch').exit_code, 0);
  for (const callId of ['readback', 'quoted']) {
    const succeeded = wrappers.get(callId);
    assert.ok(succeeded, `${callId}: a successful exec wrapper still appears as a command`);
    assert.equal(succeeded.has_failed_output_part, false);
    assert.equal(succeeded.is_failure, false);
    assert.equal(succeeded.output_excerpt, null);
    assert.equal(succeeded.output_bytes, null);
  }

  const batch = wrappers.get('batch');
  for (const delta of [-1, 0, 1]) {
    const requestLimit = batch.request_bytes + delta;
    const outputLimit = batch.output_bytes + delta;
    const bounded = briefRows('activity', execWrapperPath, {
      max_commands: 1, command_excerpt_bytes: requestLimit, failure_output_bytes: outputLimit,
    });
    assert.deepEqual(bounded.map(row => row.call_id), ['batch', 'progress', 'quoted']);
    const [failed] = bounded;
    assert.deepEqual([failed.request_bytes, failed.request_excerpt, failed.request_truncated],
      [batch.request_bytes, batch.request_excerpt.slice(0, requestLimit), delta < 0]);
    assert.deepEqual([failed.output_bytes, failed.output_excerpt, failed.output_truncated],
      [batch.output_bytes, batch.output_excerpt.slice(0, outputLimit), delta < 0]);
  }
}

function checkActivityOrder() {
  const stamp = secondsFrom('2026-11-05T10:00:00Z');
  const events = [
    { type: 'custom_tool_call', call_id: 'before', name: 'exec', input: 'before()' },
    { type: 'custom_tool_call_output', call_id: 'before', exit_code: 2, output: 'failed earlier' },
    { type: 'custom_tool_call_output', call_id: 'orphan', exit_code: 1, output: 'orphan result' },
    ...['wait_agent', 'close_agent'].flatMap(name => [
      { type: 'function_call', call_id: name, name, arguments: JSON.stringify({ id: 'worker' }) },
      { type: 'function_call_output', call_id: name, output: 'done' },
    ]),
  ];
  const path = codexSession(detached, 'orphan-output', stamp(0),
    events.map((payload, i) => ({ type: 'response_item', timestamp: stamp(i + 1), payload })));
  const rows = briefRows('activity', path);
  assert.deepEqual(rows.map(row => row.call_id), ['before', 'orphan', 'wait_agent', 'close_agent']);
  assert.deepEqual([rows[1].declared_line, rows[1].finalized_line, rows[1].is_failure], [null, 4, true]);
  assert.deepEqual(rows.slice(2).map(row => [row.kind, row.is_command]), [['wait_agent', true], ['close_agent', true]]);
  const bounded = briefRows('activity', path, { max_failures: 1, max_commands: 1 });
  assert.deepEqual(bounded.map(row => row.call_id), ['orphan', 'close_agent']);
}

function checkBranches(branchPath, floodPath) {
  const rows = briefRows('turns', branchPath);
  assert.equal(rows.length, 9, JSON.stringify(rows.map(row => [row.turn_index, row.origin, row.is_active_branch])));
  const offChain = rows.filter(row => row.is_active_branch === false);
  assert.equal(offChain.length, 1);
  assert.equal(offChain[0].user_text, abandonedPrompt);
  assert.equal(offChain[0].answer_text, 'Completed the abandoned approach.');
  assert.ok(rows.filter(row => row !== offChain[0]).every(row => row.is_active_branch === true));
  assert.ok(briefRows('turns', floodPath).every(row => row.is_active_branch === true));
}

function checkArtifactDigest(rootPath) {
  const transcript = readFileSync(rootPath);
  const before = projectionDigest(rootPath);
  writeFileSync(join(antigravityApp, 'brain', antigravityRootId, 'walkthrough.md'), '# Walkthrough\n');
  assert.deepEqual(readFileSync(rootPath), transcript, 'the transcript bytes stay unchanged');
  assert.notEqual(projectionDigest(rootPath), before, 'a new Antigravity artifact advances the corpus digest');
}

try {
  const catalogPaths = writeCatalogCorpus();
  const arcPath = writeArcSession();
  const floodPath = writeFloodSession();
  const branchPath = writeBranchSession();
  const sdkPath = writeSdkSession();

  checkDefinitions();
  checkCatalog(catalogPaths);
  checkSummary(catalogPaths, branchPath, floodPath);
  checkTurnArc(arcPath);
  checkRootTurns(catalogPaths.rootPath);
  checkWorkerTurns(catalogPaths.workerPath);
  checkSdkTurns(sdkPath);
  checkPi(catalogPaths.piPath);
  checkActivity(floodPath, catalogPaths.rootPath);
  checkWrappers();
  checkActivityOrder();
  checkBranches(branchPath, floodPath);
  checkArtifactDigest(catalogPaths.rootPath);

  console.log(`Passed ${invocations} continuation regression invocations.`);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
