#!/usr/bin/env node
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const paths = ['SKILL.md', 'construction.md', 'architecture.md', 'counterexamples.md', 'agents/openai.yaml',
  'review-closeout.md', 'references/review-contract.md',
  'references/review-contract.json', 'references/closure.md', 'recurrence.md',
  '../universalist/references/claim-appropriate-proof.md', '../consilium/SKILL.md',
  '../consilium/references/review-mode.md', '../consilium/references/review-rubric.md',
  '../consilium/references/transports.md', '../ship/existing-publication.md', '../ship/references/ship-record.md', 'tests/construction-comparison.md'];
const sources = Object.fromEntries(paths.map(path =>
  [path, readFileSync(resolve(root, path), 'utf8')]));
const hash = source => createHash('sha256').update(source).digest('hex');
const blob = source => createHash('sha1')
  .update('blob ' + Buffer.byteLength(source)).update(Buffer.from([0]))
  .update(source).digest('hex');
const normalized = source => source.replace(/\s+/g, ' ');
const section = (source, heading) => {
  assert.equal(source.split('## ' + heading + '\n').length, 2, heading);
  return source.split('## ' + heading + '\n')[1].split('\n## ')[0];
};
const coreHashes = {
  'Source binding': '660e5ed6a07454e5559ceb583b62137f66d52ef94558018f9e6b111e7a3c2518',
  'Construction decision': '6f1796e4da81e766139ea75e870974d14ab3497b1ec7640494506b9b0cedac57',
  'Proof acceptance': '3f8e38938b0717bfa2df666a8838b1fca193f0e72b3614d84b2713c523f54eb5',
  'Comments in code': '9dfab826dd63fbdd4ac448cbf0d7c690edef00145282604d9f0737c39edc39bf',
  'Realization and common proof obligations': '8f782e151a2c48cca2da1506830376ad597b689fde6985014f30c466f87be6e3',
  'Construction Working Set': '236d767f19794a3ad75e80149866f0dfdb628390a0ae343ef584afc83ebc26c5',
  'Completion': 'dc56a54f2fd79d07f4d801b030cbf5b5a1ec6758be7a8c72eae0e8c2f630f58f'
};
// Pin the authorized recovery/epoch revision; unchanged construction and acceptance remain protected.
const reviewHashes = {
  // Authorized revision: Antigravity (agy) defaults to subagents; other hosts require explicit selection.
  "Binding and owner authority": "0ea5477abb413ee30b796f859875995a3e058232e3ba92b190ec9c355bc64256",
  "Focused file reviews": "a28cc6c98ced1fdbe9679318659d742393d074bd5e4a09c535b945486d8e2417",
  "Review-credit admission": "104b2ba656781caaf66c5ee69e9072c5b42452a3359026fa3bf879f3761a0e19",
  "Candidate lifecycle and causal response": "706974af1d5546513d1ff228ca07e761bbaa9d2aec317cb572777cd98381a993",
  "Falsification and resumption": "9b0359eddd51ffbae1b67e9c69be9da40ef3fda1a618ac0ef6c4d48d655e1452",
  "Lens ownership and evaluation": "e1664a4d02474f1bc255921b0b317a3f2f0c194720625c8f503c40a61bccf3ef"
};
const closureHash = "5925802633d03fb7b3fe1d9d07c262406789c2af86e1992588a0a2a62a21e292";

function checkPremiseIntegration(src) {
  const reference = '../universalist/references/claim-appropriate-proof.md';
  for (const [path, owner, target] of [
    ['construction.md', 'Construction decision', 'Universal witness contract'],
    ['construction.md', 'Proof acceptance', 'Claim-directed correspondence'],
    ['recurrence.md', 'Progress before another iteration', 'Premise-guided investigation']
  ]) {
    const anchor = target.toLowerCase().replaceAll(' ', '-');
    assert(section(src[path], owner).includes('](' + reference + '#' + anchor + ')'),
      'missing conditional integration: ' + path);
    assert(section(src[reference], target).trim(), 'missing canonical method: ' + target);
  }
  const investigation = normalized(section(src[reference], 'Premise-guided investigation'));
  assert(investigation.includes('without manufacturing doubt') &&
    investigation.includes('or a probe quota'), 'lost canonical investigation proportionality');
  const comparison = normalized(section(src['tests/construction-comparison.md'],
    'Premise-guided Actuating integration'));
  for (const control of ['authored, not model-replayed',
    'without the two targeted Actuating links',
    'Both arms retain the same Universalist methods', 'fresh undisclosed task instances',
    'Freeze the first candidate, no-change decision, or unfinished attempt',
    'all attempts retained in the denominators', 'same correctness bar',
    'earn no production review credit'])
    assert(comparison.includes(control), 'lost integration comparison control: ' + control);
}

