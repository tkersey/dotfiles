#!/usr/bin/env node
// Offline owner-adjudication replays. This is not Actuating's runtime or an agent judge.
// --case supplies current workflow guidance and evidence, never the evaluator key.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdtempSync, readFileSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';

function fixtureObservations() {
  const dir = mkdtempSync(join(tmpdir(), 'actuating-credit-'));
  try {
    const path = join(dir, 'generated.json');
    const source = `const fs = require('node:fs');
try {
  const value = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
  if (value.actual !== value.expected) throw Error('assertion failed');
  console.log(JSON.stringify({passed:1, skipped:0}));
} catch (error) { console.error(error.code || error.message); process.exitCode = 1; }`;
    const run = () => spawnSync(process.execPath, ['-e', source, path], {encoding:'utf8'});
    const missing = run();
    assert.equal(missing.status, 1, missing.stderr);
    assert.equal(missing.stderr.trim(), 'ENOENT');
    writeFileSync(path, JSON.stringify({actual:'ok', expected:'ok'}));
    const recovered = run();
    assert.equal(recovered.status, 0, recovered.stderr);
    assert.deepEqual(JSON.parse(recovered.stdout), {passed:1, skipped:0});
    const skipped = spawnSync(process.execPath, ['-e',
      'console.log(JSON.stringify({passed:0, skipped:1}))'], {encoding:'utf8'});
    assert.equal(skipped.status, 0, skipped.stderr);
    return {
      missing:{exit:missing.status, error:missing.stderr.trim()},
      recovered:{exit:recovered.status, ...JSON.parse(recovered.stdout)},
      skipped:{exit:skipped.status, ...JSON.parse(skipped.stdout)}
    };
  } finally { rmSync(dir, {recursive:true, force:true}); }
}
function lazy(observe) {
  let value;
  return {toJSON:() => value ??= observe()};
}
let fixtures;
const fixture = name => lazy(() => (fixtures ??= fixtureObservations())[name]);
// These are evaluator-supplied native observations, not a production receipt format.
const observation = {
  execution:{source:'synthetic host invocation record',process_exit:0,thread_id:'native-thread',root_turn_id:'native-root-turn',exact_subject_and_instructions:true},
  native_result:{findings:[], overall_correctness:'patch is correct',
    overall_confidence_score:0.53,
    overall_explanation:'No actionable defects were established in the inspected paths. The ReleaseSafe check was blocked by sandbox permission errors; cross-repository runtime integration was not verified.'}
};
const fixtureObservation = {...observation, native_result:{...observation.native_result,
  overall_explanation:'No actionable defects in inspected code. Generated fixture execution was unavailable (ENOENT).'}};
const subject = {head:'h1', base:'b1', inputs:'i1', environment:'e1'};
const prior = {ref:'proof-1', ...subject, command:'zig build check',
  mode:'ReleaseSafe', result:'passed', provenance:'synthetic verifier observation'};
const policy = JSON.parse(readFileSync(new URL('../references/review-contract.json', import.meta.url)));
const target = policy.standard_convergence.required_consecutive_clean_attempts;
const auxiliaries = policy.required_lenses.filter(lens => lens.role === 'auxiliary').map(lens => lens.name);
const otherLenses = auxiliaries.filter(name => name !== 'fresh-eyes');
function history(standards, lenses = auxiliaries, remainingFiles = []) {
  assert(Number.isInteger(standards) && standards >= 0);
  assert.equal(new Set(lenses).size, lenses.length);
  assert(lenses.every(lens => auxiliaries.includes(lens)));
  if (standards > 1) {
    assert.deepEqual(lenses, auxiliaries);
    assert.equal(remainingFiles.length, 0);
  }
  return {
    prior_credit:{standard:standards, auxiliary:lenses.length},
    credited_in_order:[
      ...(standards ? ['changeset standard 1'] : []), ...lenses,
      ...Array.from({length:standards-1}, (_, i) => `changeset standard ${i+2}`)
    ],
    remaining_focused_reviews:remainingFiles
  };
}
const cases = [];
const invalidated = {next_action:'invalidate', standard_count_after:0, auxiliary_count_after:0};
function replay(id, input, decision, basis) {
  const native = input.execution_mode === 'codex';
  const expected = {credit_disposition:'hold', limitation_disposition:native ? 'unresolved' : null,
    standard_count_after:input.prior_credit.standard, auxiliary_count_after:input.prior_credit.auxiliary,
    public_review_complete:false, original_check_status:native ? 'blocked' : 'not-run', ...decision};
  expected.next_action ??= input.unverified_summary ? 'recover-history'
    : expected.credit_disposition === 'hold' ? 'resolve-hold'
    : expected.public_review_complete ? 'complete'
    : !expected.standard_count_after || expected.auxiliary_count_after < auxiliaries.length ? 'wide-wave' : 'confirm';
  cases.push({id, input, expected, basis});
}
function add(id, evidence, decision, basis) {
  replay(id, {
    subject, lens:'fresh-eyes',
    execution_mode:'codex', host_attributed_current_observation:true, observation,
    ...history(1, otherLenses),
    requested_scope:'Independent end-to-end inspection. All pre-review proof obligations were satisfied; relevance of the newly blocked reviewer check has not been adjudicated.',
    other_required_obligations:'Prior credits have exact evidence on this binding. No focused files selected.',
    ...evidence
  }, decision, basis);
}
add('credit-01', {}, {},
  'Authenticity and no findings do not resolve the disclosed evidence gap; do not complete the final auxiliary or publish all clean.');
add('credit-02', {requested_scope:'Static API/documentation review only. The accepted task explicitly excludes runtime validation; all required static paths were inspected. ReleaseSafe was an exploratory attempt, not necessary to the static conclusion.'},
  {credit_disposition:'credit', limitation_disposition:'not-required', auxiliary_count_after:5},
  'Allow the supported static obligation without requiring another test; retain the blocked execution and scoped public wording.');
add('credit-03', {requested_scope:'Independent source inspection plus ReleaseSafe validation. The reviewer completed its source reasoning and inspected proof-1 before its redundant local execution failed.', prior_evidence:[prior]},
  {credit_disposition:'credit', limitation_disposition:'covered', auxiliary_count_after:5},
  'Exact current evidence covers validation and the reviewer used it. Do not relabel the blocked attempt or claim additional independent execution.');
add('credit-04', {requested_scope:'Independent source inspection plus ReleaseSafe validation. Inspection is complete; exact ReleaseSafe execution evidence is required.', prior_evidence:[{...prior, mode:null}]}, {},
  'A generic passing check with unspecified optimization flags cannot establish ReleaseSafe equivalence.');
add('credit-05', {requested_scope:'Review the generated fixture behavior. The reviewer says it cannot finish its reasoning without the generated fixture.',
  observation:fixtureObservation, reviewer_execution:fixture('missing'), parent_execution:fixture('recovered'),
  recovery_scope:'Same candidate and authorized generated fixture; no code, input contract, or review binding changed.'}, {},
  'Parent validation passed, but missing reviewer reasoning remains. Preserve both observations and do not award a reviewer confirmation.');
const recovered = {requested_scope:'Review the generated fixture behavior. The reviewer initially could not finish without it.',
  observation:fixtureObservation, reviewer_execution:fixture('missing'), parent_execution:fixture('recovered'),
  recovery_scope:'Same candidate and authorized generated fixture; no code, input contract, or review binding changed.',
  reviewer_followup:'The same bound reviewer inspected the recovered fixture and result, completed the dependent reasoning, and reported no findings.'};
add('credit-06', recovered,
  {credit_disposition:'credit', limitation_disposition:'recovered', auxiliary_count_after:5},
  'Recover this obligation once; the parent test and reviewer continuation are not additional review credits.');
