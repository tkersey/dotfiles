#!/usr/bin/env node
// Structural, reachability, and machine-contract verification for Universalist.
// Enforces 100% Markdown reachability of references/ from SKILL.md, SKDC-v1
// integrity (including NEG-000004 no-generic-alias guard), cross-skill consumer
// anchors, and permanent retirement of legacy bloat surfaces.
// Intentionally does NOT SHA-lock prose.
import assert from 'node:assert/strict';
import {existsSync, readdirSync, readFileSync, statSync} from 'node:fs';
import {dirname, extname, relative, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repoRoot = resolve(root, '../../..');
const read = rel => readFileSync(resolve(root, rel), 'utf8');
const readBytes = rel => readFileSync(resolve(root, rel));

function walkFiles(dir) {
  const out = [];
  for (const entry of readdirSync(dir, {withFileTypes: true})) {
    const full = resolve(dir, entry.name);
    if (entry.isDirectory()) out.push(...walkFiles(full));
    else if (entry.isFile()) out.push(full);
  }
  return out.sort();
}

function stripFences(text) {
  const out = [];
  let fence = null;
  for (const line of text.split(/\r?\n/)) {
    const m = line.match(/^\s*(`{3,}|~{3,})(.*)$/);
    if (m) {
      const [, tok, rest] = m;
      if (fence === null && !(tok[0] === '`' && rest.includes('`'))) {
        fence = [tok[0], tok.length];
        continue;
      }
      if (fence !== null && tok[0] === fence[0] && tok.length >= fence[1] && rest.trim() === '') {
        fence = null;
        continue;
      }
    }
    if (fence === null) out.push(line);
  }
  return out.join('\n');
}

function extractRelativeMdLinks(filePath) {
  const clean = stripFences(readFileSync(filePath, 'utf8'));
  const re = /(?<!!)\[(?:[^\[\]]|\[[^\[\]]*\])*?\]\(([^)\s]+)(?:\s+["'][^"']*["'])?\)/gs;
  const targets = [];
  for (const m of clean.matchAll(re)) {
    const raw = m[1].trim();
    if (/^(https?:|mailto:|file:|#)/.test(raw)) continue;
    const [relTarget] = raw.split('#');
    if (!relTarget) continue;
    const dest = resolve(dirname(filePath), relTarget);
    if (dest.startsWith(root + '/') && existsSync(dest) && statSync(dest).isFile()) {
      targets.push(dest);
    }
  }
  return targets;
}

// 1. Entrypoint conciseness and metadata hygiene
const skillMd = read('SKILL.md');
const skillLines = skillMd.split(/\r?\n/).length;
assert(skillLines <= 180, `SKILL.md too long (${skillLines} lines; ceiling 180)`);
assert(readBytes('SKILL.md').length < 9500, `SKILL.md exceeds 9.5 KB (${readBytes('SKILL.md').length} bytes)`);
assert(skillMd.includes('## Evidence and obstruction'), 'SKILL.md missing #evidence-and-obstruction heading');
assert(read('agents/openai.yaml').includes('allow_implicit_invocation: true'), 'openai.yaml must allow implicit invocation');

// 2. 100% Markdown reachability of every .md under references/ from SKILL.md
const skillEntry = resolve(root, 'SKILL.md');
const visited = new Set([skillEntry]);
const queue = [skillEntry];
while (queue.length > 0) {
  const cur = queue.shift();
  if (extname(cur) !== '.md') continue;
  for (const next of extractRelativeMdLinks(cur)) {
    if (!visited.has(next)) {
      visited.add(next);
      queue.push(next);
    }
  }
}
const allRefMd = walkFiles(resolve(root, 'references')).filter(p => extname(p) === '.md');
const unreachable = allRefMd.filter(p => !visited.has(p)).map(p => relative(root, p));
assert.deepEqual(unreachable, [], `Unreachable reference markdown files from SKILL.md: ${unreachable.join(', ')}`);

// 3. SKDC-v1 decision-contract structural integrity & NEG-000004 guard
const dc = JSON.parse(read('references/decision-contract.json')).skill_decision_contract;
assert.equal(dc.contract_version, 'SKDC-v1');
assert.equal(dc.skill.name, 'universalist');
assert.equal(dc.instrumentation.decision_receipt, 'not-needed');
const triggerIds = new Set(dc.triggers.map(t => t.trigger_id));
const routeIds = new Set(dc.routes.map(r => r.route_id));
const clauseIds = new Set(dc.clauses.map(c => c.clause_id));
assert.equal(triggerIds.size, dc.triggers.length, 'duplicate trigger_id');
assert.equal(routeIds.size, dc.routes.length, 'duplicate route_id');
assert.equal(clauseIds.size, dc.clauses.length, 'duplicate clause_id');
assert(!triggerIds.has('UNI-DURABLE'), 'retired UNI-DURABLE trigger must stay removed');
assert(!clauseIds.has('UNI-ROOT-001'), 'retired UNI-ROOT-001 clause must stay removed');
for (const route of dc.routes) {
  assert.deepEqual(route.aliases, [], `${route.route_id}: generic route aliases forbidden (NEG-000004)`);
}
let totalSignals = 0;
for (const clause of dc.clauses) {
  for (const ref of clause.trigger_refs) assert(triggerIds.has(ref), `${clause.clause_id}: unknown trigger ${ref}`);
  for (const r of [...clause.expected_routes, ...clause.prohibited_routes]) {
    assert(routeIds.has(r), `${clause.clause_id}: unknown route ${r}`);
  }
  totalSignals += clause.required_artifacts.length + clause.success_signals.length + clause.failure_signals.length;
}
assert(totalSignals <= 80, `decision-contract.json signal bloat (${totalSignals} items; ceiling 80)`);

// 4. Retired bloat/fossil surfaces stay deleted
for (const retired of [
  'README.md',
  'package.json',
  'advanced-mechanics.md',
  'reclassification.md',
  'architectonic-composition.md',
  'definitions',
  'templates',
  'examples',
  'references/universal-constructions',
  'references/universal-construction-registry.yaml',
  'references/workflow',
  'references/routing-evaluation-cases.json',
  'references/representation-evaluation-cases.json',
  'references/efficacy-evaluation.md',
  'references/mechanics/kan-skill-reference.md',
  'references/mechanics/comonads-as-spaces.md',
]) {
  assert(!existsSync(resolve(root, retired)), `retired surface still present: ${retired}`);
}
const staleCodexAgents = readdirSync(resolve(repoRoot, 'codex/agents')).filter(f => f.startsWith('universalist-'));
assert.deepEqual(staleCodexAgents, [], `stale Codex universalist agents still present: ${staleCodexAgents.join(', ')}`);

// 5. Protected cross-skill consumer targets exist
for (const target of [
  'agents/skills/architectonic/universalist-composition.md',
  'agents/skills/universalist/references/claim-appropriate-proof.md',
  'agents/skills/universalist/references/domain-algebra/property-test-derivation.md',
  'agents/skills/universalist/references/resource-sensitive-effects.md',
  'agents/skills/universalist/references/syntax-semantics-pivot.md',
  'agents/skills/universalist/references/system-dynamics.md',
  'agents/skills/universalist/evals/discovery-probes.md',
]) {
  assert(existsSync(resolve(repoRoot, target)), `missing protected consumer target: ${target}`);
}

console.log(
  `universalist: ${allRefMd.length}/${allRefMd.length} references 100% reachable, SKDC-v1 (${totalSignals} items, receipt=not-needed), NEG-000004 clean, retired surfaces absent`
);
