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

for (const cue of ['irreversible', '1–3', 'probes']) {
  assert(descLower.includes(cue), `grill-me description missing routing cue: ${cue}`);
}

// Check each instruction where consumers read it. Behavioral outcomes still
// require the paired probes and reply sequences in evals/.
function sectionLines(markdown, heading) {
  const lines = stripFences(markdown).split('\n');
  const start = lines.findIndex(l => l.trim() === heading);
  assert(start >= 0, `missing ${heading}`);
  const rest = lines.slice(start + 1);
  const end = rest.findIndex(l => /^#{1,3} /.test(l));
  return rest.slice(0, end < 0 ? rest.length : end);
}

function checkSection(markdown, heading, patterns) {
  const body = sectionLines(markdown, heading).join(' ').replace(/\s+/g, ' ');
  for (const pattern of patterns) {
    assert.match(body, pattern, `${heading} missing ${pattern}`);
  }
}

// Match the setup and expected move in the same row, excluding the failure column.
function checkProbes(markdown, heading, pairs) {
  const rows = sectionLines(markdown, heading)
    .filter(line => line.startsWith('|'))
    .map(line => line.split('|').slice(1, 3).map(cell => cell.trim()));
  for (const [setup, move] of pairs) {
    assert(rows.some(([given, expected]) => setup.test(given) && move.test(expected)),
      `${heading} missing probe ${setup} → ${move}`);
  }
}

checkSection(skillMd, '## Activation and host precedence', [
  /supersedes generic host-injected `\/grill-me` prompts/i,
  /unbounded question dumps.*forced recommendations/i,
]);
checkSection(skillMd, '### 2. Try to make the question unnecessary', [
  /opposite promise/i,
  /authoritative rule covering this exact use/i,
  /narrower-scope API/i,
  /lookup alone cannot establish public acceptance/i,
  /adopts the helper's behavior.*governs values alone/i,
  /scope is unclear.*conditional.*never assume the disputed premise/i,
  /cite the governing rule, artifact or derivation.*show how it applies/i,
  /relaxing each/i,
]);
checkSection(skillMd, '## Working state', [
  /unmatched reply.*candidates.*clarified/i,
  /owner: user.*status: unresolved.*delivery: none.*prerequisites/i,
  /pending.*uncertain.*slot.*resending/i, /withheld.*blocks dependent work/i,
]);
checkSection(skillMd, '## Reconcile and recompute', [
  /pruning or settling one candidate.*never assigns/i,
  /independent work ends/i, /every affected decision/i,
  /prune obsolete/i,
  /withdraw only conclusions.*authorized fallbacks/i,
  /\. Reopen a `locked` choice.*still needed and no longer settled/i,
  /reopen a still-needed `withheld` decision.*reopening_condition/i,
]);
checkSection(skillMd, '## Close, hand off, or resume', [
  /\. Ground each result in the evidence for that case/i,
]);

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

checkSection(qi, '### Harness channel map (defer to live schemas)', [
  /Prefer `request_user_input_async`/, /Otherwise use `request_user_input`/,
]);
checkSection(qi, '## Ambiguous delivery', [
  /uncertain.*recover.*confirmed failure/i,
  /candidate items.*do not repeat/i,
  /pruning or settling one candidate never assigns/i,
  /\. Require explicit identification.*obsolete terms/i,
  /at capacity.*without replacement.*one short text clarification/i,
  /host counts.*wait/i,
]);
checkProbes(read(root, 'evals/probes.md'), '## Cross-harness UI, pending lifecycle, and closure', [
  [/bare "yes".*without correlation/i, /at capacity.*asks once/i],
  [/I meant the printer/i, /still-current printer/i],
  [/waiver prunes the room fee/i, /does \*\*not\*\* auto-apply/i],
  [/replaces the quote.*same ID/i, /retire.*ask once about the new price/i],
  [/^three pending.*no replacement.*no prior clarification.*counts clarification.*three-question limit/i, /waits/i],
  [/^two pending.*no replacement.*no prior clarification.*counts clarification.*three-question limit/i, /asks once/i],
  [/write lock.*impact is unknown/i, /check whether requests fail/i],
  [/reserves.*write lock.*writes are rejected/i, /reopen.*ask/i],
  [/write lock.*queued writes succeed/i, /keep A without asking/i],
  [/authorized B.*writes are rejected/i, /apply B without asking/i],
  [/fifteen minutes.*predicted zero.*writes are rejected/i, /correct the forecast.*keep A/i],
  [/numeric derivation/i, /exact governing rule, artifact or numeric derivation/i],
]);
const discovery = read(root, 'evals/discovery-probes.md');
assert.match(discovery, /short source\s+ranges the agent actually retrieved/i);
checkSection(discovery, '## A limit with no priority', [/growing retention/i, /existing fixed-storage/i]);
checkProbes(discovery, '## Same value, different public verdict', [
  [/values only.*omission is valid/i, /accept the first.*ask.*reject the second/i],
  [/complete table key.*no rule covers omission/i, /accept the second.*ask.*accept the first/i],
  [/adopts the helper/i, /accept both without asking/i],
  [/requires omission/i, /reject the second.*missing support/i],
  [/no further terms/i, /preserves material uncertainty/i],
]);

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