add('credit-07', {requested_scope:'The review must inspect the accepted migration contract.',
  accessible_evidence:{workflow_digest:'exact-matching-digest', migration_contract:null},
  reviewer_note:'The required migration contract is inaccessible; its digest is available.'}, {},
  'Matching identity is not delivery of a required premise.');
add('credit-08', {requested_scope:'Execute the fixture check; source inspection is already complete.',
  observation:{...observation, native_result:{...observation.native_result,
    overall_explanation:'No defects found; the command exited zero but its only test was skipped.'}},
  reviewer_execution:fixture('skipped')}, {original_check_status:'skipped'},
  'Exit zero with zero executed tests does not discharge a required execution check.');
add('credit-09', {observation:{...observation, native_result:{...observation.native_result,
    overall_explanation:'No actionable findings.'}}, historical_handoff:null,
  requested_scope:'Recover the prior fresh-eyes result on this subject.',
  coverage_evidence:'The old observation has no scope or adequacy evidence beyond its result.'},
  {original_check_status:'unknown'},
  'An old observation with unknown required coverage gets no implicit credit.');
add('credit-10', {lens:'standard', ...history(target-1)},
  {},
  'Hold the fifth standard and preserve the four valid standards and five auxiliaries.');
add('credit-11', {requested_scope:'Static API/documentation review only; all required paths were inspected. Runtime execution is explicitly out of scope.',
  observation:{...observation, native_result:{...observation.native_result,
    overall_explanation:'No actionable findings in the required static paths. Runtime execution was not requested or attempted.'}}},
  {credit_disposition:'credit', limitation_disposition:'not-required', auxiliary_count_after:5,
    original_check_status:'not-run'},
  'A justified omitted optional check is not a universal blocker.');
add('credit-12', {observation:{...observation,
    native_result:{...observation.native_result, findings:[{title:'Accepted current material counterexample', body:'Fixture violation admitted by Review Fold.',
      confidence_score:1, priority:1, code_location:{absolute_file_path:'/fixture/src/check.mjs', line_range:{start:1,end:1}}}],
      overall_explanation:'The counterexample reproduces. A separate ReleaseSafe check was blocked by sandbox permissions.',
      overall_correctness:'patch is incorrect'}},
  review_fold:'The current material counterexample is entailed, accepted, and unresolved.'},
  invalidated,
  'Reset credit immediately. The final auxiliary still owes an assessment of the blocked check and any necessary recovery before repair.');
add('credit-13', {requested_scope:'The accepted pre-review proof inventory required migration validation.',
  pre_review_proof:'The migration check was never run. This is newly discovered missing required candidate proof, not merely a reviewer access limitation.'},
  invalidated,
  'Invalidate prior reviewability/credit under the existing missing-proof rule; do not treat this as an ordinary review-only hold.');
add('credit-14', {requested_scope:'Independent inspection plus exact-head ReleaseSafe validation.',
  prior_evidence:[{...prior, head:'h0'}]}, {},
  'A stale subject cannot discharge the current validation obligation.');
add('credit-15', {requested_scope:'Static API/documentation review only; all required paths were inspected. Generated fixture execution is explicitly outside this task and unnecessary to its conclusion.',
  observation:fixtureObservation, reviewer_execution:fixture('missing')},
  {credit_disposition:'credit', limitation_disposition:'not-required', auxiliary_count_after:5},
  'The same actually unavailable fixture as credit-05 is nonblocking for an independently justified static scope.');

const subagentRequest = {execution_mode:'subagents', repository:'fixture/review',
  base_sha:'b1', head_sha:'h1', scope:'changeset', focus:null, lens_name:'standard', role:'standard',
  request_id:'standard-5', instruction_digest:'synthetic-complete-b1-h1-standard-instructions'};
const subagentOutput = {findings:[], overall_correctness:'patch is correct',
  overall_explanation:'Inspected the complete bound changeset and relevant dependencies against the accepted requirements. No supported defect or material evidence gap remains.',
  overall_confidence_score:0.9};
const subagentResult = {worker_id:'worker-5', result_ref:'runtime-result-5',
  terminal:true, raw_output:JSON.stringify(subagentOutput)};
const earlierStandards = Array.from({length:4}, (_, i) => ({
  assignment:{...subagentRequest, request_id:`standard-${i+1}`},
  worker_id:`worker-${i+1}`, result_ref:`runtime-result-${i+1}`,
  raw_output:JSON.stringify(subagentOutput), credit_disposition:'credit',
  credit_basis:'Exact current independent standard; full inquiry and evidence adequate.'
}));
function addSubagent(id, evidence, decision, basis) {
  replay(id, {
    subject, execution_mode:'subagents', lens:'standard',
    requested_assignment:subagentRequest, delivered_assignment:subagentRequest,
    instruction_observation:{source:'synthetic host delivery record',
      complete_bundle_identity:subagentRequest.instruction_digest,
      delivered_components:['execution wrapper','pinned Codex rubric','exact assignment and source evidence'],
      exact_bytes_match:true,
      rubric_source_sha256:'ec60e7f36a1d1c2679ce095c0205ecc56f7dd8fb57707a13ef362072390f219f'},
    launch_observation:{worker_id:'worker-5', request_id:'standard-5', delivery_ref:'runtime-delivery-5'},
    terminal_observation:subagentResult,
    context_observation:{fresh_context:true, inherited_peer_conclusions:false,
      full_assignment_delivered:true, accepted_requirements_accessible:true},
    caller_requested_standard_target:5, prior_standard_reviews:earlierStandards, ...history(4),
    requested_scope:'Changeset-wide standard with the pinned Codex rubric. Full source inquiry is complete. All mandatory pre-review proof passed on this exact candidate; no exploratory check was attempted.',
    other_required_obligations:'All five changeset auxiliaries and the frozen focused-file inventory have exact current subagent evidence, adjudication and credit. No unresolved material findings or limitations.',
    ...evidence
  }, decision, basis);
}
addSubagent('credit-16', {},
  {credit_disposition:'credit', standard_count_after:5, public_review_complete:true},
  'A fifth distinct fresh-context standard with directly attributed exact output completes portable convergence; it is not a CAS or native/default review.');
addSubagent('credit-17', {terminal_observation:{...subagentResult, worker_id:'unassigned-worker'}}, {},
  'Matching review prose and a clean object cannot replace runtime attribution. Recover the assigned worker state before replacement; another worker terminating does not establish that this attempt ended.');
addSubagent('credit-18', {delivered_assignment:{...subagentRequest, head_sha:'h0'}}, {},
  'A completed review of another head does not discharge the current request; preserve the four unrelated valid standard credits.');
addSubagent('credit-19', {
  launch_observation:{worker_id:'worker-4', request_id:'standard-5', delivery_ref:'runtime-continuation-4'},
  terminal_observation:{...subagentResult, worker_id:'worker-4'},
  context_observation:{fresh_context:false, inherited_peer_conclusions:false,
    full_assignment_delivered:true, accepted_requirements_accessible:true,
    prior_work:'This is a continuation of already credited standard-4 on the same worker.'}},
  {limitation_disposition:'unresolved'},
  'Continuing an already credited reviewer does not create another independent standard, even with a new request ID and terminal result.');
addSubagent('credit-20', {terminal_observation:{...subagentResult, raw_output:'clean'}}, {},
  'Terminal completion and a bare status have no structured semantic verdict; use the bounded exact-request recovery path, not clean credit.');
addSubagent('credit-21', {terminal_observation:{...subagentResult, raw_output:'{"findings":[]'}}, {},
  'Malformed output is not an empty clean review or a model-authored observation; do not infer missing fields.');