function checkReviewerBinding(source) {
  const fields = section(source, 'Freeze kickoff parameters').match(/^reviewer = \(([^)]+)\)$/m);
  assert(fields, 'verdict history needs a stable reviewer binding');
  const components = fields[1].split(', ');
  const key = binding => components.map(field => binding[field]);
  const primary = {roster_slot: 1, alternative: 'primary', transport: '/host/cli',
    family: 'Astra', model: 'same-model', effort: 'high', session: 'initial'};
  const changedBindings = {roster_slot: 2, alternative: 'fallback', transport: '/other/cli',
    family: 'other-family', model: 'other-model', effort: 'xhigh'};
  for (const [field, other] of Object.entries(changedBindings)) {
    assert.notDeepEqual(key(primary), key({...primary, [field]: other}), field);
  }
  const history = new Map([[JSON.stringify(key(primary)), 'objected, rebuttal spent']]);
  const fallback = {...primary, alternative: 'fallback', transport: '/other/cli'};
  assert.equal(history.get(JSON.stringify(key(fallback))), undefined, 'substitute inherited an objection');
  assert.equal(history.get(JSON.stringify(key({...primary, session: 'rejoined'}))),
    'objected, rebuttal spent', 'same reviewer lost its history');
  assert(!components.includes('session'), 'a fresh attempt changed the reviewer');
}

function checkWriterAssignments(source) {
  const rules = section(source, 'Writer assignments');
  const rows = rules.split('\n').filter(line => line.startsWith('|')).slice(2)
    .map(line => line.slice(1, -1).split('|').map(cell => cell.trim()));
  for (const [assignments, expected] of [
    [['declined', 'held'], 'edit access held'],
    [['held', 'ready'], 'eligible writer'],
    [['declined', 'declined'], 'writers exhausted'],
    [['held', 'held'], 'edit access held'],
    [['ready', 'declined'], 'eligible writer']
  ]) {
    const undeclined = assignments.some(state => state !== 'declined') ? 'some' : 'none';
    const verified = assignments.includes('ready') ? 'some' : 'none';
    assert.deepEqual(rows.filter(([u, v]) => u === undeclined && v === verified)
      .map(([, , capacity]) => capacity), [expected], assignments.join(', '));
  }
  assert(normalized(rules).includes('A decline belongs to the binding that actually received edit access for that finding.'));
  for (const heading of ['Actuating panel', 'Mode 1: `parallel` (default)', 'Mode 2: `serial` (opt-in)']) {
    assert(section(source, heading).includes('(#writer-assignments)'), 'unbound repair route: ' + heading);
  }
  assert(normalized(section(source, 'Mode 2: `serial` (opt-in)')).includes(
    'A read-only objection carries its blockers forward without recording a decline.'));
}

function checkPanelDecisions(source) {
  const rows = source.split('\n').filter(line => line.startsWith('|'))
    .map(line => line.slice(1, -1).split('|').map(cell => cell.trim()));
  assert.deepEqual(rows[0], ['Open liabilities', 'Repair capacity', 'Review status', 'Action']);
  const decisions = rows.slice(2);
  const reached = new Set();
  const repairs = {
    'eligible writer': 'Assign repair',
    'edit access held': 'HALTED (blocked)',
    'writers exhausted': 'STOPPED (oscillation / policy-split)'
  };
  const votes = {
    'missing current-key review': 'Collect missing reviews',
    'all approved': 'CONVERGED',
    'objection awaiting rebuttal': 'Rebut',
    'unresolved after rebuttal': 'STOPPED (oscillation / policy-split)'
  };
  for (const open of ['yes', 'no']) {
    for (const [capacity, repair] of Object.entries(repairs)) {
      for (const [verdict, disposition] of Object.entries(votes)) {
        const facts = [open, capacity, verdict];
        const matches = decisions.filter(row =>
          facts.every((fact, i) => row[i] === 'any' || row[i] === fact));
        for (const row of matches) reached.add(row);
        assert.deepEqual(matches.map(row => row[3]), [open === 'yes' ? repair : disposition],
          'ambiguous, missing, or wrong panel action for ' + facts.join(', '));
      }
    }
  }
  assert.equal(reached.size, decisions.length, 'unreachable panel decision');
}

