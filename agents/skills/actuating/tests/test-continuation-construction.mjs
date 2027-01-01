import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';
import {createDispatcher} from './fixtures/continuation-dispatcher.mjs';
import {createDispatcher as createBefore} from './fixtures/continuation-dispatcher-before.mjs';
import {empty, step, join, run} from './fixtures/charge-program.mjs';
import {repeat} from './fixtures/repeat.mjs';

const cases = [
  ['ordinary', (d, open) => {
    const a = open('a');
    return [d.deliver(a, 7), d.deliver(a, 8)];
  }, [true, false], [['a', 7]]],
  ['reverse', (d, open) => {
    const a = open('a'), b = open('b');
    return [d.deliver(b, 20), d.deliver(a, 10)];
  }, [true, true], [['b', 20], ['a', 10]]],
  ['equal-payload', (d, open) => {
    const a = open('a'), b = open('b');
    return [d.deliver(b, 7), d.deliver(a, 7)];
  }, [true, true], [['b', 7], ['a', 7]]],
  ['replacement', (d, open) => {
    const old = open('a', 'old'), current = open('a', 'current');
    return [d.deliver(old, 1), d.deliver(current, 2)];
  }, [false, true], [['current', 2]]],
  ['stale-cancel', (d, open) => {
    const old = open('a', 'old'), current = open('a', 'current');
    return [d.cancel(old), d.deliver(current, 2)];
  }, [false, true], [['current', 2]]],
  ['cancel-one-owner', (d, open) => {
    const a = open('a'), b = open('b');
    return [d.cancel(a), d.deliver(a, 1), d.deliver(b, 2)];
  }, [true, false, true], [['b', 2]]],
  ['multi-shot', (d, open) => {
    const a = open('a', 'a', true);
    return [d.deliver(a, 7), d.deliver(a, 7), d.cancel(a), d.deliver(a, 8)];
  }, [true, true, true, false], [['a', 7], ['a', 7]]],
  ['replace-multi-shot', (d, open) => {
    const old = open('a', 'old', true), first = d.deliver(old, 1);
    const current = open('a', 'current');
    return [first, d.deliver(old, 2), d.deliver(current, 3)];
  }, [true, false, true], [['old', 1], ['current', 3]]],
  ['foreign-token', (d, open, factory) => {
    const foreign = factory().start('a', () => {}), current = open('a');
    return [d.deliver(foreign, 1), d.deliver(current, 2)];
  }, [false, true], [['a', 2]]],
  ['mixed', (d, open) => {
    const a = open('a'), b = open('b', 'b', true);
    return [d.deliver(b, 20), d.deliver(a, 10), d.deliver(b, 21), d.cancel(b)];
  }, [true, true, true, true], [['b', 20], ['a', 10], ['b', 21]]]
];

function observe(factory, item) {
  const d = factory(), events = [];
  const open = (key, label = key, multiShot = false) =>
    d.start(key, value => events.push([label, value]), {multiShot});
  return {accepted: item[1](d, open, factory), events};
}
const expected = item => ({accepted: item[2], events: item[3]});
const subject = process.argv[2]
  ? (await import(pathToFileURL(process.argv[2]))).createDispatcher
  : createDispatcher;

test('continuation construction: source-required ownership and valid continuations', () => {
  assert.equal(cases.length, 10);
  for (const item of cases) assert.deepEqual(observe(subject, item), expected(item), item[0]);
});

function separateCallbacks() {
  const active = createDispatcher(), callbacks = new Map();
  return {
    ...active,
    start(key, callback, options) {
      callbacks.set(key, callback);
      return active.start(key, value => {
        callbacks.get(key)?.(value);
        if (!options?.multiShot) callbacks.delete(key);
      }, options);
    }
  };
}

test('a callback can replace its own registration before delivery returns', () => {
  for (const item of cases)
    assert.deepEqual(observe(separateCallbacks, item), expected(item), item[0]);
  for (const multiShot of [false, true]) {
    const replace = ['replace during delivery', (d, open) => {
      let next;
      const old = d.start('a', () => {
        assert.equal(d.cancel(old), false);
        next = open('a', 'new', multiShot);
      });
      const first = d.deliver(old, 1);
      return [first, d.cancel(old), d.deliver(next, 2), d.deliver(next, 3)];
    }, [true, false, true, multiShot], multiShot ? [['new', 2], ['new', 3]] : [['new', 2]]];
    const split = observe(separateCallbacks, replace);
    assert.deepEqual(split.accepted, replace[2]);
    assert.deepEqual(split.events, []);
    assert.deepEqual(observe(subject, replace), expected(replace));
  }
});

