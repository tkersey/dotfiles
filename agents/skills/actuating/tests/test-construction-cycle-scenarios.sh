#!/bin/sh
set -eu
skill_root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
node --input-type=module - "$skill_root" <<'JS'
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const root = process.argv[2];
const read = rel => JSON.parse(readFileSync(`${root}/${rel}`, 'utf8'));
const policy = read('references/review-contract.json');
const fixture = read('tests/fixtures/construction-cycle-scenarios.json');

assert.equal(fixture.schema, 'actuating-adaptive-funnel-scenarios/v1');
assert.equal(new Set(fixture.scenarios.map(s => s.id)).size, fixture.scenarios.length);

const auxLenses = policy.required_lenses.filter(l => l.role === 'auxiliary');
const lensByName = new Map(policy.required_lenses.map(l => [l.name, l]));
const fileLenses = policy.focused_file_reviews.lenses.map(name => {
  const lens = lensByName.get(name);
  assert(lens, `unknown focused file lens: ${name}`);
  return lens;
});
const requiredCleans = policy.standard_convergence.required_consecutive_clean_attempts;
const semantic = r => ['clean', 'findings'].includes(r.verdict);
const credited = r => semantic(r) && r.credit_disposition === 'credit';
const materialEntailed = r =>
  Boolean(r.findings?.some(f => f.authority === 'entailed' && f.applicability === 'current'));

function canOmitFile(epoch, file, filters) {
  if (epoch <= 1) return false;
  const entry = filters.find(f => f.head_path === (file.head_path ?? file.base_path));
  if (!entry) return false;
  return entry.prior_adequate === true &&
    entry.behavior_stable === true &&
    entry.dependencies_stable === true &&
    entry.material_risk === false;
}

function observe(input) {
  assert(input.focused_files.length <= policy.focused_file_reviews.maximum_files, 'too many focused files');
  const stage2Slots = new Map();
  for (const lens of auxLenses) {
    stage2Slots.set(`changeset:${lens.name}`, {scope: 'changeset', lens: lens.name, role: 'auxiliary', focus: null});
  }
  input.focused_files.forEach((focus, idx) => {
    if (canOmitFile(input.epoch, focus, input.stability_filter ?? [])) return;
    for (const lens of fileLenses) {
      stage2Slots.set(`file:${idx}:${lens.name}`, {scope: 'file', lens: lens.name, role: lens.role, focus});
    }
  });

  const stage1 = input.receipts.filter(r => r.stage === 'stage1');
  const stage2 = input.receipts.filter(r => r.stage === 'stage2');
  const stage3 = input.receipts.filter(r => r.stage === 'stage3');
  assert(stage1.length <= 1, 'at most one Stage 1 standard per epoch');

  const s1 = stage1[0] ?? null;
  const stage1Invalidated = Boolean(s1 && materialEntailed(s1));
  const stage1Passed = Boolean(s1 && credited(s1) && s1.complete_patch_observed === true && !stage1Invalidated);
  if (stage2.length > 0) assert(stage1Passed, 'Stage 2 cannot run before Stage 1 passes with credit');

  const seenSlots = new Map();
  for (const r of stage2) {
    assert(stage2Slots.has(r.slot), `unexpected Stage 2 slot: ${r.slot}`);
    seenSlots.set(r.slot, r);
  }

  const stage2Complete = [...stage2Slots.keys()].every(slot => semantic(seenSlots.get(slot) ?? {}));
  const stage2AllCredited = [...stage2Slots.keys()].every(slot => credited(seenSlots.get(slot) ?? {}));
  const stage2Invalidated = stage2.some(materialEntailed);
  if (stage3.length > 0) {
    assert(stage1Passed && stage2AllCredited && !stage2Invalidated, 'Stage 3 requires credited clean Stage 1 and Stage 2');
  }

  const stage3Invalidated = stage3.some(materialEntailed);
  const invalidated = stage1Invalidated || stage2Invalidated || stage3Invalidated;
  const folded = input.receipts.every(r => input.folded.includes(r.id));
  const sourcesFolded = input.sources.every(s => s.status !== 'unfolded');
  const completionSources = input.sources.every(s => !s.required || ['folded', 'non-current'].includes(s.status));

  let cleanStandards = 0;
  if (!invalidated) {
    for (const r of [...stage1, ...stage3]) {
      if (r.scope === 'changeset' && r.lens === 'standard' && credited(r) && !materialEntailed(r)) {
        cleanStandards++;
      }
    }
  }

  const missing = [...stage2Slots.keys()].filter(slot => !semantic(seenSlots.get(slot) ?? {}));
  const quiescent = !input.attempts || input.attempts.every(a => a.state === 'terminal');
  const superseded = input.supersede === true && stage2Invalidated && quiescent &&
    stage2.some(r => !semantic(r) && r.execution_failure === 'capacity') &&
    Array.isArray(input.incomplete_slots) &&
    input.incomplete_slots.length === missing.length &&
    missing.every(slot => input.incomplete_slots.includes(slot)) &&
    folded && sourcesFolded;

  const converged = stage1Passed && stage2AllCredited && !invalidated && folded && sourcesFolded &&
    quiescent && cleanStandards >= requiredCleans;
  const cutClosed = invalidated && folded && sourcesFolded &&
    (stage1Invalidated || stage3Invalidated || (stage2Complete && quiescent) || superseded);
  const epochOpen = input.receipts.length > 0 && !(converged || cutClosed);
  const mutating = ['implement', 'review-closeout', 'bare'].includes(input.route);
  const proofCurrent = input.proof?.head === input.head && input.proof?.status === 'passed';

  return {
    epoch_open: epochOpen,
    mutable: mutating && !epochOpen && sourcesFolded,
    complete: ['review-closeout', 'bare'].includes(input.route) && converged && proofCurrent && completionSources,
    wide_wave_unlocked: stage1Passed,
    clean_standards: cleanStandards,
  };
}

for (const scenario of fixture.scenarios) {
  const actual = observe({...fixture.defaults, ...scenario.input});
  assert.deepEqual(actual, scenario.expect, scenario.id);
}

// Negative control: Stage 2 before Stage 1 passes must throw
assert.throws(() => observe({
  ...fixture.defaults,
  receipts: [
    {id: 'std-1', head: 'h1', stage: 'stage1', scope: 'changeset', lens: 'standard', role: 'standard',
     verdict: 'findings', credit_disposition: 'credit', complete_patch_observed: true,
     findings: [{id: 'f1', authority: 'entailed', applicability: 'current'}]},
    {id: 'aux-footgun', head: 'h1', stage: 'stage2', slot: 'changeset:footgun-finder', scope: 'changeset',
     lens: 'footgun-finder', role: 'auxiliary', verdict: 'clean', credit_disposition: 'credit', findings: []},
  ],
  folded: ['std-1', 'aux-footgun'],
}), /Stage 2 cannot run before Stage 1 passes/);

console.log(`actuating: ${fixture.scenarios.length} Adaptive Funnel cycle scenarios and fast-gate guard passed`);
JS