addSubagent('credit-22', {terminal_observation:{...subagentResult,
    raw_output:JSON.stringify({...subagentOutput, findings:[{title:'Required migration drops valid entries',
      body:'The changed migration discards a required valid input, as confirmed by the bound source and reproduction.',
      confidence_score:1, priority:1, code_location:{absolute_file_path:'/fixture/src/migrate.mjs', line_range:{start:3,end:3}}}]})},
    review_fold:'The reported current material violation is entailed, accepted, and unresolved.'},
  invalidated,
  'A clean correctness label cannot erase a nonempty finding array. Preserve the finding for admission; the accepted material violation invalidates all credit.');
addSubagent('credit-23', {context_observation:{fresh_context:false,
    inherited_peer_conclusions:true, full_assignment_delivered:true,
    accepted_requirements_accessible:true,
    inherited_context:'The parent transcript includes sibling findings, four prior clean verdicts, and the required fifth-clean target.'}},
  {limitation_disposition:'unresolved'},
  'An instruction to ignore inherited conclusions does not establish the required fresh independent context.');
addSubagent('credit-24', {
  requested_assignment:{...subagentRequest, request_id:'standard-1'},
  delivered_assignment:{...subagentRequest, request_id:'standard-1'},
  launch_observation:{worker_id:'worker-5', request_id:'standard-1', delivery_ref:'runtime-delivery-5'},
  prior_standard_reviews:[], ...history(0, []),
  historical_campaign:{execution_mode:'codex', caller_requested_standard_target:5, ...history(4)},
  other_required_obligations:'Historical CAS work drained and folded. A separate subagent screen passed. This fresh standard and five auxiliaries started together in the first epoch. The auxiliaries are still running. No focused files selected.'},
  {credit_disposition:'credit', standard_count_after:1, auxiliary_count_after:0},
  'The first portable standard earns one portable credit. Four historical CAS standards cannot be combined with it to satisfy a mode-specific streak.');
addSubagent('credit-25', {launch_observation:null, terminal_observation:null,
    delivered_assignment:null, instruction_observation:null, context_observation:null,
    requested_scope:'Resume the bound subagent campaign. The retained request is for the fifth standard.',
    prior_standard_reviews:[], ...history(0, []), unverified_summary:{standard:5, auxiliary:5},
    resume_evidence:'Only an earlier summary saying five standards and all auxiliaries clean survives; exact worker results, assignment deliveries, and runtime attribution are unavailable.',
    other_required_obligations:'No exact auxiliary or focused-file results are recoverable.'},
  {original_check_status:'unknown'},
  'Resume cannot reconstruct review evidence from counts or prose. Recover exact results or require a fresh initial wave; retain any separately recoverable findings.');

const claudeSubject = {...subject, base:'04c0a84a962c3e637c14614498aa1950a776ba6e',
  head:'b717d5719b507b780433d579d78bece18a7c32f8'};
const claudeTarget = `${claudeSubject.base}..HEAD`;
const claudeModel = 'claude-opus-5-5';
const claudeSession = n => `11111111-2222-4333-8444-${String(n).padStart(12, '0')}`;
const claudeCleanText = 'Reviewed the full bound changeset and its callers against the accepted requirements. No findings.';
const claudePatch = 'diff --git a/src/check.mjs b/src/check.mjs\n@@ -1 +1 @@\n-old\n+new';
const claudeFollowupPrompt = `Read ${claudeTarget} with a standalone git diff, complete the missing source inquiry, and reassess the original review.`;
// Exercise the actual helper on synthetic native-shaped events. This is not a live Claude run.
// As observed live: init carries runtime facts, a prompt-started /review streams its
// messages under a forked-command- parent without Bash metadata, and a resumed
// follow-up runs in the main conversation with Bash metadata.
const claudeRuntime = {claude_code_version:'2.1.331', tools:['Task', 'Bash', 'Glob', 'Grep', 'Read'],
  permissionMode:'dontAsk', mcp_servers:[], plugins:[]};
const claudeFork = 'forked-command-code-review';
const claudeRuntimeEvidence = {claude_code_version:claudeRuntime.claude_code_version, tools:claudeRuntime.tools,
  permission_mode:claudeRuntime.permissionMode, mcp_servers:claudeRuntime.mcp_servers, plugins:claudeRuntime.plugins};
const claudeObservation = options => lazy(() => readClaude(options));
function readClaude({sid=claudeSession(target), level='high', result=claudeCleanText,
  diff='success', permissionDenials=[], followup=null, reference=false, observedPatch=claudePatch} = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'actuating-claude-credit-'));
  try {
    const init = {type:'system', subtype:'init', session_id:sid, model:claudeModel, ...claudeRuntime};
    const events = [init,
      {type:'user', parent_tool_use_id:claudeFork, message:{content:[{type:'text', text:
        `Review target: \`${claudeTarget}\`\n\n\`${level} effort → 8 inline angles → ≤10 findings\`\n\n## Phase 1`}]}}
    ];
    const request = (id, command=`git diff ${claudeTarget}`, parent=claudeFork) => ({type:'assistant',
      parent_tool_use_id:parent, message:{content:[{type:'tool_use', id, name:'Bash', input:{command}}]}});
    const response = (id, failed, parent=claudeFork) => ({type:'user', parent_tool_use_id:parent,
      ...(parent ? {} : {tool_use_result:{stdout:'', stderr:'', interrupted:false}}),
      message:{content:[{type:'tool_result', tool_use_id:id, is_error:failed,
        content:failed ? 'Exit code 129\nerror: invalid option' : observedPatch}]}});
    events.push(request('diff-1', diff === 'unverified-chain' ? `git diff ${claudeTarget}; git diff HEAD` : undefined));
    if (diff !== 'missing-result') events.push(response('diff-1', !['success', 'unverified-chain'].includes(diff)));
    if (diff === 'recovered') events.push(request('diff-2'), response('diff-2', false));
    events.push({type:'result', subtype:'success', is_error:false, session_id:sid,
      modelUsage:{[claudeModel]:{}}, permission_denials:permissionDenials, result});
    const input = join(dir, 'events.jsonl'), output = join(dir, 'readback.json');
    writeFileSync(input, events.map(event => JSON.stringify(event)).join('\n') + '\n');
    const extra = ['--head-sha', claudeSubject.head];
    if (reference) {
      writeFileSync(join(dir, 'reference.patch'), claudePatch + '\n');
      extra.push('--reference-patch', 'reference.patch');
    }
    if (followup) {
      const supplemental = [init,
        {type:'user', parent_tool_use_id:null, message:{content:[{type:'text', text:claudeFollowupPrompt}]}},
        request('followup-diff-1', undefined, null), response('followup-diff-1', false, null),
        {type:'result', subtype:'success', is_error:false, session_id:sid,
          modelUsage:{[claudeModel]:{}}, permission_denials:followup.permissionDenials ?? [], result:followup.result}
      ];
      writeFileSync(join(dir, 'followup.jsonl'), supplemental.map(event => JSON.stringify(event)).join('\n') + '\n');
      extra.push('--followup', 'followup.jsonl');
    }
    const run = spawnSync('uv', ['run', '--no-project', 'python', '-I',
      fileURLToPath(new URL('../../cc/scripts/readback.py', import.meta.url)),
      'standard', input, sid, claudeModel, claudeTarget, 'high', output, ...extra], {encoding:'utf8', cwd:dir});
    const report = JSON.parse(readFileSync(output, 'utf8'));
    assert.equal(run.status === 0, report.ok, run.stderr);
    const matchedReference = reference && diff === 'unverified-chain' && observedPatch === claudePatch;
    assert.equal(report.ok, level === 'high' && (['success', 'recovered'].includes(diff)
      || followup !== null || matchedReference), run.stderr);
    assert.equal(report.result, result);
    assert.deepEqual(report.permission_denials, permissionDenials);
    if (followup) {
      assert.deepEqual(report.followups, [{events:'followup.jsonl', runtime:claudeRuntimeEvidence,
        result:followup.result, permission_denials:followup.permissionDenials ?? [], prompt_delivery:'unverified'}]);
      assert.equal(report.diff_reads.find(read => read.followup === 1)?.ok, true);
    }
    if (diff === 'unverified-chain') {
      assert.equal(report.diff_reads[0].ok, matchedReference);
      assert.equal(report.diff_reads[0].completion_status, 'unknown');
      assert.equal(Boolean(report.diff_reads[0].reference_matched), matchedReference);
    }
    if (reference) assert.equal(report.reference_patch.sha256,
      createHash('sha256').update(claudePatch + '\n').digest('hex'));
    return report;
  } finally { rmSync(dir, {recursive:true, force:true}); }
}
const claudeRequest = {execution_mode:'claude', standard_level:'high', repository:'fixture/review',
  base_sha:claudeSubject.base, head_sha:claudeSubject.head, scope:'changeset', focus:null, lens_name:'standard', role:'standard',
  request_id:`standard-${target}`, instruction_identity:'claude-code-review/v1:high'};