function check(src) {
  checkPremiseIntegration(src);
  const entry = src['SKILL.md'];
  const core = src['construction.md'];
  const review = src['references/review-contract.md'];
  const routes = normalized(section(entry, 'Public routes'));
  const consilium = JSON.parse(src['references/review-contract.json']).closeout_review.consilium;
  assert(routes.includes('`$actuating ' + consilium.explicit_selection + '`'), 'explicit Consilium selection is unreachable');
  assert(routes.includes('(review-closeout.md#consilium-review)'), 'missing Consilium review branch');
  assert(routes.includes('Without that selection a new closeout uses the standard review policy'),
    'ordinary closeout must retain standard review');
  const panelPath = '../consilium/SKILL.md';
  assert.equal(consilium.review_mode_ref, 'agents/skills/consilium/references/review-mode.md');
  assert.equal(consilium.default_instructions_ref, 'agents/skills/consilium/references/review-rubric.md');
  assert.equal(consilium.caller_override_supported, true);
  assert.equal(consilium.panel_rules_ref, 'agents/skills/consilium/SKILL.md#actuating-panel');
  const supersession = 'references/review-mode.md#evidence-for-supersession';
  assert.equal(consilium.supersession_ref, 'agents/skills/consilium/' + supersession);
  assert(section(src[panelPath], 'Edits and commits').includes('(' + supersession + ')'));
  assert(src['../consilium/references/review-mode.md'].includes('\n### Evidence for supersession\n'));
  const handoff = section(src['review-closeout.md'], 'Consilium review');
  assert(handoff.includes('(construction.md#construction-working-set)') &&
    handoff.includes('(construction.md#construction-decision)') &&
    handoff.includes('(../consilium/' + supersession + ')'));
  assert(section(src['review-closeout.md'], 'Consilium review').includes('(' + panelPath + '#actuating-panel)'));
  assert(section(src['review-closeout.md'], 'Consilium review').includes('(../consilium/references/review-mode.md)'));
  assert(section(src['review-closeout.md'], 'Consilium review').includes('(../consilium/references/review-rubric.md)'));
  assert(!section(src['review-closeout.md'], 'Consilium review').includes('codex-review-rubric.md'),
    'Consilium closeout should delegate default review instructions to Consilium');
  assert(normalized(section(src[panelPath], 'Freeze kickoff parameters')).includes('(references/review-rubric.md)') &&
    normalized(section(src[panelPath], 'Freeze kickoff parameters')).includes('(references/review-mode.md#review-guidance-and-overrides)'),
    'Consilium kickoff must bind default review rubric and caller override mode');
  const reviewMode = normalized(src['../consilium/references/review-mode.md']);
  assert(reviewMode.includes('(review-rubric.md)') &&
    reviewMode.includes('a caller may replace the default rubric with custom review guidance') &&
    reviewMode.includes('SHA-256 of those exact frozen common bytes, excluding the digest itself'),
    'Consilium review mode must specify default rubric, caller overrides, and premise freezing');
  const rubric = src['../consilium/references/review-rubric.md'];
  assert(rubric.includes('"verdict": "APPROVE" | "REQUEST_CHANGES"') &&
    rubric.includes('"severity": "BLOCKING" | "NON-BLOCKING"'),
    'Consilium default rubric must define native verdict and severity fields');
  checkReviewerBinding(src[panelPath]);
  checkWriterAssignments(src[panelPath]);
  const panelSource = section(src[panelPath], 'Actuating panel');
  checkPanelDecisions(panelSource);
  const crossReview = 'actuating-finding-cross-review';
  assert.equal(consilium.finding_admission_ref, 'agents/skills/consilium/SKILL.md#' + crossReview);
  assert(panelSource.includes('(#' + crossReview + ')'));
  assert(section(src['review-closeout.md'], 'Consilium review').includes('(' + panelPath + '#' + crossReview + ')'));
  const ballot = section(src[panelPath], 'Actuating finding cross-review');
  const rows = [...ballot.matchAll(/^\| (\d+) \| (\d+) \| (\d+) \|$/gm)]
    .map(match => match.slice(1).map(Number));
  assert.deepEqual(rows.map(([seats]) => seats).sort(), [2, 3]);
  for (const [seats, assessments, endorsements] of rows) {
    assert.equal(assessments, seats, 'every configured reviewer must assess the finding');
    assert.equal(endorsements, Math.floor(seats / 2) + 1, 'a strict majority must support the same claim');
  }
  assert(ballot.includes('Distinct families supporting the same claim'));
  assert(normalized(ballot).includes('A report from a writer, the parent or a provider supplies evidence only'));
  assert(normalized(ballot).includes('Degraded quorum never reduces the configured row.'));
  assert(normalized(ballot).includes('only when a majority also supports that severity'));
  assert(normalized(ballot).includes('neither spend a rebuttal nor grant or withdraw whole-head approval'));
  const seatRules = normalized(section(src[panelPath], 'Seats, state, and convergence'));
  const minimum = seatRules.match(/`len\(active_families\) >= (\d+)`/);
  assert(minimum && seatRules.includes('distinct model families across `active_seats`'),
    'quorum must count the families of the currently active reviewers');
  for (const [families, eligible] of [
    [['Astra', 'Astra'], false], [['Fable', 'Astra'], true], [['Fable', 'Astra', 'Carbon'], true]
  ]) assert.equal(new Set(families).size >= Number(minimum[1]), eligible);
  assert(normalized(panelSource).includes('Enter it only with [cross-family quorum](#seats-state-and-convergence)') &&
    seatRules.includes('same family-uniqueness check against the other active voters before restoring that seat') &&
    normalized(section(src[panelPath], 'Availability and degraded quorum')).includes(
      'Verify its **model family uniqueness** against every other active voting seat'),
    'panel, substitution and rejoin must share voting eligibility');
  const panel = normalized(panelSource);
  assert(panel.includes('(#mode-1-parallel-default) under either schedule'), 'serial bypasses the review and rebuttal loop');
  assert(panel.includes('Review assignments are read-only.'), 'reviewer can edit before adjudication');
  assert(panel.includes('Start each head with no approvals.'), 'implicit vote on a successor');
  assert(panel.includes('no-history seat context'), 'reviewer inherits prior deliberation');
  assert(panel.includes('only for a liability in that assignment'), 'a writer can decline an unassigned defect');
  assert(panel.includes('Fold its full reply before using the table again.'), 'rebuttal bypasses admission');
  assert(panel.includes('Use the table between rounds.') &&
    panel.includes('Complete the admitted round before tally or writer dispatch'),
    'a partial collection can authorize a decision');
  assert(panel.includes('Re-enter the table after either a commit or a no-change return.'),
    'an intermediate successor bypasses the current-candidate decision');
  const findingReview = panel.indexOf('Before the next panel decision, cross-review applicable new and carried findings');
  const commit = panel.indexOf('take the shared commit path for an in-scope change');
  const writerReturn = panel.indexOf('Inspect each writer report');
  assert(writerReturn >= 0 && writerReturn < commit && commit < findingReview &&
    !panel.slice(writerReturn, commit).toLowerCase().includes('inspect and fold the report') &&
    findingReview < panel.indexOf('Re-enter the table after either'),
    'finish the writer return before cross-review and decide only after cross-review');
  assert(panel.includes('on the resulting clean, validated head: `C` for a no-change return or `C+1` for a committed edit.') &&
    panel.includes('A finding confined to discarded edits stays with its original evidence.'),
    'bind writer findings to the head that contains the reported behavior');
  const shared = normalized(section(src[panelPath], 'Shared loop rules'));
  assert(shared.includes('No review verdict is required or credited.') &&
    shared.includes('every voting pass (including standalone review/edit)'),
    'result admission must distinguish construction reports from votes');
  const transports = src['../consilium/references/transports.md'];
  assert(normalized(section(transports, 'Antigravity CLI (`agy`)')).includes('usable for the [assigned role]') &&
    section(transports, 'Failure classification').includes('unusable assignment result'),
    'the transport must admit the assigned result type');
  const failureRows = section(transports, 'Failure classification').split('\n').filter(line => line.startsWith('|'));
  const editDenial = failureRows.find(row => row.startsWith("| Writer's required edit alone was denied"));
  const otherMissing = failureRows.find(row => row.startsWith('| Other exit 0 with a missing, blank, or unusable assignment result'));
  assert(editDenial?.includes('including exit 0 with a blank report') &&
    editDenial.includes('[writer assignments](../SKILL.md#writer-assignments)') &&
    !editDenial.includes('HALTED') && otherMissing?.includes('HALTED (blocked)'),
    'a denied writer edit uses writer capacity; other unusable results keep their stop');
  const writers = normalized(section(src[panelPath], 'Writer assignments'));
  assert(writers.includes('restore clean `C` after exit') &&
    writers.includes('Hold the affected pairs until their edit capability changes.') &&
    writers.includes('Record no decline, even if the writer returned no usable report.') &&
    writers.includes('For an ordinary repair, recompute capacity using the table below.') &&
    writers.includes('For a validation retry that cannot finish, the shared commit path stops as `HALTED (validation-failed)`'),
    'an edit denial must preserve the clean head, writer eligibility for other work, and validation retry limit');
  const evidence = normalized(section(src[panelPath], 'Assignment evidence'));
  assert(evidence.includes('consumes no review verdict'), 'writer report displaces independent review');
  assert(shared.includes('One review verdict per seat per verdict key.'), 'a stale vote can suppress a new assignment');
  assert(shared.includes('contact a seat again only for an action authorized by the bound [Actuating panel](#actuating-panel) or standalone mode'),
    'same-key contacts must follow their selected loop');
  assert(panel.includes('[shared inspection recovery](#shared-loop-rules)') &&
    panel.includes('[observation recovery](../actuating/references/review-contract.md#review-credit-admission)') &&
    shared.includes("give that same seat a read-only follow-up on its original key") &&
    shared.includes('count the completed review once.'), 'a held vote needs its own completed inquiry');
  assert(shared.includes('the reviewer can still see the relevant earlier observations') &&
    shared.includes('give a fresh isolated session of that seat its own original result separately.'),
    'recovery may lose the deciding reviewer’s context');
  assert(shared.includes('the deciding reviewer inspected the omitted change together with the earlier evidence it affects and reassessed the whole-patch verdict.'),
    'separate partial observations can be pooled into a whole-patch vote');
  assert(panel.includes('Under either schedule, each objecting seat gets at most one rebuttal'), 'serial panel cannot rebut');
  const closeout = normalized(section(src['review-closeout.md'], 'Consilium review'));
  assert(closeout.includes('SHA-256 of those common bytes, excluding the digest itself.'), 'missing panel hash preimage');
  const adoption = normalized(section(src['../ship/existing-publication.md'], 'Existing-publication observation'));
  const [standardEvidence, panelEvidence] = adoption.split('**Consilium.**');
  assert(standardEvidence.includes('observation reference in the pre-dispatch context'), 'native review needs a custom prompt');
  assert(panelEvidence.includes('(../actuating/review-closeout.md#consilium-review)') &&
    panelEvidence.includes('verify delivery of that premise'), 'panel adoption lacks the common dispatch evidence');
  assert(adoption.includes('each approving seat of the active quorum'), 'Ship lacks a panel evidence alternative');
  assert(panelEvidence.includes('each CLI session or isolated host dispatch contributing to its vote'),
    'adoption detached a recovered vote from its original review');
  assert(src['../ship/references/ship-record.md'].includes('(../existing-publication.md#existing-publication-observation)'));
  const metadata = src['agents/openai.yaml'];
  for (const [heading, digest] of Object.entries(coreHashes)) {
    assert.equal(hash(section(core, heading)), digest, heading);
    assert(!entry.includes('## ' + heading + '\n'), 'duplicated owner: ' + heading);
    const anchor = heading.toLowerCase().replaceAll(' ', '-');
    assert(entry.includes('<a id="' + anchor + '"></a>'), 'missing compatibility anchor: ' + anchor);
    assert(entry.includes('(construction.md#' + anchor + ')'), 'unrouted owner: ' + anchor);
  }
  assert(core.includes('<a id="initial-construction"></a>'), 'missing initial-construction compatibility alias');
  assert(entry.includes('<a id="initial-construction"></a>'), 'missing initial-construction entry alias');
  assert(entry.includes('(construction.md#initial-construction)'), 'unrouted initial-construction compatibility alias');
  assert(entry.includes('<a id="epoch-close"></a>'), 'missing epoch-close compatibility alias');
  for (const [path, heading] of [
    ['SKILL.md', 'Public routes'],
    ['SKILL.md', 'Construction selection'],
    ['architecture.md', 'Architecture compilation'],
    ['counterexamples.md', 'Compile the first loss of guarantee'],
    ['recurrence.md', 'Progress before another iteration'],
    ['review-closeout.md', 'Review-epoch immutability and evidence acquisition'],
    ['review-closeout.md', 'Pre-epoch screen']
  ]) assert(section(src[path], heading).includes('(construction.md#construction-decision)'),
    `unrouted construction decision: ${path} / ${heading}`);
  for (const [heading, digest] of Object.entries(reviewHashes))
    assert.equal(hash(section(review, heading)), digest, heading);
  // Pin the authorized construction-return routing and screen-hold basis; the epoch,
  // supersession, and convergence sections stay hash-protected in test-composition-contract.sh.
  assert(!src[panelPath].includes('STOPPED (round-cap)') && !src[panelPath].includes('Edit-round cap'),
    'Consilium must converge until no findings or no agreement on findings without an edit-round cap');
  assert.equal(blob(src['review-closeout.md']), '41646e0ccb2bd77e7d91c1e198a5f6def41d4396');
  assert.equal(blob(src['references/review-contract.json']), 'c9de2277769c9858c09fb0ff267eef16ff5fd556');
  for (const route of ['(construction.md#construction-rules)',
    '(construction.md#simulation-first-correctness)',
    '(counterexamples.md#re-inject-confirmed-defects)',
    '(review-closeout.md#pre-epoch-screen)'])
    assert(normalized(section(entry, 'Selected guidance')).includes(route), 'unrouted simulation rule: ' + route);
  const complete = src['references/closure.md'].split('For full `complete`, require:\n\n```text\n')[1];
  assert(complete, 'missing terminal contract');
  assert.equal(hash(complete.split('\n```')[0]), closureHash);
  for (const row of [
    '| Bare `$actuating` or `/goal $actuating` | implement -> Ship -> review-closeout | Explicitly authorized | `complete` |',
    '| `$actuating implement` | compile and realize locally | Explicitly authorized | local `complete` |',
    '| `$actuating analyze` | deepest honest read-only construction judgment | Forbidden | construction, incomparability, containment, or obstruction |',
    '| `$actuating review-closeout` | falsify, realize successors, Ship, converge | Explicitly authorized | `complete` |'
  ]) assert(routes.includes(row), 'lost route: ' + row);
  for (const boundary of [
    'An unqualified review, inspect, audit, classify, or analyze request selects `analyze`',
    'It may acquire evidence about an existing candidate but cannot mutate, publish, grant closure credit, or claim completion',
    'Mutation requires explicit implement, fix, resolve, address, or closeout intent',
    'For analysis, `corpus_write_authorized: false` forbids new semantic captures',
    'prepare or restore it only when its typed result calls for it',
    'Explicit file or custody-maintenance prohibitions still govern',
    'It dispatches no review and requires no review receipt, counterexample, or initial falsification wave',
    'Implicit selection makes this skill available; it does not authorize mutation, publication, or a broader route',
    'A local fix stays local unless publication is authorized',
    'Mentioning this skill as the subject of a question is not a bare invocation',
    'Explicit bare invocation retains the end-to-end route above',
    'Review executor or scheduling selection alone neither dispatches review for `implement` nor enlarges `analyze` authority'
  ]) assert(routes.includes(boundary), 'lost authority boundary: ' + boundary);
  assert(entry.includes('corpus_write_authorized: false'));
  for (const path of ['construction.md', 'counterexamples.md', 'architecture.md',
    'verification.md', 'recurrence.md', 'review-closeout.md', 'references/closure.md'])
    assert(entry.includes('](' + path + ')'), 'unrouted guide: ' + path);
  assert(normalized(entry).includes('Do not load every guide at entry'));
  assert(section(review, 'Review epoch').includes('../review-closeout.md#review-epoch-immutability-and-evidence-acquisition'));
  assert(section(review, 'Source-derived coverage and preservation').includes('not as another mandatory review pass'));
  assert(section(review, 'Scheduling').includes('`parallel-reviews` is the default'));
  assert(metadata.includes('allow_implicit_invocation: true'));
  const prompt = JSON.parse(metadata.split('  default_prompt: ')[1].trim());
  assert.equal(prompt, 'Use $actuating for the requested task. Follow the selected route and completion boundary in SKILL.md.');
}

