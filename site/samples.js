// Sample data for the simulator, made up. The curves only have to look like a normal day and week.
import { TREND_POINTS } from './simulator.js';

const HOUR = 3600;
const DAY = 24 * HOUR;

// Use grows in steps while someone works and rests in between. `last` was the window before.
function trend(pct, share, last, rests) {
  const start = Math.round(TREND_POINTS * (1 - share));
  return Array.from({ length: TREND_POINTS }, (_, i) => {
    if (i < start) return Math.round(last * (0.75 + 0.25 * (i / Math.max(1, start))));
    const t = (i - start + 1) / (TREND_POINTS - start);
    const steps = Math.floor(t * rests) + Math.min(1, (t * rests % 1) * 1.8);
    return Math.round(pct * Math.min(1, steps / rests));
  });
}

function limit(pct, resetsIn, length, enough, last, rests) {
  const passed = length - resetsIn;
  const projected = passed >= enough && resetsIn > 0 && pct < 100 ? Math.min(999, Math.round(pct * length / passed)) : null;
  return { pct, resetsIn, projected, trend: trend(pct, passed / length, last, rests) };
}

export const session = (pct, resetsIn) => limit(pct, resetsIn, 5 * HOUR, HOUR, 61, 3);
export const week = (pct, resetsIn = 2.4 * DAY) => limit(pct, resetsIn, 7 * DAY, DAY, 78, 5);
