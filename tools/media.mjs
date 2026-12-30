// Makes the pictures in docs/ from the simulator, with sample data: node tools/media.mjs
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { session, week } from '../site/samples.js';
import { HEIGHT, Simulator, WIDTH } from '../site/simulator.js';

const docs = join(import.meta.dirname, '../docs');
const PALETTE = [[7, 9, 11], [222, 240, 255], [23, 65, 143], [255, 210, 31]];
const [OFF, LIT, BOARD, PIN] = [0, 1, 2, 3];
const EDGE = 8; // The black border of the display.

// The GIF writer follows src/gif.js of OLED Display Studio by the same author.
function packLzw(pixels) {
  const out = [];
  const clear = 4;
  let buffer = 0;
  let bits = 0;
  let size = 3;
  let next = 6;
  let table = new Map();
  const emit = (code) => {
    buffer |= code << bits;
    bits += size;
    for (; bits >= 8; bits -= 8, buffer >>= 8) out.push(buffer & 255);
  };
  emit(clear);
  let current = pixels[0];
  for (let i = 1; i < pixels.length; i++) {
    const key = (current << 8) | pixels[i];
    if (table.has(key)) {
      current = table.get(key);
      continue;
    }
    emit(current);
    if (next === 4096) {
      emit(clear);
      size = 3;
      next = 6;
      table = new Map();
    } else {
      if (next === 1 << size) size++;
      table.set(key, next++);
    }
    current = pixels[i];
  }
  emit(current);
  emit(clear + 1);
  if (bits) out.push(buffer & 255);
  return out;
}

const u16 = (n) => [n & 255, n >> 8];

// frames: [{ pixels, delay in ms }]
function writeGif(name, width, height, frames) {
  const chunks = [Buffer.from('GIF89a'), [...u16(width), ...u16(height), 0xf1, 0, 0], PALETTE.flat()];
  if (frames.length > 1) chunks.push([0x21, 0xff, 11], Buffer.from('NETSCAPE2.0'), [3, 1, 0, 0, 0]);
  for (const { pixels, delay } of frames) {
    chunks.push([0x21, 0xf9, 4, 4, ...u16(Math.round(delay / 10)), 0, 0, 0x2c, 0, 0, 0, 0, ...u16(width), ...u16(height), 0, 2]);
    const data = packLzw(pixels);
    for (let i = 0; i < data.length; i += 255) {
      const block = data.slice(i, i + 255);
      chunks.push([block.length, ...block]);
    }
    chunks.push([0]);
  }
  chunks.push([0x3b]);
  const file = Buffer.concat(chunks.map((c) => Buffer.from(c)));
  writeFileSync(join(docs, name), file);
  console.log(`docs/${name}: ${Math.round(file.length / 1024)} KB, ${frames.length} frames`);
}

function picture(width, height) {
  const pixels = new Uint8Array(width * height).fill(BOARD);
  const box = (x, y, w, h, color) => {
    for (let j = y; j < y + h; j++) pixels.fill(color, j * width + x, j * width + x + w);
  };
  const screen = (simulator, left, top, scale) => {
    box(left - EDGE, top - EDGE, WIDTH * scale + 2 * EDGE, HEIGHT * scale + 2 * EDGE, OFF);
    for (let y = 0; y < HEIGHT; y++) {
      for (let x = 0; x < WIDTH; x++) if (simulator.pixel(x, y)) box(left + x * scale, top + y * scale, scale, scale, LIT);
    }
  };
  return { pixels, box, screen };
}

mkdirSync(docs, { recursive: true });

// The demo: all pages, then the session runs into its limit.
{
  const S = 5;
  const [width, height] = [WIDTH * S + 64, HEIGHT * S + 96];
  const device = new Simulator();
  const frames = [];
  let shown = '';
  const reset = 47 * 60;
  const scene = (from, to, used) => {
    device.set({ limits: [session(used, reset), week(68)] }, from);
    for (let at = from; at < to; at += 50) {
      device.draw(at);
      const now = device.frame.join();
      if (now === shown) {
        frames.at(-1).delay += 50;
        continue;
      }
      shown = now;
      const p = picture(width, height);
      for (let i = 0; i < 4; i++) p.box(width / 2 - 78 + i * 48, 18, 12, 12, PIN);
      p.screen(device, 32, 54, S);
      frames.push({ pixels: p.pixels, delay: 50 });
    }
  };
  // A page stays for eight seconds. Skip most of that.
  scene(0, 2500, 78);
  scene(7900, 10500, 78);
  scene(15900, 18500, 78);
  scene(23900, 25500, 78);
  scene(25500, 28000, 84);
  scene(28000, 32000, 96);
  writeGif('demo.gif', width, height, frames);
}

// One picture with six states.
{
  const S = 3;
  const [cellW, cellH, gap] = [WIDTH * S, HEIGHT * S, 28];
  const [width, height] = [cellW * 3 + gap * 4, cellH * 2 + gap * 3];
  const p = picture(width, height);
  const numbers = { limits: [session(42, 133 * 60), week(68)] };
  const states = [[numbers, 2000], [numbers, 10000], [numbers, 18000],
    [{ limits: [session(96, 47 * 60), week(68)] }, 12000], [{ ...numbers, age: 14 * 60, offline: true }, 3500],
    [{ limits: [session(42, 3 * 3600), week(68)], age: 2 * 3600 }, 121000]];
  states.forEach(([data, until], i) => {
    const device = new Simulator();
    device.set(data);
    for (let at = 0; at <= until; at += 500) device.draw(at);
    p.screen(device, gap + (i % 3) * (cellW + gap), gap + Math.floor(i / 3) * (cellH + gap), S);
  });
  writeGif('pages.gif', width, height, [{ pixels: p.pixels, delay: 0 }]);
}
