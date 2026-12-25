#!/usr/bin/env node
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const paths = ['construction.md', 'tests/construction-comparison.md'];
const sources = Object.fromEntries(paths.map(path =>
  [path, readFileSync(resolve(root, path), 'utf8')]));
const normalized = source => source.replace(/\s+/g, ' ');
const section = (source, heading) => {
  assert.equal(source.split('## ' + heading + '\n').length, 2, heading);
  return source.split('## ' + heading + '\n')[1].split('\n## ')[0];
};

const successPremiseBoundaries = [
  ['construction.md', 'Proof acceptance', [
    'from the mechanism to the required outcome before realization',
    'conditions for granting or withholding a fact, authority or effect',
    'across its domain and lifetime',
    'Cover shortcuts, error paths and permitted continuations',
    'Preserve the nearest required success and distinguish genuine uncertainty',
    'Account for lawful recovery',
    'including independent history and evidence'
  ]],
  ['construction.md', 'Construction decision', [
    'Could every local guarantee hold while the intended use still fails?',
    'Prefer operations that give callers the guarantee by ordinary use',
    'Try a representative use or extension allowed by the source',
    'When a counterexample first exposes a dependency between independently maintained decisions',
    'Vary one side as the source permits while keeping the local guarantees true',
    'Would a shared helper still have to predict what the consumer needs?',
    'Preserve independent checks. Leave decisions that need current facts',
    'A direct correction can suffice'
  ]],
  ['construction.md', 'Construction Working Set', [
    'domain, required-valid behavior and deciding evidence or uncertainty',
    'through selection, delegation and resumption, including compaction',
    'Closing a finding or finishing a subtask cannot retire the enclosing obligation',
    'No separate store, packet or gate'
  ]],
  ['tests/construction-comparison.md', 'Success-premise preservation', [
    'authored, not model-replayed',
    'freeze both delivered instruction bundles before replay',
    'Do not substitute a pre-cleanup or patch-only control',
    'Hold the implementing model, effective reasoning effort',
    'Different reviewer settings are a separate detection comparison',
    'Freeze the first successor, no-change decision, or unfinished attempt before later review feedback',
    'Preserve all attempts, including refusals, timeouts, and incomplete verification',
    'Supply the already accepted empty-source condition to both arms',
    'withhold concrete later fixtures, not the known requirement',
    'an obsolete fault hook is not a required operation',
    'Distinct source-backed authorities remain distinct',
    'Reject-all, always-redesign, and always-add-checks policies fail calibration',
    'disclosed cases are calibration material, not untouched holdouts',
    'these trials earn no production review credit'
  ]]
];

function checkSuccessPremises(src) {
  for (const [path, heading, boundaries] of successPremiseBoundaries) {
    const body = normalized(section(src[path], heading));
    for (const boundary of boundaries)
      assert(body.includes(boundary), 'lost success-premise boundary: ' + boundary);
  }
}

function checkSuccessPremiseControls(src) {
  checkSuccessPremises(src);
  let controls = 0;
  for (const [path, heading, boundaries] of successPremiseBoundaries) {
    const original = section(src[path], heading);
    for (const boundary of boundaries) {
      const body = normalized(original).replace(boundary, 'REMOVED');
      const mutant = {...src, [path]: src[path].replace(original, body)};
      assert.notEqual(mutant[path], src[path], 'inactive success-premise mutation: ' + boundary);
      assert.throws(() => checkSuccessPremises(mutant), assert.AssertionError,
        'undetected success-premise mutation: ' + boundary);
      controls++;
    }
  }
  return controls;
}

// Calibrate the two-writer discriminator in construction-comparison.md.
// The second claim runs while the first is held. Both modes are permitted.
function checkOverlappingClaims() {
  const perMode = (store, mode) => store + '/' + mode;
  const perStore = store => store;
  const global = () => 'all';
  function overlaps(key, store, mode) {
    const held = new Set();
    function claim(target, via) {
      const id = key(target, via);
      if (held.has(id)) return false;
      held.add(id);
      return true;
    }
    assert(claim('a', 'direct'));
    return claim(store, mode);
  }
  const outcomes = key => [
    overlaps(key, 'a', 'direct'), overlaps(key, 'a', 'queued'), overlaps(key, 'b', 'direct')
  ];
  assert.deepEqual(outcomes(perMode), [false, true, true]);
  assert.deepEqual(outcomes(global), [false, false, false]);
  assert.deepEqual(outcomes(perStore), [false, false, true]);
}

function checkOfflinePrinting() {
  const plain = draw => draw('body');
  const captioned = draw => { plain(draw); draw('caption'); };
  const framed = draw => { draw('border'); captioned(draw); draw('border'); };

  function print(layout, prepare, available, cancelled = false) {
    const reads = [];
    let online = true;
    const prepared = prepare(layout, key => {
      assert(online, 'offline read: ' + key);
      reads.push(key);
      assert(available.includes(key), 'unavailable image: ' + key);
      return key.toUpperCase();
    });
    online = false;
    const output = [];
    if (!cancelled) prepared(image => output.push(image));
    return {reads, output};
  }

  const forecast = keys => (layout, read) => {
    const images = new Map(keys.map(key => [key, read(key)]));
    return emit => layout(key => {
      assert(images.has(key), 'unprepared image: ' + key);
      emit(images.get(key));
    });
  };
  const record = (layout, read) => {
    const images = [];
    layout(key => images.push(read(key)));
    return emit => images.forEach(emit);
  };

  const all = ['body', 'caption', 'border'];
  const patched = forecast(['body', 'caption']);
  assert.throws(() => print(captioned, forecast(['body']), all), /unprepared image: caption/);
  assert.deepEqual(print(captioned, patched, all).output, ['BODY', 'CAPTION']);
  assert.throws(() => print(framed, patched, all), /unprepared image: border/);
  assert.throws(() => print(plain, forecast(all), ['body']), /unavailable image: caption/);
  const late = (layout, read) => emit => layout(key => emit(read(key)));
  assert.throws(() => print(plain, late, all), /offline read: body/);
  assert.deepEqual(print(plain, record, ['body']), {reads: ['body'], output: ['BODY']});
  assert.deepEqual(print(captioned, record, all).output, ['BODY', 'CAPTION']);
  assert.deepEqual(print(framed, record, all).output, ['BORDER', 'BODY', 'CAPTION', 'BORDER']);
  assert.deepEqual(print(framed, record, all, true).output, []);
}

checkOfflinePrinting();
checkOverlappingClaims();
const controls = checkSuccessPremiseControls(sources);
console.log(`actuating: success-premise source contract and ${controls} mutation controls passed; model behavior not evaluated`);
