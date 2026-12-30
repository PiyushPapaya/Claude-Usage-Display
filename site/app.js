import { HEIGHT, Simulator, WIDTH } from './simulator.js';
import { session, week } from './samples.js';

const $ = (id) => document.getElementById(id);

function paint(canvas, simulator) {
  const context = canvas.getContext('2d');
  const size = canvas.width / WIDTH;
  const lit = size < 8 ? size : size - 1; // The gaps between the pixels, where there is room for them.
  context.clearRect(0, 0, canvas.width, canvas.height);
  // A real OLED at its lowest setting is still readable in the dark, on a web page it would not be.
  context.fillStyle = `rgb(222 240 255 / ${simulator.brightness > 100 ? 1 : simulator.brightness > 5 ? 0.7 : 0.55})`;
  for (let y = 0; y < HEIGHT; y++) {
    for (let x = 0; x < WIDTH; x++) {
      if (simulator.pixel(x, y)) context.fillRect(x * size, y * size, lit, lit);
    }
  }
}

// ---------------------------------------------------------------- the simulated display

const screen = $('screen');
let simulator = new Simulator();
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let clock = 0; // Time on the device in ms. It stands still while paused.
let last = performance.now();
let paused = false;

const duration = (minutes) => (minutes >= 60 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${minutes} min`);

function update() {
  const [used, usedWeek, reset] = ['session', 'week', 'reset'].map((id) => Number($(id).value));
  $('session-out').textContent = `${used}%`;
  $('week-out').textContent = `${usedWeek}%`;
  $('reset-out').textContent = duration(reset);
  $('reset').setAttribute('aria-valuetext', duration(reset));
  const situation = document.querySelector('[name=situation]:checked').value;
  const numbers = { limits: [session(used, Math.min(reset * 60 + 59, 5 * 3600)), week(usedWeek)] };
  simulator.set({
    live: numbers,
    old: { ...numbers, age: 2 * 3600 },
    offline: { ...numbers, age: 14 * 60, offline: true },
    none: {},
  }[situation], clock);
  screen.setAttribute('aria-label', situation === 'none' ? 'Simulated display: waiting for the first numbers'
    : `Simulated display: session ${used}%, resets in ${duration(reset)}, week ${usedWeek}%`);
  if (paused) redraw();
}

function redraw() {
  simulator.draw(clock);
  paint(screen, simulator);
}

function frame(now) {
  if (!paused) {
    clock += Math.min(now - last, 100);
    redraw();
  }
  last = now;
  requestAnimationFrame(frame);
}

function setPaused(value) {
  paused = value;
  $('pause').textContent = paused ? 'Play' : 'Pause';
  $('pause').setAttribute('aria-pressed', paused);
}

// Someone who moves a slider wants to see its page, not wait for it. A restarted device begins with the session.
function turnTo(page) {
  simulator = new Simulator();
  clock = 0;
  update();
  const end = page * 8000 + 1000;
  while (clock < end) {
    simulator.draw(clock);
    clock += 250;
  }
  redraw();
}

document.querySelector('.controls').addEventListener('input', ({ target }) => {
  if (target.type === 'range' && document.querySelector('[name=situation]:checked').value === 'live') turnTo(target.id === 'week' ? 1 : 0);
  else update();
});
document.querySelector('.controls').addEventListener('submit', (event) => event.preventDefault());
$('pause').addEventListener('click', () => setPaused(!paused));
$('next').addEventListener('click', () => {
  // The device turns the page after eight seconds, so let them pass.
  clock += 8000;
  redraw();
  if (paused) {
    clock += 400; // Past the sliding.
    redraw();
  }
});

update();
for (; clock < 1000; clock += 50) simulator.draw(clock); // Lets the bar reach its value.
redraw();
setPaused(still);
requestAnimationFrame(frame);

// ---------------------------------------------------------------- the pictures further down

const shots = {
  week: [{ limits: [session(42, 133 * 60), week(68)] }, 10000],
  trend: [{ limits: [session(42, 133 * 60), week(68)] }, 18000],
  alarm: [{ limits: [session(96, 47 * 60), week(68)] }, 12000],
  quiet: [{ limits: [session(42, 3 * 3600), week(68)], age: 2 * 3600 }, 121000],
};
for (const canvas of document.querySelectorAll('[data-shot]')) {
  const [data, until] = shots[canvas.dataset.shot];
  const shot = new Simulator();
  shot.set(data);
  for (let at = 0; at <= until; at += 500) shot.draw(at);
  paint(canvas, shot);
}

// ---------------------------------------------------------------- setup

$('copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('commands').textContent);
    $('copy').textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren($('commands')); // Ready for Ctrl+C.
    $('copy').textContent = 'Selected';
  }
  setTimeout(() => { $('copy').textContent = 'Copy'; }, 2000);
});


$('flash-load').addEventListener('click', async (event) => {
  const note = $('flash-note');
  if (!('serial' in navigator)) {
    note.textContent = 'This browser cannot talk to USB devices. Please open this page in Chrome or Edge on a computer.';
    return;
  }
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const manifest = await fetch('firmware/manifest.json');
    if (!manifest.ok) throw new Error('no firmware');
    await import('https://unpkg.com/esp-web-tools@10.5.2/dist/web/install-button.js?module');
    const installer = document.createElement('esp-web-install-button');
    installer.setAttribute('manifest', 'firmware/manifest.json');
    installer.innerHTML = '<button slot="activate" type="button" class="btn main">Install the firmware</button>';
    $('flash').replaceChildren(installer);
    installer.firstElementChild.focus();
  } catch {
    button.disabled = false;
    note.textContent = 'The installer could not be loaded. Try again later or use the Arduino IDE.';
  }
});