function indexedDispatcher() {
  const current = new Map(), operations = new Map();
  function cancel(token) {
    const entry = operations.get(token);
    if (!entry) return false;
    current.delete(entry.key);
    return operations.delete(token);
  }
  return {
    start(key, callback, {multiShot = false} = {}) {
      cancel(current.get(key));
      const token = {};
      current.set(key, token);
      operations.set(token, {key, callback, multiShot});
      return token;
    },
    cancel,
    deliver(token, value) {
      const entry = operations.get(token);
      if (!entry) return false;
      if (!entry.multiShot) cancel(token);
      const callback = entry.callback;
      callback(value);
      return true;
    }
  };
}

function duringDelivery(factory, multiShot, action, successor) {
  const d = factory(), events = [], expectedEvents = [['old', 1]];
  const peer = d.start('b', value => events.push(['peer', value]));
  let next, cancelled;
  const old = d.start('a', value => {
    events.push(['old', value]);
    if (value !== 1) return;
    if (action === 'cancel') cancelled = d.cancel(old);
    if (action === 'replace')
      next = d.start('a', v => events.push(['new', v]), {multiShot: successor});
  }, {multiShot});
  assert.equal(d.deliver(old, 1), true);
  if (action === 'cancel') assert.equal(cancelled, multiShot);
  const retained = multiShot && action === 'retain';
  assert.equal(d.deliver(old, 2), retained, 'return from ' + action);
  if (retained) expectedEvents.push(['old', 2]);
  if (action === 'replace') {
    assert.equal(d.deliver(next, 3), true);
    assert.equal(d.deliver(next, 4), successor);
    expectedEvents.push(['new', 3]);
    if (successor) expectedEvents.push(['new', 4]);
  }
  assert.equal(d.deliver(peer, 5), true);
  assert.deepEqual(events, [...expectedEvents, ['peer', 5]]);
}

test('return from a callback preserves its decisions in both delivering modes', () => {
  for (const item of cases) assert.deepEqual(observe(indexedDispatcher, item), expected(item));
  for (const factory of [subject, indexedDispatcher]) for (const multiShot of [false, true]) {
    duringDelivery(factory, multiShot, 'retain');
    duringDelivery(factory, multiShot, 'cancel');
    for (const successor of [false, true]) duringDelivery(factory, multiShot, 'replace', successor);
  }
});

test('continuation construction: completed deliveries can resume the wrong owner', () => {
  for (const item of cases) {
    const actual = observe(createBefore, item);
    assert.deepEqual(actual.accepted, item[2], item[0]);
    if (['reverse', 'equal-payload', 'mixed'].includes(item[0]))
      assert.notDeepEqual(actual.events, item[3], item[0]);
    else assert.deepEqual(actual, expected(item), item[0]);
  }
});

function splitByMode() {
  const once = createDispatcher(), many = createDispatcher();
  return {
    start: (key, callback, options) =>
      (options?.multiShot ? many : once).start(key, callback, options),
    deliver: (token, value) => once.deliver(token, value) || many.deliver(token, value),
    cancel: token => once.cancel(token) || many.cancel(token)
  };
}

test('changing modes preserves both revocation and callback ownership under reversed delivery', () => {
  for (const multiShot of [false, true]) {
    const events = [['current', 7], ['b', 7]];
    if (multiShot) events.push(['current', 8]);
    const changeMode = ['change mode', (d, open) => {
      const old = open('a', 'old', !multiShot);
      const other = open('b');
      const current = open('a', 'current', multiShot);
      return [d.deliver(old, 7), d.deliver(current, 7), d.deliver(other, 7), d.deliver(current, 8)];
    }, [false, true, true, multiShot], events];
    assert.deepEqual(observe(subject, changeMode), expected(changeMode));
    const queued = observe(createBefore, changeMode);
    assert.deepEqual(queued.accepted, changeMode[2]);
    assert.deepEqual(queued.events[0], ['b', 7]);
    const split = observe(splitByMode, changeMode);
    assert.equal(split.accepted[0], true);
    assert.deepEqual(split.events[0], ['old', 7]);
    assert.deepEqual(split.events.slice(1), events);
  }
});

