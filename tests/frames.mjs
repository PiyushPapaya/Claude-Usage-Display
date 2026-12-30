// Prints a hash for many screens, to compare two builds of the drawing code: node tests/frames.mjs
import { createHash } from 'node:crypto';
import { session, week } from '../site/samples.js';
import { Simulator } from '../site/simulator.js';

for (const pct of [0, 7, 50, 82, 96, 100]) {
  for (const extra of [{}, { offline: true }, { age: 900 }, { age: 9000 }, { title: 'Setup', lines: ['one', 'two', 'three'] }]) {
    const simulator = new Simulator();
    simulator.set({ limits: [session(pct, 7000), week(100 - pct)], ...extra });
    const hash = createHash('sha256');
    for (let at = 0; at < 26000; at += 130) hash.update(simulator.draw(at));
    console.log(pct, JSON.stringify(extra), hash.digest('hex').slice(0, 16));
  }
}