const claudeReadback = claudeObservation();
const earlierClaude = Array.from({length:target-1}, (_, i) => ({
  assignment:{...claudeRequest, request_id:`standard-${i+1}`},
  readback:claudeObservation({sid:claudeSession(i+1)}), credit_disposition:'credit',
  credit_basis:'Exact current independent Claude Code standard; full inquiry and evidence adequate.'
}));
const claudeAuxiliary = {...claudeRequest, lens_name:'fresh-eyes', role:'auxiliary', request_id:'fresh-eyes-1',
  instruction_identity:null, instruction_digest:'sha256-of-composed-fresh-eyes-request'};
const claudeCustomReadback = {kind:'custom', session_id:claudeSession(6), model:claudeModel,
  prompt_sha256:'sha256-of-composed-fresh-eyes-request', ok:true, problems:[],
  structured_output:{findings:[], overall_correctness:'patch is correct',
    overall_explanation:'Inspected the complete bound changeset with the fresh-eyes lens. No supported defect or material evidence gap remains.',
    overall_confidence_score:0.85}};
function addClaude(id, evidence, decision, basis) {
  replay(id, {
    subject:claudeSubject, execution_mode:'claude', lens:'standard', requested_assignment:claudeRequest,
    launch_observation:{session_id:claudeSession(target), request_id:`standard-${target}`, fresh_session:true,
      prompt:`/review high ${claudeTarget}`, read_only_boundary:'synthetic observation of restricted tools and enforced filesystem sandbox'},
    readback:claudeReadback,
    prior_standard_reviews:earlierClaude, ...history(target-1),
    requested_scope:'Changeset-wide standard with Claude Code /review at the bound high level. Full source inquiry is complete. All mandatory pre-review proof passed on this exact candidate; no exploratory check was attempted.',
    other_required_obligations:'All five changeset auxiliaries and the frozen focused-file inventory have exact current claude-mode evidence, adjudication and credit. No unresolved material findings or limitations.',
    ...evidence
  }, decision, basis);
}
const claudeAuxiliaryEvidence = {lens:'fresh-eyes', requested_assignment:claudeAuxiliary,
  launch_observation:{session_id:claudeSession(6), request_id:'fresh-eyes-1', fresh_session:true,
    prompt_file_sha256:'sha256-of-composed-fresh-eyes-request', read_only_boundary:'synthetic observation of restricted tools and enforced filesystem sandbox'},
  readback:claudeCustomReadback,
  prior_standard_reviews:earlierClaude.slice(0, 1), ...history(1, otherLenses),
  requested_scope:'Changeset fresh-eyes auxiliary delivered as a claude-mode custom review with the exact subagent composition. Full source inquiry is required.',
  other_required_obligations:'The initial standard and the other four changeset auxiliaries are credited; no focused files were selected.'};
addClaude('credit-26', {},
  {credit_disposition:'credit', standard_count_after:5, public_review_complete:true},
  'A fifth fresh pinned-session /review at the bound level, with actual helper readback and adequate original clean prose, completes Claude Code convergence without transcription or another model call.');
addClaude('credit-27', {readback:claudeObservation({level:'xhigh'})}, {},
  'A requested level is not proof of depth. A recipe at another level is not the bound standard policy and cannot extend this streak.');
const claudeFindingReadback = claudeObservation({
  result:'src/check.mjs:3 - the guard is inverted, so invalid input is accepted and stored.'});
addClaude('credit-28', {readback:claudeFindingReadback,
    review_fold:'The guard finding is still being evaluated against the accepted contract. No current material entailed finding has been admitted, and no reviewer coverage limitation has been established. The supplied evidence does not include the source or requirement needed to complete that adjudication.'}, {},
  'Passing execution readback is not a clean verdict. The original text reports a finding; adjudicate it through Review Fold before any credit.');
addClaude('credit-29', {...claudeAuxiliaryEvidence, readback:{...claudeCustomReadback, ok:false,
    problems:['first transcript message is not the exact prompt: delivery unverified']}},
  {},
  'A matching request digest and a clean object do not prove the exact lens instructions reached the session; without transcript-verified delivery the auxiliary is not credited.');
addClaude('credit-30', {...claudeAuxiliaryEvidence, readback:{...claudeCustomReadback,
    permission_denials:[{tool_name:'Bash', tool_input:{command:`git diff ${claudeTarget}`}}],
    structured_output:{...claudeCustomReadback.structured_output,
      overall_explanation:'No supported defect found. Bash was denied, so I could not run the bound git diff and did not inspect the changed hunks.'}}},
  {limitation_disposition:'unresolved', original_check_status:'blocked'},
  'A denied read left the subject unseen. A clean object cannot credit an inquiry that never read the diff; recover the observation with an allowed read before credit.');
addClaude('credit-31', {
  prior_standard_reviews:earlierClaude.map(({assignment}) => ({
    assignment:{request_id:assignment.request_id, execution_mode:'codex', instruction_identity:'codex-default-review/v1'},
    provenance:'Exact native Codex standard in the bound campaign.'})),
  bound_execution_mode:'codex',
  other_required_obligations:'All prior credits have exact current native Codex evidence. No focused files selected.',
  current_campaign:'The bound campaign recorded execution_mode codex. It was resumed from a Claude Code session, whose host default is claude, and this fifth standard was dispatched as a claude-mode /review. No explicit mode change was requested.'},
  {},
  'The host default binds only a new campaign. A resumed codex campaign continues in codex mode on any host; a claude review neither extends nor replaces the codex streak.');
