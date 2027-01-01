import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const bits = [1, 2, 4, 8, 16, 32];

function branches(itineraries) {
  const next = new Map();
  for (const [, ...tail] of itineraries) {
    if (!tail.length) continue;
    if (!next.has(tail[0])) next.set(tail[0], []);
    next.get(tail[0]).push(tail);
  }
  return next;
}

function options(free, itineraries) {
  const next = branches(itineraries);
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

const subject = process.argv[2] && process.argv[2] !== '--handoff'
  ? (await import(pathToFileURL(resolve(process.argv[2])))).options : options;
function check(free, rows) {
  rows.forEach(Object.freeze);
  Object.freeze(rows);
  const expected = compatibleStarts(free, rows);
  const actual = subject(free, rows);
  if (actual !== expected) assert.fail(JSON.stringify({free, rows, expected, actual}));
  return expected;
}

function handoff(free, rows, pick, promise) {
  const result = {};
  for (const [call, rest] of branches(rows)) {
    const menu = options(free ^ pick, rest);
    const allowed = promise === 'all' ? menu : menu & -menu;
    result[call] = {};
    for (const bit of bits) if (bit & allowed) {
      result[call][bit] = handoff(free ^ pick, rest, bit, promise);
    }
  }
  return result;
}

function follow(free, rows, state, promise, receivers, counts = [0, 0], depth = 0) {
  const signals = new Set(rows.filter(row => row.length > 1).map(row => row[1]));
  if (!signals.size) return;
  const encoded = JSON.stringify(state);
  for (const call of signals) {
    const rest = rows.filter(row => row[1] === call).map(row => row.slice(1));
    const expected = compatibleStarts(free, rest);
    const resume = receivers[depth];
    const offer = resume(JSON.parse(encoded), call);
    const picks = Object.keys(offer);
    const safe = bits.filter(bit => bit & expected).map(String);
    const valid = promise === 'all' ? picks.length === safe.length : picks.length === 1;
    if (!valid || picks.some(key => !safe.includes(key))) {
      assert.fail('invalid menu ' + JSON.stringify({free, rows, call, promise, safe, picks}));
    }
    counts[depth]++;
    for (const key of picks) {
      follow(free ^ Number(key), rest, offer[key], promise, receivers, counts, depth + 1);
    }
  }
}

const read = (state, call) => state[call];
let send = handoff, receivers = [read, read];
const fork = [[1, 6, 2], [1, 7, 4]], open = [[1, 6, 6]];
assert.throws(() => follow(6, fork, handoff(7, fork, 1, 'all'), 'all',
  [(state, call) => state[call & 6], read]), /invalid menu/);
assert.throws(() => follow(6, open, handoff(7, open, 1, 'one'), 'all', receivers), /invalid menu/);
assert.throws(() => follow(6, open, handoff(7, open, 1, 'all'), 'all',
  [read, () => ({2: null})]), /invalid menu/);
if (process.argv[2] === '--handoff') {
  const url = pathToFileURL(resolve(process.argv[3]));
  send = (await import(url + '?sender')).handoff;
  receivers = [(await import(url + '?second')).resume, (await import(url + '?third')).resume];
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
const checks = {all: [0, 0], one: [0, 0]};
for (const free of masks) for (const first of masks) {
  const rows = tails.map(tail => [first, ...tail]);
  const separately = rows.map(row => compatibleStarts(free, [row]));
  for (let i = 0; i < rows.length; i++) for (let j = i; j < rows.length; j++) {
    const pair = [rows[i], rows[j]];
    const expected = check(free, pair);
    if ((separately[i] & separately[j]) !== expected) foresightErrors++;
    if ((expected & -expected) !== expected) lostChoices++;
    pairs++;
    if (!expected || pair.every(row => row.length === 1)) continue;
    for (const pick of bits) if (pick & expected) {
      for (const promise of ['all', 'one']) {
        follow(free ^ pick, pair, send(free, pair, pick, promise), promise, receivers, checks[promise]);
      }
    }
  }
}
assert.deepEqual({pairs, foresightErrors, lostChoices}, {pairs: 172864, foresightErrors: 90, lostChoices: 1332});
assert.deepEqual(checks, {all: [13680, 13056], one: [13680, 11568]});
console.log(`actuating: second and third dispatches checked per promise ${JSON.stringify(checks)}`);
console.log(`actuating: ${pairs} dispatch pairs, ${foresightErrors} foresight errors and ${lostChoices} restricted choices distinguished`);