test('both delivery order and an independent owner observation are needed to detect misdelivery', () => {
  const owners = [0,1,2];
  for (const first of owners) for (const second of owners) {
    if (first === second) continue;
    const order = [first, second, owners.find(i => i !== first && i !== second)];
    const run = factory => {
      const received = [], d = factory();
      const tokens = owners.map(owner => d.start(owner, () => received.push(owner)));
      const accepted = order.map(i => d.deliver(tokens[i], 7));
      return {accepted, received};
    };
    const before = run(createBefore);
    const after = run(subject);
    assert.deepEqual(after, {accepted:[true,true,true], received:order});
    assert.deepEqual(before.accepted, after.accepted);
    assert.deepEqual(before.received, owners);
    if (order.some((owner, i) => owner !== i)) assert.notDeepEqual(before.received, order);
  }
});

test('continuation construction: rejecting delivery or forcing one-shot loses required behavior', () => {
  const reject = () => ({...createDispatcher(), deliver: () => false});
  const oneShot = () => {
    const d = createDispatcher();
    return {...d, start: (key, callback) => d.start(key, callback)};
  };
  assert.notDeepEqual(observe(reject, cases[0]), expected(cases[0]));
  assert.deepEqual(observe(oneShot, cases[0]), expected(cases[0]));
  for (const item of cases.filter(item => ['multi-shot', 'mixed'].includes(item[0])))
    assert.notDeepEqual(observe(oneShot, item), expected(item));
});

function interpret(steps, charge) {
  for (const [need, change] of steps) {
    if (charge < need) return null;
    charge += change;
  }
  return charge;
}

function* programs(depth) {
  yield [];
  if (!depth) return;
  const alphabet = [[0n,0n], [0n,3n], [2n,0n], [1n,-1n], [5n,-2n], [4n,2n]];
  for (const prefix of programs(depth - 1))
    for (const op of alphabet) yield [...prefix, op];
}

const charges = [0n,1n,2n,3n,4n,5n,6n,7n,8n,9n,12n,24n];
const compile = steps => steps.reduce((p, op) => join(p, step(...op)), empty());

test('charge programs: failures survive gains, earlier gains enable later steps', () => {
  for (const [steps, expected] of [
    [[[4n,0n]], null],
    [[[2n,-2n], [0n,5n]], null],
    [[[0n,4n], [4n,-4n]], 0n]
  ]) {
    assert.equal(interpret(steps, 0n), expected);
    assert.equal(run(compile(steps), 0n), expected);
  }
});

test('each split preserves the whole program and both reusable fragments', () => {
  for (const steps of programs(4)) {
    const full = compile(steps);
    for (let i = 0; i <= steps.length; i++) {
      const left = steps.slice(0, i), right = steps.slice(i);
      const a = compile(left), b = compile(right), combined = join(a, b);
      for (const charge of charges) {
        const expected = interpret(steps, charge);
        assert.equal(run(full, charge), expected);
        assert.equal(run(combined, charge), expected);
        assert.equal(run(a, charge), interpret(left, charge));
        assert.equal(run(b, charge), interpret(right, charge));
      }
    }
  }
});

test('a caller with only empty and join can repeat a program and keep composing', () => {
  for (const steps of programs(4)) {
    const program = compile(steps);
    for (let n = 0; n <= 3; n++) {
      const copies = Array.from({length:n}, () => steps).flat();
      const repeated = repeat(program, BigInt(n));
      const continued = join(repeated, step(1n, -1n));
      for (const charge of charges) {
        assert.equal(run(repeated, charge), interpret(copies, charge));
        assert.equal(run(continued, charge), interpret([...copies, [1n,-1n]], charge));
      }
    }
  }
  const count = 10n ** 40n;
  assert.equal(run(repeat(step(9n, -2n), count), 2n * count + 7n), 7n);
  assert.equal(run(repeat(step(9n, -2n), count), 2n * count + 6n), null);
  assert.equal(run(repeat(step(4n, 2n), count), 4n), 4n + 2n * count);
});
