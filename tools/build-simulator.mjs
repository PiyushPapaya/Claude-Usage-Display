// Compiles claude_usage_display/screen.cpp for the simulator on the website:
//
//     node tools/build-simulator.mjs
//
// The compiler is the one for the ESP32-C3 (RISC-V) that comes with the ESP32 core of arduino-cli.
// The result, site/firmware.js, is committed.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const root = join(import.meta.dirname, '..');
const target = join(root, 'site/firmware.js');
const BASE = 0x1000;

const data = execFileSync('arduino-cli', ['config', 'get', 'directories.data'], { encoding: 'utf8' }).trim();
const tools = join(data, 'packages/esp32/tools/esp-rv32');
const bin = join(tools, readdirSync(tools).sort().at(-1), 'bin/riscv32-esp-elf-');

const out = mkdtempSync(join(tmpdir(), 'screen-'));
try {
  execFileSync(`${bin}g++`, [
    '-march=rv32im', '-mabi=ilp32', '-Os', '-std=c++17', '-Wall', '-Wextra', '-fno-exceptions', '-fno-rtti',
    // The C library is built with compressed instructions, which the simulator does not know. So do without it.
    '-nostdlib', '-fno-tree-loop-distribute-patterns', '-msmall-data-limit=0',
    `-Wl,-Ttext=0x${BASE.toString(16)},-e,draw,--gc-sections,--build-id=none,-z,max-page-size=16,-no-warn-rwx-segments`,
    'screen.cpp', '-o', join(out, 'screen.elf'),
  ], { cwd: join(root, 'claude_usage_display'), stdio: 'inherit' });
  execFileSync(`${bin}objcopy`, ['-O', 'binary', join(out, 'screen.elf'), join(out, 'screen.bin')]);
  const symbols = execFileSync(`${bin}nm`, [join(out, 'screen.elf')], { encoding: 'utf8' });
  const address = (name) => parseInt(symbols.match(new RegExp(`^([0-9a-f]+) . ${name}$`, 'm'))[1], 16);
  const code = readFileSync(join(out, 'screen.bin')).toString('base64').match(/.{1,110}/g);
  const text = `// Made from claude_usage_display/screen.cpp by tools/build-simulator.mjs. Do not edit.
export const BASE = ${BASE};
export const DRAW = ${address('draw')};
export const END = ${address('_end')};
export const CODE = \`
${code.join('\n')}\`;
`;
  writeFileSync(target, text);
  console.log(`site/firmware.js: ${address('_end') - BASE} bytes of machine code and data`);
} finally {
  rmSync(out, { recursive: true });
}