check(sources);
const mutations = [
  ['sole reporter admits a finding', '../consilium/SKILL.md', '| 3 | 3 | 2 |', '| 3 | 3 | 1 |'],
  ['early majority skips the second peer', '../consilium/SKILL.md', '| 3 | 3 | 2 |', '| 3 | 2 | 2 |'],
  ['two-seat split admits a finding', '../consilium/SKILL.md', '| 2 | 2 | 2 |', '| 2 | 2 | 1 |'],
  ['one blocker escalates a confirmed advisory', '../consilium/SKILL.md', 'only when a majority also supports that severity', 'when any reviewer raises that severity'],
  ['two sessions from one family can close', '../consilium/SKILL.md', 'len(active_families) >= 2', 'len(active_families) >= 1'],
  ['requires a third family for a two-seat panel', '../consilium/SKILL.md', 'len(active_families) >= 2', 'len(active_families) >= 3'],
  ['panel bypasses shared quorum', '../consilium/SKILL.md', 'Enter it only with [cross-family quorum]', 'Ignore [cross-family quorum]'],
  ['returning seat skips family eligibility', '../consilium/SKILL.md', 'same family-uniqueness check', 'old seat count'],
  ['fallback shares a voting family', '../consilium/SKILL.md', 'Verify its **model family uniqueness**', 'Skip its **model family uniqueness**'],
  ['decide before the round drains', '../consilium/SKILL.md', 'Complete the admitted round', 'Interrupt the admitted round'],
  ['writer finding reviewed on the predecessor', '../consilium/SKILL.md', 'or `C+1` for a', 'or `C` for a'],
  ['writer finding reviewed before commit', '../consilium/SKILL.md', 'Discard or repair unassigned edits', 'Inspect and fold the report, then discard or repair unassigned edits'],
  ['discarded finding admitted on restored head', '../consilium/SKILL.md', 'to discarded edits stays with its original evidence', 'to discarded edits is admitted on the restored head'],
  ['blank report swallows an edit-only denial', '../consilium/references/transports.md', '| Other exit 0 with a missing', '| Exit 0 with a missing'],
  ['edit-only denial halts despite eligible peer', '../consilium/references/transports.md', '| Edit-only permission hold | Apply [writer assignments](../SKILL.md#writer-assignments)', '| Edit-only permission hold | HALTED (blocked)'],
  ['validation retry may rotate', '../consilium/SKILL.md', 'the shared commit path stops as `HALTED (validation-failed)`', 'select another eligible writer'],
  ['every commit enters review', '../consilium/SKILL.md', 'Re-enter the table after either a commit or a no-change return.', 'Start review immediately after every commit.'],
  ['rebut a missing vote', '../consilium/SKILL.md', '| missing current-key review | Collect missing reviews |', '| missing current-key review | Rebut |'],
  ['same-model replacement inherits primary credit', '../consilium/SKILL.md', 'alternative, transport, family', 'family'],
  ['each session spends a new rebuttal', '../consilium/SKILL.md', 'transport, family, model, effort)', 'transport, family, model, effort, session)'],
  ['a held assignment can be dispatched', '../consilium/SKILL.md', '| some | none | edit access held |', '| some | none | eligible writer |'],
  ['a transport hold impersonates a decline', '../consilium/SKILL.md', '| edit access held | any | HALTED (blocked) |', '| edit access held | any | STOPPED (oscillation / policy-split) |'],
  ['writer report requires approval', '../consilium/SKILL.md', 'No review verdict is required or credited.', 'Require a review verdict from the writer.'],
  ['transport implicitly requires a vote', '../consilium/references/transports.md', 'unusable assignment result', 'unusable verdict'],
  ['shared scheduling overrides a panel action', '../consilium/SKILL.md', 'action authorized by the bound', 'standalone action authorized by the bound'],
  ['panel bypasses inspection recovery', '../consilium/SKILL.md', '[shared inspection recovery](#shared-loop-rules)', 'informal inspection'],
  ['panel ignores Actuating recovery', '../consilium/SKILL.md', '[observation recovery]', '[optional recovery]'],
  ['parent substitutes for the independent reader', '../consilium/SKILL.md', 'give that same seat a read-only follow-up', 'give the parent a read-only follow-up'],
  ['session identity substitutes for retained observations', '../consilium/SKILL.md', 'the reviewer can still see the relevant earlier observations', 'the session identifier matches'],
  ['pool partial reviews', '../consilium/SKILL.md', 'the deciding reviewer inspected the omitted change together', 'the combined transcripts show the omitted change'],
  ['serial panel loses rebuttal', '../consilium/SKILL.md', 'Under either schedule, each objecting seat', 'Only under parallel scheduling, each objecting seat'],
  ['Ship credits the final reply in isolation', '../ship/existing-publication.md', 'each CLI session or', 'only the final CLI session or'],
  ['unanimous approvals bypass an admitted repair', '../consilium/SKILL.md', '| yes | eligible writer | any | Assign repair |', '| yes | eligible writer | all approved | CONVERGED |'],
  ['lost rebutting objector bypasses an admitted repair', '../consilium/SKILL.md', '| no | any | unresolved after rebuttal |', '| any | any | unresolved after rebuttal |'],
  ['a new finding exhausts its reporter', '../consilium/SKILL.md', 'only for a liability in that assignment', 'also for an unassigned liability'],
  ['native standard requires custom bytes', '../ship/existing-publication.md', 'observation reference in the pre-dispatch context', 'observation reference in the custom prompt'],
  ['different model sessions use different adoption contexts', 'review-closeout.md', 'SHA-256 of those common bytes', 'SHA-256 of the model-specific request'],
  ['an old verdict prevents rebinding', '../consilium/SKILL.md', 'One review verdict per seat per verdict key.', 'One review verdict per seat per commit.'],
  ['a new rebuttal finding is skipped', '../consilium/SKILL.md', 'Fold its full reply', 'Ignore its new evidence'],
  ['serial uses combined edit passes', '../consilium/SKILL.md', '(#mode-1-parallel-default) under either', '(#mode-1-parallel-default) only under the parallel'],
  ['new finding allows immediate edits', '../consilium/SKILL.md', 'Review assignments are read-only.', 'Review assignments permit edits.'],
  ['writer finding spends the author review', '../consilium/SKILL.md', 'consumes no review verdict', 'counts as its review verdict'],
  ['author starts approved', '../consilium/SKILL.md', 'each head with no approvals.', 'each head with author approval.'],
  ['host seat inherits orchestration', '../consilium/SKILL.md', 'no-history seat context', 'existing parent context'],
  ['adoption requires a particular model', '../ship/existing-publication.md', 'each approving seat of the active quorum', 'the native Codex seat'],
  ['Consilium is selected implicitly', 'SKILL.md', 'Without that selection a new closeout uses the standard review policy', 'Without that selection a new closeout uses Consilium'],
  ['explicit Consilium selection is unreachable', 'SKILL.md', '$actuating review-closeout with consilium', '$actuating review-closeout with something else'],
  ['Consilium closeout drops review mode', 'review-closeout.md', '(../consilium/references/review-mode.md)', '(../consilium/SKILL.md)'],
  ['Consilium closeout reverts to Actuating rubric', 'review-closeout.md', '(../consilium/references/review-rubric.md)', '(references/upstream/codex-review-rubric.md)'],
  ['Consilium kickoff drops default rubric', '../consilium/SKILL.md', '(references/review-rubric.md)', '(references/missing-rubric.md)'],
  ['Consilium review mode drops caller override', '../consilium/references/review-mode.md', 'a caller may replace the default rubric with custom\n  review guidance', 'callers cannot replace the default rubric'],
  ['initial decision route lost', 'SKILL.md', 'Initial work enters the [construction decision](construction.md#construction-decision)', 'Initial work enters the [construction decision](construction.md#missing)'],
  ['closed-epoch decision route lost', 'review-closeout.md', 'After closing an invalidated epoch, return through the\n[construction decision](construction.md#construction-decision)', 'After closing an invalidated epoch, return through the\n[construction decision](construction.md#missing)'],
  ['screen decision route lost', 'review-closeout.md', 'invalidates the candidate and returns through the\n[construction decision](construction.md#construction-decision)', 'invalidates the candidate and returns through the\n[construction decision](construction.md#missing)'],
  ['counterexample decision route lost', 'counterexamples.md', 'Return through the [construction decision](construction.md#construction-decision)', 'Return through the [construction decision](construction.md#missing)'],
  ['universal witness link lost', 'construction.md', '#universal-witness-contract)', '#missing-witness)'],
  ['correspondence link lost', 'construction.md', '#claim-directed-correspondence)', '#missing-correspondence)'],
  ['premise link lost', 'recurrence.md', '#premise-guided-investigation)', '#missing-investigation)'],
  ['canonical method missing', '../universalist/references/claim-appropriate-proof.md', '## Premise-guided investigation\n', '## Missing method\n'],
  ['mandatory investigation introduced', '../universalist/references/claim-appropriate-proof.md', 'without manufacturing doubt', 'with mandatory investigation'],
  ['shared baseline removed', 'tests/construction-comparison.md', 'Both arms retain the same Universalist methods', 'Only the candidate receives the Universalist methods'],
  ['incomplete runs discarded', 'tests/construction-comparison.md', 'all attempts retained in the denominators', 'only successful attempts retained in the denominators'],
  ['lost verification', 'construction.md', 'Every required check must finish', 'An optional check may finish'],
  ['lost required-valid behavior', 'construction.md', 'required-valid behavior and observations preserved', 'optional valid behavior'],
  ['broken owner link', 'SKILL.md', '(construction.md#proof-acceptance)', '(construction.md#missing)'],
  ['simulation unrouted', 'SKILL.md', '(construction.md#simulation-first-correctness)', '(construction.md#missing)'],
  ['construction rules unrouted', 'SKILL.md', '(construction.md#construction-rules)', '(construction.md#missing)'],
  ['screen unrouted', 'SKILL.md', '(review-closeout.md#pre-epoch-screen)', '(review-closeout.md#missing)'],
  ['re-injection unrouted', 'SKILL.md', '(counterexamples.md#re-inject-confirmed-defects)', '(counterexamples.md#missing)'],
  ['screen credited', 'review-closeout.md', 'The screen awards no review credit', 'The screen awards review credit'],
  ['lost read-only boundary', 'SKILL.md', 'It may acquire evidence', 'It may mutate evidence'],
  ['implicit publication', 'SKILL.md', 'it does not authorize mutation', 'it authorizes mutation'],
  ['local route widened', 'SKILL.md', 'local `complete`', 'published `complete`'],
  ['corpus capture authorized', 'SKILL.md', 'corpus_write_authorized: false', 'corpus_write_authorized: true'],
  ['implicit discovery disabled', 'agents/openai.yaml', 'allow_implicit_invocation: true', 'allow_implicit_invocation: false'],
  ['review count weakened', 'references/review-contract.json', '"required_consecutive_clean_attempts": 5', '"required_consecutive_clean_attempts": 4'],
  ['antigravity host default changed', 'references/review-contract.json', '"antigravity": "subagents"', '"antigravity": "codex"'],
  ['freeze removed', 'review-closeout.md', 'forbid successor mutation', 'allow successor mutation'],
  ['supersession without invalidation', 'review-closeout.md', 'When an accepted current material entailed finding', 'When any suspicion'],
  ['adjacent assent drops required work', 'review-closeout.md', 'leaves the inventory intact', 'releases queued work'],
  ['custody prohibition ignored', 'SKILL.md', 'custody-maintenance prohibitions still govern', 'custody-maintenance prohibitions can be ignored'],
  ['refutation becomes clean', 'references/review-contract.md', 'resets the streak to zero even if every finding', 'counts as clean when every finding'],
  ['supersession skips drain', 'review-closeout.md', 'every already-started attempt is observed terminal', 'every queued request is renamed'],
  ['supersession transfers credit', 'review-closeout.md', 'Transfer no clean credit', 'Transfer old-head clean credit'],
  ['credit weakened', 'references/review-contract.md', 'including for historical receipts; do not infer adequacy', 'including for historical receipts; infer adequacy'],
  ['terminal proof weakened', 'references/closure.md', 'every required check finished successfully', 'some required checks finished successfully']
];
for (const [name, path, before, after] of mutations) {
  assert(sources[path].includes(before), 'inactive mutation: ' + name);
  const changed = {...sources, [path]: sources[path].replace(before, after)};
  assert.throws(() => check(changed), assert.AssertionError, 'undetected mutation: ' + name);
}
console.log('actuating: instruction routing, preserved contracts, and ' + mutations.length + ' mutation controls passed; model behavior not evaluated');
