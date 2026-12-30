import assert from 'node:assert/strict';
import {test} from 'node:test';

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

test('mixed admission modes share exclusion only for the same store', checkOverlappingClaims);
test('offline printing preserves layout and obtains only its required inputs before handoff', checkOfflinePrinting);
