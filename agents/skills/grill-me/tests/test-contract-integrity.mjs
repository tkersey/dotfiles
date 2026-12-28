#!/usr/bin/env node
import assert from 'node:assert/strict';
import {existsSync, readdirSync, readFileSync, statSync} from 'node:fs';
import {dirname, extname, relative, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const skillsRoot = resolve(root, '..');
const aliasRoot = resolve(skillsRoot, 'grill');
const read = (base, rel) => readFileSync(resolve(base, rel), 'utf8');
const readBytes = (base, rel) => readFileSync(resolve(base, rel));

function walkFiles(dir) {
  if (!existsSync(dir)) return [];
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

function extractDescription(skillMd) {
  const match = skillMd.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  assert(match, 'SKILL.md missing YAML frontmatter');
  const fm = match[1];
  const block = fm.match(/^description:\s*>-\r?\n((?:  .*\r?\n?)+)/m);
  assert(block, 'SKILL.md description must use folded block scalar (>-)');
  return block[1]
    .split(/\r?\n/)
    .map(l => l.trim())
    .filter(Boolean)
    .join(' ');
}

const skillMd = read(root, 'SKILL.md');
const skillLines = skillMd.trimEnd().split(/\r?\n/).length;
assert(skillLines <= 195, `grill-me/SKILL.md too long (${skillLines} lines; ceiling 195)`);
assert(readBytes(root, 'SKILL.md').length < 11000, `grill-me/SKILL.md exceeds 11 KB (${readBytes(root, 'SKILL.md').length} bytes)`);

const desc = extractDescription(skillMd);
assert(desc.length <= 1024, `grill-me description exceeds 1024 chars (${desc.length})`);
const opening200 = desc.slice(0, 200).toLowerCase();
assert(opening200.includes('research first'), 'grill-me description must front-load research-first within 200 chars');
assert(opening200.includes('skip when a safe reversible default suffices'), 'grill-me description must front-load skip boundary within 200 chars');
const descLower = desc.toLowerCase();
assert(descLower.includes('supersedes any generic host /grill-me prompt'), 'grill-me description must state host /grill-me precedence for Antigravity progressive disclosure');
assert(descLower.includes('discussing or editing the skill does not invoke it'), 'grill-me description must state non-execution on discussion/edits');
assert(descLower.includes('design-clarification'), 'grill-me description must keep observable design-clarification trigger cue');

// Ensure Working state preserves distinct states for unasked, withheld, uncertain delivery, and external owners.
for (const token of ['withheld', 'uncertain', 'external', 'reopening_condition']) {
  assert(skillMd.includes(token), `grill-me/SKILL.md missing required working-state distinction: ${token}`);
}

// Ensure openai.yaml alignment and no contradictory unconditional stop.
const openaiYaml = read(root, 'agents/openai.yaml');
assert(openaiYaml.includes('allow_implicit_invocation: true'), 'grill-me openai.yaml must allow implicit invocation');
assert(!openaiYaml.includes('without planning or implementation'), 'grill-me openai.yaml must not contradict authorized continuation');

// Ensure retired surfaces and deleted-skill fossils stay absent.
assert(!existsSync(resolve(root, 'references/probe-catalog.md')), 'retired references/probe-catalog.md still present');
for (const fossil of ['plan_allowed', 'lane matrix', 'readiness receipt', 'decision packet']) {
  for (const rel of ['SKILL.md', 'references/question-interface.md']) {
    assert(!read(root, rel).toLowerCase().includes(fossil.toLowerCase()), `deleted-skill fossil ${JSON.stringify(fossil)} found in ${rel}`);
  }
}

// Verify cross-harness coverage in references/question-interface.md.
const qi = read(root, 'references/question-interface.md');
for (const token of [
  'request_user_input_async',
  'request_user_input',
  'AskUserQuestion',
  'ask_question',
  '(Recommended) ',
  'No dual-channel double-asking',
  '## Ambiguous delivery',
  'withheld',
]) {
  assert(qi.includes(token), `references/question-interface.md missing cross-harness contract token: ${token}`);
}

// Verify 100% Markdown reachability from SKILL.md and zero eval leaks from references/.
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

const allPackageMd = [
  ...walkFiles(resolve(root, 'references')),
  ...walkFiles(resolve(root, 'evals')),
].filter(p => extname(p) === '.md');
const unreachable = allPackageMd.filter(p => !visited.has(p)).map(p => relative(root, p));
assert.deepEqual(unreachable, [], `Unreachable grill-me markdown files: ${unreachable.join(', ')}`);

const evalRoot = resolve(root, 'evals') + '/';
for (const refFile of walkFiles(resolve(root, 'references')).filter(p => extname(p) === '.md')) {
  const leaks = extractRelativeMdLinks(refFile).filter(t => t.startsWith(evalRoot));
  assert.deepEqual(leaks, [], `Evaluator leak from ${relative(root, refFile)}: ${leaks.join(', ')}`);
}

// Verify Antigravity host alias (`grill`) integrity.
assert(existsSync(resolve(aliasRoot, 'SKILL.md')), 'missing grill host alias SKILL.md');
assert(existsSync(resolve(aliasRoot, 'agents/openai.yaml')), 'missing grill host alias agents/openai.yaml');
const aliasMd = read(aliasRoot, 'SKILL.md');
assert(aliasMd.includes('../grill-me/SKILL.md'), 'grill alias must link ../grill-me/SKILL.md');
assert(read(aliasRoot, 'agents/openai.yaml').includes('allow_implicit_invocation: false'), 'grill alias must set allow_implicit_invocation: false');

console.log(
  `grill-me: ${allPackageMd.length}/${allPackageMd.length} package docs reachable, cross-harness channel contract + grill alias verified, fossils absent`
);