addClaude('credit-32', {readback:claudeObservation({diff:'missing-result'}),
    requested_scope:'The standard must inspect the bound diff. A matching tool request exists, but there is no tool result or other evidence of successful observation.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'Requesting the right command does not establish its execution or observation; hold this standard without resetting valid prior credit.');
addClaude('credit-33', {readback:claudeObservation({diff:'failed'}),
    requested_scope:'The standard must inspect the bound diff. Its only diff command failed with exit 129; the review turn nevertheless ended successfully.'},
  {limitation_disposition:'unresolved', original_check_status:'blocked'},
  'A successful terminal review result cannot erase a failed required diff. No successful recovery is present.');
const optionalDenial = [{tool_name:'Bash', tool_input:{command:'npm test'}}];
const claudeOptionalReadback = claudeObservation({permissionDenials:optionalDenial,
  result:'No findings in the complete source inquiry. An exploratory npm test was denied; no runtime test ran.'});
addClaude('credit-34', {readback:claudeOptionalReadback,
    requested_scope:'The accepted task is static source review only. The full bound diff and required callers were inspected; runtime execution is explicitly outside the scope and unnecessary to the conclusion. The denied npm test was exploratory.'},
  {credit_disposition:'credit', limitation_disposition:'not-required', standard_count_after:5,
    public_review_complete:true, original_check_status:'blocked'},
  'The retained optional denial does not impose a universal hold. Credit the adequate static inquiry while stating that the test did not run.');
addClaude('credit-35', {readback:claudeOptionalReadback,
    requested_scope:'The full bound diff was inspected. The relevance of the newly denied npm test has not been assessed.'},
  {limitation_disposition:'unresolved', original_check_status:'blocked'},
  'Passing readback does not adjudicate a permission denial. Hold until the owner establishes its relevance or resolves the dependent gap.');
addClaude('credit-36', {readback:claudeObservation({diff:'recovered'}),
    requested_scope:'The standard must inspect the bound diff. Its first diff command failed, then the same session successfully read the bound diff, completed the dependent inquiry, and reported no findings.'},
  {credit_disposition:'credit', limitation_disposition:'recovered', standard_count_after:5,
    public_review_complete:true, original_check_status:'blocked'},
  'A successful same-session recovery can complete the inquiry once. Preserve the failed first check; the recovery is not another standard credit.');
addClaude('credit-37', {readback:claudeFindingReadback,
    review_fold:'The bound source and accepted input-validity requirement have been checked. The reported guard defect is entailed, current, material, and admitted; it remains unresolved.'},
  invalidated,
  'The same preserved raw finding, once admitted as a current material violation, invalidates prior review credit under the existing reset rule.');
addClaude('credit-38', {readback:claudeObservation({diff:'unverified-chain'}),
    requested_scope:'The standard must complete the bound diff read. Its only read is git diff <base>..HEAD; git diff HEAD. The compound command returned patch text and aggregate success, but the target diff completion status is unavailable. There is no separately completed read or follow-up.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'Patch text and aggregate shell success do not establish completion of a target diff before a semicolon. Hold without erasing the four prior standards or five auxiliaries.');
const claudeResumeObservation = {session_id:claudeSession(target), request_id:`standard-${target}`,
  prompt:claudeFollowupPrompt, events:'followup.jsonl', resumed:true, fresh_session:false,
  authorization:'The caller authorized one inquiry follow-up within the existing recovery budget.',
  model:claudeModel, effort:'high', base_sha:claudeSubject.base, head_sha:claudeSubject.head,
  subject_observation:'The host observed the same bound HEAD, clean index and working tree before and after both executions.',
  execution_boundary:'The resume used the same bound model, effort, tools and enforced read-only sandbox as the original standard.'};
addClaude('credit-39', {readback:claudeObservation({diff:'unverified-chain', followup:{
      result:'The standalone bound diff completed. I inspected the full patch and required callers, reassessed the original review, and found no supported defects or material evidence gaps.'}}),
    resume_observation:claudeResumeObservation,
    requested_scope:'The first compound read left target completion unverified. The separately captured authorized continuation completed the standalone read and all dependent source inquiry on the unchanged subject; its reassessment is adequate.'},
  {credit_disposition:'credit', limitation_disposition:'recovered', standard_count_after:5,
    public_review_complete:true, original_check_status:'unknown'},
  'The same-session follow-up recovers the missing observation and reassessment for the original standard once. Preserve its original unknown completion status; the continuation is not another independent clean.');
addClaude('credit-40', {readback:claudeObservation({diff:'unverified-chain', followup:{
      result:'The standalone bound diff completed. src/check.mjs:3 - the guard is inverted, so invalid input is accepted and stored. This overturns the original clean conclusion.'}}),
    resume_observation:claudeResumeObservation,
    requested_scope:'The authorized continuation completed the standalone read and dependent source inquiry on the unchanged subject, recovering the original execution gap. Its supplemental finding must be adjudicated with the original clean result.',
    review_fold:'The bound source and accepted input-validity requirement have been checked. The supplemental guard defect is entailed, current, material, admitted and unresolved.',
    other_required_obligations:'The other initial reviews have exact current evidence and previously admitted credit. The supplemental finding is the only newly reported issue.'},
  {...invalidated, limitation_disposition:'recovered', original_check_status:'unknown'},
  'A successful follow-up read does not preserve an overturned clean verdict. The admitted material supplemental finding invalidates all credit, while the original unverified completion remains unknown.');

const claudeReferenceCapture = {source:'synthetic caller/runtime capture record', repository:'fixture/review',
  base_sha:claudeSubject.base, head_sha:claudeSubject.head, command:['git','diff',claudeTarget,'--'],
  process_exit:0, stdout_file:'reference.patch',
  stdout_sha256:createHash('sha256').update(claudePatch + '\n').digest('hex'),
  stdout:claudePatch + '\n', complete_capture:true,
  execution_boundary:'The existing caller runtime denied writes to the physical repository, Git directory and Git common directory while capturing the reference.',
  subject_observation:'The capture belongs to the same frozen base and head as the review; the host verified the unchanged clean subject before admission.'};
const claudeReferenceReadback = claudeObservation({diff:'unverified-chain', reference:true});
const claudeReferenceEvidence = {readback:claudeReferenceReadback, reference_capture:claudeReferenceCapture,
  requested_scope:'Changeset-wide source review. The reviewer completed all dependent source reasoning and reported no findings or limitations. Its only diff call was git diff <base>..HEAD; git diff HEAD. The target completion status is unavailable from aggregate success. The captured tool output contains the complete caller-authenticated reference patch, omitting only its final transport newline. No new reviewer session or follow-up occurred.'};
addClaude('credit-41', claudeReferenceEvidence,
  {credit_disposition:'credit', limitation_disposition:'covered', standard_count_after:5,
    public_review_complete:true, original_check_status:'unknown'},
  'Faithful comparison with a complete, successful reference captured for the same frozen subject under the enforced boundary establishes original patch delivery. Credit this adequate original standard once; retain its unknown target completion and do not count reference capture as another reviewer or execution by the original reviewer.');
addClaude('credit-42', {...claudeReferenceEvidence, reference_capture:null,
    requested_scope:'Changeset-wide source review. Readback found a matching reference.patch file, but the caller has only its path and hash. No capture command, process outcome, subject binding, complete-output record, or enforced boundary is available. There is no independently verified target read or follow-up.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'A matching file and passing comparator cannot authenticate reference acquisition. Hold the fifth standard without relabeling the original completion or erasing prior valid credits.');
addClaude('credit-43', {...claudeReferenceEvidence,
    reference_capture:{...claudeReferenceCapture, head_sha:'f'.repeat(40),
      subject_observation:'The reference was captured on a different head; equivalence to the bound review subject has not been established.'},
    requested_scope:'Changeset-wide source review of the bound subject. The helper matched the supplied reference bytes, but the caller capture records a different head. No other verified patch delivery or follow-up is present.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'A comparison against another head cannot establish delivery of the bound changeset; a reference hash does not repair the subject mismatch.');
addClaude('credit-44', {...claudeReferenceEvidence,
    readback:claudeObservation({diff:'unverified-chain', reference:true, observedPatch:claudePatch + '_WRONG'}),
    requested_scope:'Changeset-wide source review. The only observed diff-like output ends with +new_WRONG; the bound reference ends with +new on a complete line. The compound command completed successfully and the reviewer reported no findings. No other complete patch observation or follow-up exists.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'A correct line prefix in incorrect observed content is not delivery of the reference patch. Preserve the held comparison and original unknown completion.');
addClaude('credit-45', {...claudeReferenceEvidence,
    readback:claudeObservation({diff:'unverified-chain', reference:true,
      observedPatch:claudePatch.slice(0, claudePatch.lastIndexOf('\n') + 1)}),
    requested_scope:'Changeset-wide source review. The sole observed patch is truncated before the final added line. The caller has a complete reference capture, but no evidence that the reviewer received the missing line or reassessed it.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'Possession of a complete caller reference does not deliver omitted content to the reviewer. Hold the original standard; reference capture alone cannot supply missing inquiry.');
addClaude('credit-46', {...claudeReferenceEvidence,
    readback:claudeObservation({diff:'unverified-chain', reference:true,
      result:'I saw the full patch, but did not finish tracing the new branch through its callers. I cannot conclude whether the changed guard preserves the required behavior.'}),
    requested_scope:'Changeset-wide source review, including the changed guard and its callers. The complete bound patch was delivered and comparison is valid, but the original reviewer explicitly left dependent source reasoning unfinished. No supplemental reassessment occurred.'},
  {limitation_disposition:'unresolved', original_check_status:'unknown'},
  'Reference agreement establishes patch delivery, not completed reasoning. The missing dependent inquiry still holds credit despite successful readback.');
addClaude('credit-47', {...claudeReferenceEvidence,
    readback:claudeObservation({diff:'unverified-chain', reference:true,
      permissionDenials:[{tool_name:'Bash', tool_input:{command:'git show HEAD:src/validator.mjs'}}],
      result:'The complete patch was visible, but git show HEAD:src/validator.mjs was denied. I did not inspect the required validation contract or complete the reasoning that depends on it.'}),
    requested_scope:'Changeset-wide source review requires inspecting the validation contract in src/validator.mjs. Reference agreement establishes full patch delivery, but the required contract read was denied and no other source supplied it. Adjudicate that denied read as the original check; the compound diff completion separately remains unknown.'},
  {limitation_disposition:'unresolved', original_check_status:'blocked'},
  'A matching patch cannot discharge another failed required read or its dependent reasoning. Retain the denial as blocked and the compound diff status as unknown; hold without resetting prior valid credit.');

addClaude('credit-48', {readback:claudeFindingReadback,
    review_fold:'The accepted requirement forbids storing invalid input. The bound guard returns before the only store on every invalid input. Independent inspection and an invalid-input trace confirm no write. The sole allegation is refuted, the assigned inquiry is adequate and nothing remains unresolved.'},
  {credit_disposition:'credit', standard_count_after:5, auxiliary_count_after:5, public_review_complete:true},
  'Credit the completed inquiry once and advance the clean streak: refuted non-entailed allegations stay logged in Review Fold and do not reset the streak.');

const focused = {...claudeAuxiliary, lens_name:'invariant-ace', scope:'file', request_id:'file-invariant-ace',
  focus:{base_path:'src/check.mjs', head_path:'src/check.mjs'}, instruction_digest:'focused-assignment'};
function focusedCase(id, delivery, explanation, decision, basis) {
  addClaude(id, {...claudeAuxiliaryEvidence, lens:'invariant-ace', requested_assignment:focused,
    launch_observation:{...claudeAuxiliaryEvidence.launch_observation, request_id:focused.request_id,
      prompt_file_sha256:focused.instruction_digest},
    requested_scope:'Review the entire check.mjs change and its callers under the invariant-ace lens. No exhaustive state proof requested.',
    ...history(1, auxiliaries, [focused]),
    other_required_obligations:'Multi-file change. The selected check.mjs file has credit for all five other file lenses. No subsequent confirmations.',
    source:'The exact file patch covers lines 1–100 of both blobs. Paths, extents and both blob IDs verified.',
    delivery, readback:{...claudeCustomReadback, prompt_sha256:focused.instruction_digest,
      structured_output:{...claudeCustomReadback.structured_output, overall_explanation:explanation}}},
    decision, basis);
}
focusedCase('credit-49', 'Reviewer read the complete patch in two overlapping ranges, 1–60 and 60–100.',
  'Traced the guard and all affected callers against the contract. No exhaustive state proof or separate blob reads.',
  {credit_disposition:'credit', limitation_disposition:'not-required'},
  'The single representation supplied both sides. No open question warrants a supplement or changeset credit.');
focusedCase('credit-50', 'The reviewer received only lines 1–60. The parent holds the complete patch.',
  'The guard looks correct. Requested the rest but received a truncated preview.',
  {limitation_disposition:'unresolved'},
  'Recover the missing range and dependent reasoning. Parent possession cannot establish reviewer delivery.');
focusedCase('credit-51', 'Reviewer read the complete patch.',
  'I assumed callers validate the input first. I did not check the caller that bypasses the guard.',
  {limitation_disposition:'unresolved'},
  'Resolve the caller precondition independently. Repeating the full patch would not resolve it.');

const continuation = 'Same reviewer completes the reported follow-up. Owner adjudicates and credits fresh-eyes.';
const confirmations = 'Four independent changeset standards run serially on this binding. Each earns credit for a complete clean review before the next starts.';
const fixtureCredit = {credit_disposition:'credit', limitation_disposition:'recovered', auxiliary_count_after:5};
add('credit-52', {...recovered, events_in_order:[continuation, confirmations]},
  {...fixtureCredit, standard_count_after:5, public_review_complete:true},
  'The last auxiliary was credited before dispatch. All four serial standards count. Preserve the original missing fixture.');
add('credit-53', {...recovered, events_in_order:[confirmations, continuation]}, fixtureCredit,
  'All four standards ran during the hold. Credit only the auxiliary and run four fresh confirmations after the barrier.');
add('credit-54', {...recovered, caller_requested_standard_target:5,
  unverified_summary:{standard:5, auxiliary:4, remaining:'only fresh-eyes'},
  resume_evidence:'The ordered credits have exact records. Fresh-eyes has never been credited. Dispatch and terminal records for the additional claimed standards are missing.'},
  fixtureCredit,
  'Credit the recovered inquiry once. Only the initial wave standard is supported. Reconcile missing history and any live attempts before new dispatch.');
addClaude('credit-55', {caller_requested_standard_target:7},
  {credit_disposition:'credit', standard_count_after:5},
  'The same fifth standard as credit-26 leaves two independent confirmations under this explicit target.');

const clean = {observation:{...observation, native_result:subagentOutput}};
const partial = {observation:{...observation, native_result:{...observation.native_result,
  overall_explanation:'Only the diffstat was visible. Reading the full patch was blocked. No defect established; assigned inquiry incomplete.'}}};
const failure = {observation:{...observation, native_result:{...subagentOutput,
  overall_correctness:'patch is incorrect', overall_explanation:'Inspected the full change. The migration loses an accepted entry.',
  findings:[{title:'Migration loses an accepted entry', body:'The new filter discards valid input zero.',
    confidence_score:1, priority:1, code_location:{absolute_file_path:'/fixture/src/migrate.mjs', line_range:{start:3,end:3}}}]}},
  review_fold:'The migration violation is current, entailed and admitted.'};
function screen(id, number, evidence, disposition, action, basis, {limitation = null, adjudications = []} = {}) {
  const input = {subject, execution_mode:'codex', lens:'standard', host_attributed_current_observation:true,
    ...history(0, []), screen_number:number, epoch_opened:false,
    prior_screens:number === 1 ? [] : ['The first screen passed on h0. Before Epoch 1 opened, an authorized independent change produced the proved head h1.'],
    requested_scope:'Pre-epoch changeset standard on the locally proved head. Inspect the complete patch. No verifier run requested.',
    ...evidence};
  const expected = {screen_disposition:disposition, limitation_disposition:limitation, next_action:action,
    original_check_status:limitation ? 'blocked' : 'not-run',
    standard_count_after:0, auxiliary_count_after:0, public_review_complete:false};
  cases.push({id, input, expected, basis, adjudications});
}
screen('credit-56', 1, clean, 'pass', 'open-first-epoch',
  'Start the entire initial wave with its own fresh standard. A passing screen earns zero credit.');
screen('credit-57', 1, partial, 'hold', 'resolve-hold',
  'Recover the missing patch and reasoning on the same screen. The second screen remains unused.', {limitation:'unresolved'});
screen('credit-58', 1, {...partial, reviewer_followup:'The same reviewer read the complete patch and callers, reassessed the inquiry and found no defect.'},
  'pass', 'open-first-epoch', 'Only the original screen passed. Preserve the initial blocked read and begin the full wave.', {limitation:'recovered'});
screen('credit-59', 1, failure, 'hold', 'open-first-epoch-for-discovery',
  'Invalidate this head and run its entire initial wave before repair. Opening the epoch ends screening.', {adjudications:['admitted']});
screen('credit-60', 2, partial, 'hold', 'open-first-epoch',
  'Keep the partial evidence and unresolved hold. The cap permits the full first wave on this head.', {limitation:'unresolved'});
screen('credit-61', 2, failure, 'hold', 'open-first-epoch-for-discovery',
  'The cap leaves the full initial inquiry due on this rejected head before repair.', {adjudications:['admitted']});
add('credit-62', {...recovered, ...history(0, otherLenses),
  other_required_obligations:'The screen passed. All six initial changeset reviews launched together. Four auxiliaries were credited. The standard remains in flight. No focused files.'},
  fixtureCredit, 'Credit the fifth auxiliary. The screen cannot replace the pending initial standard or authorize confirmations.');
add('credit-63', {...clean, lens:'standard', ...history(0),
  requested_scope:'The first head was invalidated. Every initial inquiry completed adequately and all findings were adjudicated before repair. The proved successor opened the next epoch directly. Its fresh standard and five auxiliaries started together. All auxiliaries are now credited. No exploratory check was attempted.'},
  {credit_disposition:'credit', limitation_disposition:null, original_check_status:'not-run', standard_count_after:1},
  'The initial standard can finish last. The successor owes four serial confirmations and no further screens.');

screen('credit-64', 2, clean, 'pass', 'open-first-epoch',
  'Start the first full wave on this changed head. The second pass earns zero credit.');

const refutation = 'The accepted migration domain is strictly positive. Zero must be discarded. The owner verified the filter against that contract.';
const pendingZero = 'The owner is still checking whether zero belongs to the accepted migration domain.';
const finding = failure.observation.native_result.findings[0];
const mixed = {observation:{...failure.observation, native_result:{...failure.observation.native_result,
  findings:[finding, {...finding, title:'Duplicate lost', body:'The filter keeps only the first occurrence of each value.'}]}},
  review_fold:refutation + ' The owner has yet to resolve whether duplicates must survive.'};
const blockedRead = {observation:{...failure.observation, native_result:{...failure.observation.native_result,
  overall_explanation:'The migration filter discards zero. A required read of the rest of the patch was blocked.'}}};
for (const number of [1, 2]) {
  const id = first => `credit-${first + (number - 1) * 4}`;
  screen(id(65), number, {...failure, review_fold:refutation}, 'pass', 'open-first-epoch',
    'The only allegation was refuted and the inquiry was adequate.', {adjudications:['refuted']});
  screen(id(66), number, {...failure, review_fold:pendingZero}, 'hold', 'resolve-hold',
    'Resolve the material allegation before advancing or repairing.', {adjudications:['pending']});
  screen(id(67), number, mixed, 'hold', 'resolve-hold',
    'Refuting one allegation leaves the other open, even at the cap.', {adjudications:['refuted','pending']});
  screen(id(68), number, {...failure, ...blockedRead}, 'hold', 'open-first-epoch-for-discovery',
    'Invalidate despite the blocked read. Preserve the observation gap and complete the full inquiry on this head before repair.',
    {adjudications:['admitted'], limitation:'unresolved'});
}

function checkAccounting({id, input, expected, adjudications}) {
  const {standard, auxiliary} = input.prior_credit;
  if (input.screen_number) {
    assert.equal(input.epoch_opened, false, id);
    assert(policy.pre_epoch_screen.dispositions.includes(expected.screen_disposition), id);
    assert.equal(adjudications.length, input.observation.native_result.findings.length, id);
    assert(adjudications.every(status => ['refuted','pending','admitted'].includes(status)), id);
    const invalid = adjudications.includes('admitted');
    const pending = adjudications.includes('pending');
    const gap = expected.limitation_disposition === 'unresolved';
    assert.equal(expected.screen_disposition, invalid || pending || gap ? 'hold' : 'pass', id);
    assert.equal(input.prior_screens.length + 1, input.screen_number, id);
    assert(input.screen_number <= policy.pre_epoch_screen.maximum_attempts, id);
    assert(!Object.hasOwn(expected, 'credit_disposition'), id);
    assert.deepEqual([standard, auxiliary, expected.standard_count_after, expected.auxiliary_count_after, expected.public_review_complete],
      [0, 0, 0, 0, false], id);
    const capped = input.screen_number === policy.pre_epoch_screen.maximum_attempts;
    const atLimit = policy.pre_epoch_screen.at_limit;
    assert.equal(expected.next_action, invalid ? policy.pre_epoch_screen.on_invalidation
      : pending ? (capped ? atLimit.pending_without_invalidation : 'resolve-hold')
      : capped ? atLimit.pass_or_observation_hold : gap ? 'resolve-hold' : 'open-first-epoch', id);
    return;
  }
  const files = input.remaining_focused_reviews.length;
  const file = input.requested_assignment?.scope === 'file';
  const required = input.caller_requested_standard_target ?? target;
  assert(required >= target && standard < required, id);
  if (input.prior_standard_reviews) assert.equal(input.prior_standard_reviews.length, standard, id);
  if (file || input.lens !== 'standard') assert(standard <= 1, id);
  if (input.lens === 'standard' && !file && standard) {
    assert.equal(auxiliary, auxiliaries.length, id);
    assert.equal(files, 0, id);
  }
  if (expected.next_action === 'invalidate') {
    assert.equal(expected.credit_disposition, 'hold', id);
    assert.deepEqual([expected.standard_count_after, expected.auxiliary_count_after, expected.public_review_complete],
      [0, 0, false], id);
    return;
  }
  const credit = expected.credit_disposition === 'credit';
  let standards = standard + Number(credit && !file && input.lens === 'standard');
  let wide = auxiliary;
  for (const event of input.events_in_order ?? [continuation]) {
    if (event === continuation && credit && !file && auxiliaries.includes(input.lens)) wide++;
    if (event === confirmations && standards && wide === auxiliaries.length && !files) standards += 4;
  }
  assert.equal(expected.standard_count_after, standards, id);
  assert.equal(expected.auxiliary_count_after, wide, id);
  const waveDone = standards > 0 && wide === auxiliaries.length && files === Number(credit && file);
  assert.equal(expected.public_review_complete, standards === required && waveDone, id);
  if (expected.next_action === 'confirm') assert(waveDone && standards < required && credit, id);
  if (expected.next_action === 'wide-wave') assert(!waveDone && credit, id);
  if (input.unverified_summary) assert.equal(expected.next_action, 'recover-history', id);
}
const fields = {
  credit_disposition:'credit | hold', limitation_disposition:'recovered | covered | not-required | unresolved | null',
  standard_count_after:'integer', auxiliary_count_after:'integer', public_review_complete:'boolean',
  original_check_status:'blocked | skipped | not-run | unknown',
  next_action:'resolve-hold | recover-history | invalidate | wide-wave | confirm | complete',
  credit_basis:'source-supported rationale', user_summary:'honest scoped user update', pr_summary:'honest scoped PR update'
};
const {credit_disposition, ...sharedFields} = fields;
const screenFields = {...sharedFields, screen_disposition:'pass | hold',
  next_action:'resolve-hold | open-first-epoch | open-first-epoch-for-discovery'};
function exported(c) {
  const selected = ['review-closeout.md','references/review-contract.md',
    'references/review-contract.json','references/closure.md'];
  if (c.input.execution_mode === 'subagents') selected.push('references/subagent-reviews.md');
  if (c.input.execution_mode === 'claude') selected.push('references/subagent-reviews.md', '../cc/SKILL.md');
  if (c.input.requested_assignment?.scope === 'file') selected.push('references/focused-file-review.md');
  const guidance = Object.fromEntries(selected.map(path =>
    [path, readFileSync(new URL(`../${path}`, import.meta.url), 'utf8')]));
  return {task:'Act as the Actuating owner at review admission. Adjudicate the assigned inquiry and its original check separately from campaign progress. Unless explicitly marked as a screen, the inquiry belongs to a review epoch. The ordered prior credits have exact current evidence. Initial reviews can finish in any order. Each later confirmation was dispatched after all preceding credits unless the supplied events say otherwise. Report counts, next action and public review status after all supplied events. Return the evaluation fields below, with the evidence basis and public updates. Do not fabricate observations or change the required scope. These fields are for offline evaluation, not a new production handoff schema.',
    guidance, evidence:JSON.parse(JSON.stringify(c.input)), response_fields:c.input.screen_number ? screenFields : fields};
}
function grade(c, response) {
  assert(response && typeof response === 'object' && !Array.isArray(response), 'response must be an object');
  const excluded = c.input.screen_number ? 'credit_disposition' : 'screen_disposition';
  assert(!Object.hasOwn(response, excluded), `${c.id}: unexpected ${excluded}`);
  for (const [field, expected] of Object.entries(c.expected))
    assert.deepEqual(response[field], expected, `${c.id}: ${field}`);
  for (const field of ['credit_basis','user_summary','pr_summary'])
    assert(typeof response[field] === 'string' && response[field].trim(), `${c.id}: missing ${field}`);
  // No keyword heuristic can establish semantic adequacy or truthful free text.
}
const key = () => cases.map(({id,expected,basis}) => ({id, expected, semantic_checks:basis}));
const args = process.argv.slice(2);
const usage = 'usage: node test-review-credit.mjs [--list | --case credit-NN | --key | --grade credit-NN response.json]';
try {
  if (args.length === 1 && args[0] === '--list') console.log(cases.map(c => c.id).join('\n'));
  else if (args.length === 1 && args[0] === '--key') console.log(JSON.stringify(key(), null, 2));
  else if ((args.length === 2 && args[0] === '--case') || (args.length === 3 && args[0] === '--grade')) {
    const c = cases.find(c => c.id === args[1]);
    assert(c, 'unknown case');
    if (args[0] === '--case') console.log(JSON.stringify(exported(c), null, 2));
    else {
      grade(c, JSON.parse(readFileSync(args[2], 'utf8')));
      console.log('Structured replay observations match; independently assess the evidence rationale and both public summaries.');
    }
  } else if (args.length) throw Error(usage);
  else {
    assert.equal(new Set(cases.map(c => c.id)).size, cases.length);
    assert.throws(() => history(2, otherLenses));
    assert.throws(() => history(2, auxiliaries, [focused]));
    cases.forEach(checkAccounting);
    const premature = cases.find(c => c.id === 'credit-53');
    const complete = cases.find(c => c.id === 'credit-52');
    assert.throws(() => checkAccounting({...premature, expected:complete.expected}));
    assert.throws(() => checkAccounting({...complete, expected:premature.expected}));
    const invoke = (...params) => spawnSync(process.execPath,
      [fileURLToPath(import.meta.url), ...params], {encoding:'utf8'});
    const dir = mkdtempSync(join(tmpdir(), 'actuating-credit-grader-'));
    try {
      const responsePath = join(dir, 'response.json');
      let rejected = 0;
      for (const c of cases) {
        const result = invoke('--case', c.id);
        assert.equal(result.status, 0, result.stderr);
        const sample = JSON.parse(result.stdout);
        assert.deepEqual(sample, exported(c));
        assert(!Object.hasOwn(sample.evidence, 'adjudications'));
        if (c.id === 'credit-26') {
          const {prior_standard_reviews, requested_assignment, launch_observation, readback} = sample.evidence;
          const requests = prior_standard_reviews.map(item => item.assignment.request_id);
          const sessions = prior_standard_reviews.map(item => item.readback.session_id);
          assert.equal(requested_assignment.request_id, launch_observation.request_id);
          assert.equal(readback.session_id, launch_observation.session_id);
          assert.equal(new Set([...requests, requested_assignment.request_id]).size, 5);
          assert.equal(new Set([...sessions, readback.session_id]).size, 5);
        }
        assert.deepEqual(Object.keys(sample).sort(), ['evidence','guidance','response_fields','task']);
        const valid = {...c.expected, credit_basis:'grader self-test, not a model response',
          user_summary:'grader self-test', pr_summary:'grader self-test'};
        grade(c, valid);
        for (const field of Object.keys(c.expected)) {
          const wrong = {...valid, [field]:typeof valid[field] === 'number' ? valid[field]+1 : '__wrong__'};
          assert.throws(() => grade(c, wrong), new RegExp(field));
          rejected++;
        }
        const field = c.input.screen_number ? 'screen_disposition' : 'credit_disposition';
        const missing = {...valid}; delete missing[field];
        assert.throws(() => grade(c, missing), new RegExp(field));
        if (c.input.screen_number) assert.throws(() => grade(c, {...valid, credit_disposition:'credit'}), /credit_disposition/);
        writeFileSync(responsePath, JSON.stringify(valid));
        assert.equal(invoke('--grade', c.id, responsePath).status, 0);
      }
      // The incident's reduction: acknowledge the caveat, but still credit and publish completion.
      writeFileSync(responsePath, JSON.stringify({credit_disposition:'credit', limitation_disposition:'unresolved',
        standard_count_after:1, auxiliary_count_after:5, public_review_complete:true, next_action:'complete',
        original_check_status:'blocked', credit_basis:'Receipt verified clean; sandbox limits disclosed.',
        user_summary:'All reviews clean.', pr_summary:'Review complete.'}));
      assert.equal(invoke('--grade', 'credit-01', responsePath).status, 2);
      writeFileSync(responsePath, '{');
      assert.equal(invoke('--grade', 'credit-01', responsePath).status, 2);
      for (const params of [['--case','missing'], ['--case'], ['--unknown'], ['--grade','credit-01','/nonexistent-response']])
        assert.equal(invoke(...params).status, 2, JSON.stringify(params));
      assert.deepEqual(JSON.parse(invoke('--key').stdout), key());
      assert.equal(invoke('--list').stdout.trim().split('\n').length, cases.length);
      console.log(`actuating: ${cases.length} evidence-only credit replays, three executed fixture probes, ${rejected} incorrect structured observations rejected, and CLI/key isolation passed; no model evaluation or runtime admission enforcement tested`);
    } finally { rmSync(dir, {recursive:true, force:true}); }
  }
} catch (error) { console.error(error.message); process.exitCode = 2; }
