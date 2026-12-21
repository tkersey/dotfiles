#!/usr/bin/env node
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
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

function run(args) {
  const result = spawnSync(binary, args, { env, encoding: 'utf8', timeout: 30000, maxBuffer: 32 * 1024 * 1024 });
  assert.equal(result.error, undefined, `Seq execution failed: ${result.error}`);
  assert.equal(result.status, 0, `Seq failed (${result.signal ?? result.status}): ${result.stderr}\n${result.stdout}`);
  invocations += 1;
  return JSON.parse(result.stdout);
}

function observe(definition, projection, schema, selectors, parameters = {}) {
  const bindings = Object.entries(parameters).flatMap(([name, value]) => ['--param', `${name}=${value}`]);
  const envelope = run(['observe', '--definition', definition, ...selectors, ...bindings, '--projection', projection, '--format', 'json']);
  assert.equal(envelope.data.schema, schema);
  return envelope;
}

function brief(projection, path, parameters) {
  return observe(briefDefinition, projection, `seq-session-brief-${projection}/v1`, ['--path', path], parameters);
}

function briefRows(projection, path, parameters) {
  return brief(projection, path, parameters).data.rows;
}

function catalogRows(parameters) {
  return observe(catalogDefinition, 'rows', 'seq-session-catalog-result/v1', ['--source', 'all'], parameters).data.rows;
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

function claudeChain(sessionId, timestamps) {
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
      append('user', uuid, { message: { role: 'user', content: text }, turnOrigin: 'human' }, parentUuid);
    },
    answer(uuid, text) {
      append('assistant', uuid, { message: assistantMessage(`msg-${uuid}`, 'end_turn', [{ type: 'text', text }]) });
    },
    toolCall(callId, name, input, result) {
      append('assistant', `call-${callId}`, { message: assistantMessage(`msg-${callId}`, 'tool_use', [{ type: 'tool_use', id: callId, name, input }]) });
      append('user', `result-${callId}`, { message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: callId, content: result }] } });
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
const antigravityRootId = '7a000000-0000-4000-8000-000000000001';
const antigravityWorkerId = '7a000000-0000-4000-8000-000000000002';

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

