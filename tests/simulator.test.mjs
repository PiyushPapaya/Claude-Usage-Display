// The display's drawing code in the simulator: node --test tests/simulator.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { session, week } from '../site/samples.js';
import { Simulator } from '../site/simulator.js';

const shot = (data, until, step = 100) => {
  const s = new Simulator();
  s.set(data);
  for (let at = 0; at <= until; at += step) s.draw(at);
  return s;
};
const lit = (s) => s.frame.reduce((sum, byte) => sum + byte.toString(2).replaceAll('0', '').length, 0);
const same = (a, b) => Buffer.compare(Buffer.from(a.frame), Buffer.from(b.frame)) === 0;
const HOUR = 3600;

test('every value draws something on every page', () => {
  for (const pct of [0, 7, 50, 80, 95, 100, 250]) {
    for (const until of [2000, 10000, 18000]) assert.ok(lit(shot({ limits: [session(pct, HOUR), week(pct)] }, until)) > 300);
  }
});

test('the countdown runs on the device', () => {
  const data = { limits: [session(50, 50), week(50)] };
  assert.ok(!same(shot(data, 1000), shot(data, 3000)));
});

test('a window that has reset counts as empty', () => {
  const over = shot({ limits: [session(97, 5), week(20)] }, 8000 * 3 + 6000);
  const empty = shot({ limits: [{ ...session(97, 5), pct: 0 }, week(20)] }, 8000 * 3 + 6000);
  assert.ok(same(over, empty));
});

test('pages turn, but stay on the one above 95 percent', () => {
  const calm = { limits: [session(50, HOUR), week(50)] };
  assert.ok(!same(shot(calm, 7000), shot(calm, 10000)));
  const late = { limits: [session(50, HOUR), week(96)] };
  const row = (s) => Buffer.from(s.frame.subarray(0, 128)).toString('hex');
  assert.equal(row(shot(late, 12000)), row(shot(late, 21000)));
});

test('unknown windows and messages', () => {
  const waiting = shot({}, 1000);
  assert.ok(lit(waiting) > 100);
  assert.ok(!same(waiting, shot({ title: 'Setup', lines: ['a', 'b', 'c'] }, 1000)));
});

test('it goes quiet, dims at night, and stays awake near a limit', () => {
  const old = { limits: [session(50, 3 * HOUR), week(50)], age: 2 * HOUR };
  assert.equal(shot(old, 1000).brightness, 1);
  assert.equal(shot({ ...old, limits: [session(99, 3 * HOUR), week(50)] }, 1000).brightness, 160);
  assert.equal(shot({ ...old, age: 0, minute: 23 * 60 }, 1000).brightness, 10);
});

test('the clock of the device may overflow', () => {
  const s = new Simulator();
  const near = 2 ** 32 - 3000;
  s.set({ limits: [session(50, HOUR), week(50)] }, near);
  for (let at = near; at < near + 9000; at += 50) s.draw(at % 2 ** 32);
  assert.equal(s.brightness, 160);
  assert.ok(lit(s) > 300);
});
