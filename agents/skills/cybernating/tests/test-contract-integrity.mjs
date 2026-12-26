#!/usr/bin/env node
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
    if (existsSync(dest) && statSync(dest).isFile()) {
      targets.push(dest);
    }
  }
  return targets;
}

const skillMd = read('SKILL.md');
const skillLines = skillMd.split(/\r?\n/).length;
assert(skillLines <= 120, `SKILL.md too long (${skillLines} lines; ceiling 120)`);
assert(readBytes('SKILL.md').length < 7000, `SKILL.md exceeds 7 KB (${readBytes('SKILL.md').length} bytes)`);
assert(readBytes('references/evaluation.md').length < 13000, 'evaluation.md should stay lean (core comparison only)');
assert(readBytes('references/source-investigation.md').length < 9000, 'source-investigation.md should stay lean');
assert(read('agents/openai.yaml').includes('allow_implicit_invocation: true'));

const skillEntry = resolve(root, 'SKILL.md');
const visited = new Set([skillEntry]);
const queue = [skillEntry];
while (queue.length > 0) {
  const cur = queue.shift();
  if (extname(cur) !== '.md' || !cur.startsWith(root + '/')) continue;
  for (const next of extractRelativeMdLinks(cur)) {
    if (next.startsWith(root + '/') && !visited.has(next)) {
      visited.add(next);
      queue.push(next);
    }
  }
}

const refMd = walkFiles(resolve(root, 'references')).filter(p => extname(p) === '.md');
const evalMd = walkFiles(resolve(root, 'evals')).filter(p => extname(p) === '.md');
const allPackageMd = [...refMd, ...evalMd];
const unreachable = allPackageMd.filter(p => !visited.has(p)).map(p => relative(root, p));
assert.deepEqual(unreachable, [], `Unreachable cybernating markdown files from SKILL.md: ${unreachable.join(', ')}`);

const evalRoot = resolve(root, 'evals') + '/';
for (const refFile of refMd) {
  const leaked = extractRelativeMdLinks(refFile).filter(dest => dest.startsWith(evalRoot));
  assert.deepEqual(leaked, [], `Evaluator-key containment breach in ${relative(root, refFile)}: ${leaked.join(', ')}`);
}

for (const retired of [
  'references/workflow-probes.md',
  'tests/codec-handoff-fixture.mjs',
  'tests/test-codec-handoff-fixture.mjs',
]) {
  assert(!existsSync(resolve(root, retired)), `retired surface still present: ${retired}`);
}
for (const repoRetired of [
  'agents/skills/assay',
  'agents/skills/kanon',
  'agents/skills/tune/references/agent-performance.md',
  'agents/skills/tune/references/review-economy.md',
]) {
  assert(!existsSync(resolve(repoRoot, repoRetired)), `retired repo surface still present: ${repoRetired}`);
}

const tuneSkill = readFileSync(resolve(repoRoot, 'agents/skills/tune/SKILL.md'), 'utf8');
const tunePerf = readFileSync(resolve(repoRoot, 'agents/skills/tune/performance.md'), 'utf8');
const tuneOpt = readFileSync(resolve(repoRoot, 'agents/skills/tune/references/optimization-techniques.md'), 'utf8');
assert(tuneSkill.includes('../cybernating/references/review-economy.md'));
assert(tunePerf.includes('../cybernating/references/evaluation.md'));
assert(tuneOpt.includes('../../cybernating/references/context-and-caching.md#cache-aware-experiments'));
assert(!readFileSync(resolve(repoRoot, 'codex/config.toml'), 'utf8').includes('$cybernating'));

console.log(
  `cybernating: ${allPackageMd.length}/${allPackageMd.length} package docs 100% reachable, zero eval-key leaks, Tune seam unified, retired surfaces absent`
);