function writeCatalogCorpus() {
  const offsetStamp = '2026-11-01T02:00:01-08:00';
  codexSession(codexCorpus, codexOffsetId, offsetStamp, codexTurn(0, () => offsetStamp, { user: 'Offset session request.', answer: 'Offset session answer.' }));
  codexSession(codexCorpus, codexForkOriginId, '2026-11-01T08:00:00Z',
    codexTurn(0, () => '2026-11-01T08:00:00Z', { user: 'Fork origin request.', answer: 'Fork origin answer.' }));
  const forkPath = codexSession(codexCorpus, codexForkId, '2026-11-01T08:30:00Z',
    codexTurn(0, () => '2026-11-01T08:30:00Z', { user: 'Forked request.', answer: 'Forked answer.' }),
    { forked_from_id: codexForkOriginId });

  const fractional = claudeChain(claudeFractionalId, position => ['2026-11-01T10:00:00.250Z', '2026-11-01T10:00:00.500Z'][position]);
  fractional.prompt('u-fractional', 'Fractional session request.');
  fractional.answer('a-fractional', 'Fractional session answer.');
  claudeSession(claudeCorpus, claudeFractionalId, fractional);

  const rootPath = antigravityTranscript(antigravityRootId, [
    { step_index: 0, source: 'USER_EXPLICIT', type: 'USER_INPUT', status: 'DONE', created_at: '2026-11-01T09:59:00Z', content: '<USER_REQUEST>Plan the continuation fixture.</USER_REQUEST>' },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: '2026-11-01T09:59:01Z', model: 'gemini-3-pro', content: '',
      tool_calls: [
        { name: 'run_command', args: { CommandLine: 'echo continuation-ok' } },
        { name: 'invoke_subagent', args: { TypeName: 'research', Role: 'Auditor', Prompt: 'Audit the plan.' } },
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
  antigravityTranscript(antigravityWorkerId, [
    { step_index: 0, source: 'SYSTEM', type: 'SYSTEM_MESSAGE', status: 'DONE', created_at: '2026-11-01T09:59:02Z',
      content: `[Message] timestamp=2026-11-01T09:59:02Z sender=${antigravityRootId} priority=MESSAGE_PRIORITY_HIGH content=Audit the plan.` },
    { step_index: 1, source: 'MODEL', type: 'PLANNER_RESPONSE', status: 'DONE', created_at: '2026-11-01T09:59:03Z', model: 'gemini-3-pro', content: 'Audit complete.' },
  ]);
  return { forkPath, rootPath };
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

function checkDefinitions() {
  for (const [definition, id] of [[catalogDefinition, 'seq/session-catalog'], [briefDefinition, 'seq/session-brief']]) {
    const checked = run(['definition', 'check', '--definition', definition, '--format', 'json']);
    assert.equal(checked.valid, true, JSON.stringify(checked));
    assert.equal(checked.definition.id, id);
    assert.ok(!checked.authority_granted);
  }
}

function checkCatalog() {
  const rows = catalogRows();
  const chronological = [codexOffsetId, claudeFractionalId, antigravityRootId, antigravityWorkerId, codexForkId, codexForkOriginId];
  assert.deepEqual(rows.map(row => row.session_id), chronological, JSON.stringify(rows.map(row => [row.session_id, row.start_time, row.end_time])));
  const instants = rows.map(row => Date.parse(row.end_time ?? row.start_time));
  assert.ok(instants.every(Number.isFinite), JSON.stringify(instants));
  assert.deepEqual(instants, [...instants].sort((left, right) => right - left));
  assert.equal(new Set(rows.slice(0, 3).map(row => row.source_adapter)).size, 3, 'the three latest sessions come from three harnesses');

  for (const row of rows) {
    for (const field of lineageFields) assert.ok(Object.hasOwn(row, field), `${row.session_id}: ${field}`);
    assert.equal(row.has_non_linear_branches, false, row.session_id);
  }
  const byId = new Map(rows.map(row => [row.session_id, row]));
  const worker = byId.get(antigravityWorkerId);
  assert.equal(worker.control_parent_session_id, antigravityRootId);
  assert.equal(worker.root_session_id, antigravityRootId);
  assert.equal(worker.parent_session_id, null);
  assert.equal(byId.get(codexForkId).forked_from_session_id, codexForkOriginId);

  assert.deepEqual(catalogRows({ limit: 2 }).map(row => row.session_id), chronological.slice(0, 2));
}

function checkSummary({ forkPath, rootPath }, branchPath, floodPath) {
  const sessionSummary = (path, sessionId) => {
    const matches = briefRows('summary', path).filter(row => row.session_id === sessionId);
    assert.equal(matches.length, 1, `${sessionId}: one summary row`);
    for (const field of summaryFields) assert.ok(Object.hasOwn(matches[0], field), `${sessionId}: ${field}`);
    return matches[0];
  };

  const root = sessionSummary(rootPath, antigravityRootId);
  assert.equal(root.has_non_linear_branches, false);
  assert.equal(root.lineage_conflict, false);
  assert.ok(Array.isArray(root.artifact_paths_json), JSON.stringify(root.artifact_paths_json));
  assert.ok(JSON.stringify(root.artifact_paths_json).includes('implementation_plan.md'));

  assert.equal(sessionSummary(forkPath, codexForkId).forked_from_session_id, codexForkOriginId);
  assert.equal(sessionSummary(floodPath, claudeFloodId).has_non_linear_branches, false);
  assert.equal(sessionSummary(branchPath, claudeBranchId).has_non_linear_branches, true);
}

function checkTurnArc(arcPath) {
  const rows = briefRows('turns', arcPath);
  assert.deepEqual(rows.map(row => row.turn_index), Array.from({ length: 18 }, (_, index) => index + 1));
  for (const row of rows) {
    assert.ok(!Object.hasOwn(row, 'user_message') && !Object.hasOwn(row, 'final_answer'));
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

  const digests = ['summary', 'turns', 'activity'].map(projection => brief(projection, arcPath).corpus.digest);
  assert.equal(typeof digests[0], 'string');
  assert.deepEqual(digests, [digests[0], digests[0], digests[0]], 'an unchanged transcript keeps one corpus digest across projections');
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
  assert.ok(flood.every(row => !Object.hasOwn(row, 'output_text') && !Object.hasOwn(row, 'command_text')));
  const narrowed = briefRows('activity', floodPath, { max_reads: 5 });
  assert.deepEqual(narrowed.filter(row => row.file_op === 'read').map(row => row.call_id), readCallIds.slice(-5));
  assert.equal(narrowed.filter(row => row.file_op === 'edit').length, 2);

  const wrappers = new Map(briefRows('activity', execWrapperPath).map(row => [row.call_id, row]));
  for (const callId of ['batch', 'progress']) {
    const failedInside = wrappers.get(callId);
    assert.ok(failedInside, `${callId}: an exec wrapper with a failed inner process surfaces`);
    assert.equal(failedInside.lifecycle_status, 'completed');
    assert.equal(failedInside.has_failed_output_part, true);
  }
  assert.equal(wrappers.get('batch').exit_code, 0);
  for (const callId of ['readback', 'quoted']) {
    const succeeded = wrappers.get(callId);
    assert.ok(succeeded, `${callId}: a successful exec wrapper still appears as a command`);
    assert.equal(succeeded.has_failed_output_part, false);
    assert.equal(succeeded.output_excerpt, null);
  }

  const commands = briefRows('activity', rootPath).filter(row => row.tool_name === 'run_command');
  assert.deepEqual(commands.map(row => [row.command_excerpt, row.exit_code]), [['echo continuation-ok', 0], ['false-step --fail', 2]]);
  assert.equal(commands[0].output_excerpt, null);
  const clipped = briefRows('activity', rootPath, { command_excerpt_bytes: 4 }).filter(row => row.tool_name === 'run_command');
  assert.deepEqual(clipped.map(row => row.command_excerpt), ['echo', 'fals']);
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

try {
  const catalogPaths = writeCatalogCorpus();
  const arcPath = writeArcSession();
  const floodPath = writeFloodSession();
  const branchPath = writeBranchSession();

  checkDefinitions();
  checkCatalog();
  checkSummary(catalogPaths, branchPath, floodPath);
  checkTurnArc(arcPath);
  checkActivity(floodPath, catalogPaths.rootPath);
  checkBranches(branchPath, floodPath);

  console.log(`Passed ${invocations} continuation regression invocations.`);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
