import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const bits = [1, 2, 4, 8, 16, 32];

function options(free, itineraries) {
  const next = new Map();
  for (const [, ...tail] of itineraries) {
    if (!tail.length) continue;
    if (!next.has(tail[0])) next.set(tail[0], []);
    next.get(tail[0]).push(tail);
  }
  let allowed = 0;
  for (const bit of bits) {
    if (bit & free & itineraries[0][0] &&
        [...next.values()].every(group => options(free ^ bit, group))) allowed |= bit;
  }
  return allowed;
}

function schedules(free, calls, prefix = '', plan = {}) {
  if (!calls.length) return [plan];
  const key = prefix + '/' + calls[0];
  return bits.flatMap(bit => bit & free & calls[0]
    ? schedules(free ^ bit, calls.slice(1), key, {...plan, [key]: bit}) : []);
}

function compatibleStarts(free, itineraries) {
  let plans = [{}];
  for (const row of itineraries) {
    const assignments = schedules(free, row);
    plans = plans.flatMap(p => assignments
      .filter(q => Object.keys(p).every(k => !(k in q) || p[k] === q[k]))
      .map(q => ({...p, ...q})));
    if (!plans.length) return 0;
  }
  return plans.reduce((mask, p) => mask | p['/' + itineraries[0][0]], 0);
}

const subject = process.argv[2] ? (await import(pathToFileURL(resolve(process.argv[2])))).options : options;
function check(free, rows) {
  rows.forEach(Object.freeze);
  Object.freeze(rows);
  const expected = compatibleStarts(free, rows);
  const actual = subject(free, rows);
  if (actual !== expected) assert.fail(JSON.stringify({free, rows, expected, actual}));
  return expected;
}

assert.equal(check(7, [[1, 6, 2], [1, 6, 4]]), 0);
assert.equal(check(7, [[1, 2, 4], [1, 4, 2]]), 1);
assert.equal(check(15, [[14, 2], [14, 4]]), 8);
assert.equal(check(15, [[1, 14, 2], [1, 14, 4]]), 1);
const triple = [[1, 14, 2], [1, 14, 4], [1, 14, 8]];
for (const omit of triple) assert.equal(check(15, triple.filter(row => row !== omit)), 1);
assert.equal(check(15, triple), 0);
assert.equal(check(63, [[32, 16, 8, 4, 2, 1], [32, 16, 8, 4, 2, 1], [32]]), 32);
assert.equal(check(63, [[63], [63, 32], [63, 32, 16], [63, 32, 16, 8, 4, 2]]), 1);
assert.equal(check(63, [[32, 16, 15, 7, 3, 1], [32, 16, 15, 7, 3, 2]]), 0);

const masks = Array.from({length: 8}, (_, i) => i);
const tails = [[], ...masks.map(n => [n]), ...masks.flatMap(n => masks.map(m => [n, m]))];
let pairs = 0, foresightErrors = 0, lostChoices = 0;
for (const free of masks) for (const first of masks) {
  const rows = tails.map(tail => [first, ...tail]);
  const separately = rows.map(row => compatibleStarts(free, [row]));
  for (let i = 0; i < rows.length; i++) for (let j = i; j < rows.length; j++) {
    const expected = check(free, [rows[i], rows[j]]);
    if ((separately[i] & separately[j]) !== expected) foresightErrors++;
    if ((expected & -expected) !== expected) lostChoices++;
    pairs++;
  }
}
assert.deepEqual({pairs, foresightErrors, lostChoices}, {pairs: 172864, foresightErrors: 90, lostChoices: 1332});
console.log(`actuating: ${pairs} dispatch pairs, ${foresightErrors} foresight errors and ${lostChoices} restricted choices distinguished`);
