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
    if (dest.startsWith(root + '/') && existsSync(dest) && statSync(dest).isFile()) {
      targets.push(dest);
    }
  }
  return targets;
}

const skillMd = read('SKILL.md');
const skillLines = skillMd.split(/\r?\n/).length;
assert(skillLines <= 170, `SKILL.md too long (${skillLines} lines; ceiling 170)`);
assert(readBytes('SKILL.md').length < 9500, `SKILL.md exceeds 9.5 KB (${readBytes('SKILL.md').length} bytes)`);
assert(skillMd.includes('<a id="check-duties"></a>'), 'SKILL.md missing #check-duties anchor');
assert(skillMd.includes('## Actuating composition'), 'SKILL.md missing Actuating composition section');
assert(read('agents/openai.yaml').includes('allow_implicit_invocation: true'), 'openai.yaml must allow implicit invocation');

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

const allPackageMd = [
  ...walkFiles(resolve(root, 'references')),
  ...walkFiles(resolve(root, 'evals')),
].filter(p => extname(p) === '.md');
const unreachable = allPackageMd.filter(p => !visited.has(p)).map(p => relative(root, p));
assert.deepEqual(unreachable, [], `Unreachable reduce markdown files from SKILL.md: ${unreachable.join(', ')}`);

for (const retired of [
  'references/reduction-certificate.md',
  'references/eval-prompts.md',
  'references/rubric.md',
  'references/abstraction-altitude.md',
  'references/output-templates.md',
  'scripts/reduce-scan.sh',
]) {
  assert(!existsSync(resolve(root, retired)), `retired surface still present: ${retired}`);
}

const actuatingArch = readFileSync(resolve(repoRoot, 'agents/skills/actuating/architecture.md'), 'utf8');
const actuatingConst = readFileSync(resolve(repoRoot, 'agents/skills/actuating/construction.md'), 'utf8');
const elencticConst = readFileSync(resolve(repoRoot, 'agents/skills/elenctic/references/construction.md'), 'utf8');
assert(actuatingArch.includes('../reduce/SKILL.md#actuating-composition'));
assert(actuatingConst.includes('../reduce/SKILL.md#check-duties'));
assert(elencticConst.includes('Reduce'));
assert(existsSync(resolve(repoRoot, 'agents/skills/universalist/references/system-dynamics.md')));

console.log(
  `reduce: ${allPackageMd.length}/${allPackageMd.length} package docs 100% reachable, Actuating/Elenctic seam anchors verified, retired surfaces absent`
);
