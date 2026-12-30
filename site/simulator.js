// Runs the display's own drawing code in the browser. firmware.js holds screen.cpp compiled for
// the RISC-V processor of an ESP32-C3, and run() below executes those instructions (RV32IM).
import { BASE, CODE, DRAW, END } from './firmware.js';

export const WIDTH = 128;
export const HEIGHT = 64;
export const TREND_POINTS = 48;

const SIZE = 1 << 16;
const SCREEN = (END + 15) & ~15; // struct Screen from screen.h
const FRAME = SIZE - 8192;
const STACK = FRAME - 16;
const RETURN = 0; // The code never jumps here by itself, so arriving here means draw() is done.
const MAX_STEPS = 20_000_000;

function run(memory, words, start, args) {
  const x = new Int32Array(32);
  x[1] = RETURN;
  x[2] = STACK;
  args.forEach((value, i) => { x[10 + i] = value; });
  let pc = start;
  for (let step = 0; pc !== RETURN; step++) {
    if (step > MAX_STEPS) throw new Error('The drawing code does not end.');
    const op = words[pc >> 2];
    const rd = (op >> 7) & 31;
    const f3 = (op >> 12) & 7;
    const a = x[(op >> 15) & 31];
    const b = x[(op >> 20) & 31];
    const immediate = op >> 20;
    let next = pc + 4;
    let value = 0;
    let write = true;
    switch (op & 127) {
      case 0x37: value = op & 0xfffff000; break;
      case 0x17: value = pc + (op & 0xfffff000); break;
      case 0x6f:
        value = next;
        next = pc + (((op >> 31) << 20) | (op & 0xff000) | ((op >> 9) & 0x800) | ((op >> 20) & 0x7fe));
        break;
      case 0x67: value = next; next = (a + immediate) & ~1; break;
      case 0x63: {
        write = false;
        const less = f3 < 6 ? a < b : (a >>> 0) < (b >>> 0);
        if ((f3 < 4 ? a === b : less) !== Boolean(f3 & 1)) {
          next = pc + (((op >> 31) << 12) | ((op << 4) & 0x800) | ((op >> 20) & 0x7e0) | ((op >> 7) & 0x1e));
        }
        break;
      }
      case 0x03: {
        const at = a + immediate;
        if (f3 === 0) value = memory.getInt8(at);
        else if (f3 === 1) value = memory.getInt16(at, true);
        else if (f3 === 2) value = memory.getInt32(at, true);
        else if (f3 === 4) value = memory.getUint8(at);
        else value = memory.getUint16(at, true);
        break;
      }
      case 0x23: {
        write = false;
        const at = a + ((op >> 25 << 5) | rd);
        if (f3 === 0) memory.setInt8(at, b);
        else if (f3 === 1) memory.setInt16(at, b, true);
        else memory.setInt32(at, b, true);
        break;
      }
      case 0x13:
      case 0x33: {
        const register = Boolean(op & 0x20);
        const c = register ? b : immediate;
        if (register && op >>> 25 === 1) value = multiplyOrDivide(f3, a, b);
        else if (f3 === 0) value = register && op >>> 30 ? a - c : a + c;
        else if (f3 === 1) value = a << c;
        else if (f3 === 2) value = Number(a < c);
        else if (f3 === 3) value = Number((a >>> 0) < (c >>> 0));
        else if (f3 === 4) value = a ^ c;
        else if (f3 === 5) value = op >>> 30 ? a >> c : a >>> c;
        else if (f3 === 6) value = a | c;
        else value = a & c;
        break;
      }
      default: throw new Error(`Unknown instruction ${(op >>> 0).toString(16)} at ${pc}`);
    }
    if (write && rd) x[rd] = value;
    pc = next;
  }
  return x[10];
}

function multiplyOrDivide(f3, a, b) {
  const ua = a >>> 0;
  const ub = b >>> 0;
  switch (f3) {
    case 0: return Math.imul(a, b);
    case 1: return Number((BigInt(a) * BigInt(b)) >> 32n);
    case 2: return Number((BigInt(a) * BigInt(ub)) >> 32n);
    case 3: return Number(BigInt.asIntN(32, (BigInt(ua) * BigInt(ub)) >> 32n));
    case 4: return b ? (a / b) | 0 : -1;
    case 5: return b ? Math.floor(ua / ub) | 0 : -1;
    case 6: return b ? (a % b) | 0 : a;
    default: return b ? (ua % ub) | 0 : a;
  }
}

const unknown = () => ({ pct: null, resetsIn: null, projected: null, trend: Array(TREND_POINTS).fill(-1) });

export class Simulator {
  #memory = new DataView(new ArrayBuffer(SIZE));
  #words = new Int32Array(this.#memory.buffer);
  #bytes = new Uint8Array(this.#memory.buffer);
  frame = this.#bytes.subarray(FRAME, FRAME + 1024);
  brightness = 0;

  constructor() {
    this.#bytes.set(Uint8Array.from(atob(CODE.replaceAll('\n', '')), (c) => c.charCodeAt(0)), BASE);
    this.set({});
  }

  // What the sketch does after it has fetched the numbers or has something to say.
  set({ limits = [unknown(), unknown()], age = 0, minute = 720, offline = false, title = '', lines = [] }, now = 0) {
    let at = SCREEN;
    const put = (value) => { this.#memory.setInt32(at, value, true); at += 4; };
    for (const { pct, resetsIn, projected, trend } of limits) {
      put(pct ?? -1);
      put(resetsIn ?? 0);
      put(projected ?? -1);
      for (let i = 0; i < TREND_POINTS; i++) put(trend[i] ?? -1);
    }
    put(age);
    put(minute);
    put(now);
    put(offline ? 1 : 0);
    for (const text of [title, lines[0] ?? '', lines[1] ?? '', lines[2] ?? '']) {
      for (let i = 0; i < 24; i++) this.#bytes[at++] = i < 23 ? text.charCodeAt(i) || 0 : 0;
    }
  }

  draw(now) {
    this.brightness = run(this.#memory, this.#words, DRAW, [SCREEN, FRAME, now]) & 255;
    return this.frame;
  }

  pixel(x, y) {
    return (this.frame[(y >> 3) * WIDTH + x] >> (y & 7)) & 1;
  }
}
