#include "screen.h"
#include "font.h"

static const uint32_t PAGE_MS = 8000, SLIDE_MS = 350, ALARM_MS = 10000;
static const int32_t OLD_S = 10 * 60, QUIET_S = 30 * 60;
static const int WARN_PCT = 80, ALARM_PCT = 95;
static const int NIGHT_FROM = 22 * 60, NIGHT_TO = 7 * 60;
static const uint8_t BRIGHT = 160, DIM = 10, QUIET = 1;

// ---------------------------------------------------------------- pixels

static uint8_t* fb;
static int originX, originY;

static void box(int x, int y, int w, int h, bool on = true) {
  x += originX;
  y += originY;
  for (int j = y < 0 ? 0 : y; j < y + h && j < 64; j++) {
    for (int i = x < 0 ? 0 : x; i < x + w && i < 128; i++) {
      uint8_t& cell = fb[(j >> 3) * 128 + i];
      uint8_t bit = 1 << (j & 7);
      cell = on ? cell | bit : cell & ~bit;
    }
  }
}

static int length(const char* text) {
  int n = 0;
  while (text[n]) n++;
  return n;
}

static int width(const char* text, int scale = 1) {
  int n = length(text);
  return n ? (n * 6 - 1) * scale : 0;
}

static void print(int x, int y, const char* text, int scale = 1, bool on = true) {
  for (; *text; text++, x += 6 * scale) {
    int c = *text < 32 || *text > 126 ? '?' - 32 : *text - 32;
    for (int i = 0; i < 5; i++)
      for (int j = 0; j < 8; j++)
        if (FONT[c][i] >> j & 1) box(x + i * scale, y + j * scale, scale, scale, on);
  }
}

// ---------------------------------------------------------------- text

struct Text {
  char at[24];
  int n = 0;
  Text() { at[0] = 0; }
  Text& add(const char* s) {
    while (*s && n < 23) at[n++] = *s++;
    at[n] = 0;
    return *this;
  }
  Text& add(int value, int digits = 1) {
    char reversed[12];
    int k = 0;
    for (; value > 0 || k < digits; value /= 10) reversed[k++] = '0' + value % 10;
    while (k && n < 23) at[n++] = reversed[--k];
    at[n] = 0;
    return *this;
  }
};

// At most five characters: 3d4h, 2:07, 59m, 45s.
static Text duration(int s) {
  Text t;
  if (s >= 86400) t.add(s / 86400).add("d").add(s % 86400 / 3600).add("h");
  else if (s >= 3600) t.add(s / 3600).add(":").add(s % 3600 / 60, 2);
  else if (s >= 60) t.add(s / 60).add("m");
  else t.add(s).add("s");
  return t;
}

static Text ago(int s) {
  Text t;
  if (s >= 86400) t.add(s / 86400).add("d");
  else if (s >= 3600) t.add(s / 3600).add("h");
  else t.add(s / 60).add("m");
  return t;
}

// ---------------------------------------------------------------- big digits

static const int DIGIT_W = 21, DIGIT_H = 36, STROKE = 6;

// Returns the width. Segments: 1 top, 2 upper right, 4 lower right, 8 bottom, 16 lower left,
// 32 upper left, 64 middle.
static int digit(int x, int y, int segments) {
  const int w = DIGIT_W, h = DIGIT_H, t = STROKE, half = (h + t) / 2;
  if (segments & 1) box(x, y, w, t);
  if (segments & 2) box(x + w - t, y, t, half);
  if (segments & 4) box(x + w - t, y + h - half, t, half);
  if (segments & 8) box(x, y + h - t, w, t);
  if (segments & 16) box(x, y + h - half, t, half);
  if (segments & 32) box(x, y, t, half);
  if (segments & 64) box(x, y + half - t, w, t);
  if (segments == 64) return w;
  for (int i = 0; i < 2; i++) {  // Round the four corners.
    int cut = 2 - i;
    box(x, y + i, cut, 1, false);
    box(x + w - cut, y + i, cut, 1, false);
    box(x, y + h - 1 - i, cut, 1, false);
    box(x + w - cut, y + h - 1 - i, cut, 1, false);
  }
  return w;
}

static int one(int x, int y) {
  box(x + 4, y, STROKE, DIGIT_H);
  box(x, y + 3, 4, STROKE - 1);
  box(x + 4, y, 1, 2, false);
  return 4 + STROKE;
}

static int number(int x, int y, int value) {
  static const uint8_t SEGMENTS[10] = {63, 6, 91, 79, 102, 109, 125, 7, 127, 111};
  int start = x;
  if (value < 0) {
    x += digit(x, y, 64) + 4;
    return x + digit(x, y, 64) - start;
  }
  Text t;
  t.add(value > 999 ? 999 : value);
  for (int i = 0; i < t.n; i++) {
    int d = t.at[i] - '0';
    x += (d == 1 ? one(x, y) : digit(x, y, SEGMENTS[d])) + 4;
  }
  return x - 4 - start;
}

// ---------------------------------------------------------------- state

static int32_t passed(const Screen& s, uint32_t ms) { return (ms - s.receivedMs) / 1000; }

static int32_t left(const Screen& s, int i, uint32_t ms) {
  int32_t rest = s.limit[i].resetsIn - passed(s, ms);
  return rest > 0 ? rest : 0;
}

// After its reset time a window is empty again, even if nobody has told us.
static int percent(const Screen& s, int i, uint32_t ms) {
  if (s.limit[i].pct < 0) return -1;
  return left(s, i, ms) ? s.limit[i].pct : 0;
}

static int levelOf(int pct) { return pct >= ALARM_PCT ? 2 : pct >= WARN_PCT ? 1 : 0; }

static bool wanted(const Screen& s, int page) {
  if (s.level[SESSION] == 2 || s.level[WEEK] == 2) return page != TREND && s.level[page] == 2;
  return page == TREND || s.limit[page].pct >= 0;
}

static void turnPages(Screen& s, uint32_t ms) {
  if (wanted(s, s.page) && ms - s.pageMs < PAGE_MS) return;
  int next = s.page;
  for (int i = 0; i < PAGES; i++) {
    next = (next + 1) % PAGES;
    if (wanted(s, next)) break;
  }
  s.pageMs = ms;
  if (next == s.page) return;
  s.before = s.page;
  s.page = next;
  s.slideMs = ms;
}

// ---------------------------------------------------------------- pages

static void limitPage(const Screen& s, int i, uint32_t ms) {
  static const char* const NAMES[2] = {"SESSION", "WEEK"};
  const int pct = percent(s, i, ms);
  const int32_t rest = left(s, i, ms), age = s.age + passed(s, ms);

  // Title. Every few seconds it makes room for what is wrong.
  Text title;
  if (s.offline && ms / 3000 % 2) title.add("COMPUTER NOT FOUND");
  else if (age >= OLD_S && ms / 3000 % 2) title.add("UPDATED ").add(ago(age).at).add(" AGO");
  else if (pct >= 100) title.add(NAMES[i]).add(" LIMIT REACHED");
  else if (s.level[i]) title.add(NAMES[i]).add(" ABOVE ").add(s.level[i] == 2 ? ALARM_PCT : WARN_PCT).add("%");
  else title.add(NAMES[i]);
  if (s.level[i]) box(0, 0, 127, 9);
  print(s.level[i] ? 1 : 0, 1, title.at, 1, !s.level[i]);

  int w = number(0, 12, pct);
  if (pct >= 0 && pct < 100) print(w + 3, 34, "%", 2);  // No room next to 100.

  if (pct >= 0 && rest) {
    print(74, 13, "resets in");
    const Text time = duration(rest);
    print(time.n > 4 ? 69 : 74, 24, time.at, 2);
    if (s.limit[i].projected >= 0) print(74, 42, Text().add("end ~").add(s.limit[i].projected).add("%").at);
  } else if (pct >= 0) {
    print(74, 13, "has reset");
  } else {
    print(74, 13, "no data");
  }

  box(0, 52, 127, 11);
  box(1, 53, 125, 9, false);
  box(2, 54, s.bar[i] * 123 / 1000, 7);
}

static void trendPage(const Screen& s, uint32_t ms) {
  static const char* const NAMES[2] = {"5h", "7d"};
  for (int i = 0; i < 2; i++) {
    const int top = i * 33, h = 30, pct = percent(s, i, ms);
    print(0, top + 1, NAMES[i], 2);
    if (pct >= 0) print(0, top + 21, Text().add(pct).add("%").at);
    for (int k = 0; k < TREND_POINTS; k++) {
      const int x = 30 + k * 2, value = s.limit[i].trend[k];
      box(x, top + h - 1, 1, 1);
      if (value < 0) continue;
      const int bar = 1 + (value > 100 ? 100 : value) * (h - 1) / 100;
      box(x, top + h - bar, 2, bar);
    }
  }
}

static void messagePage(const char* title, const char* a, const char* b, const char* c) {
  print((127 - width(title, 2)) / 2, 2, title, 2);
  const char* const lines[3] = {a, b, c};
  for (int i = 0; i < 3; i++) print((127 - width(lines[i])) / 2, 26 + i * 13, lines[i]);
}

// Nobody is using Claude Code: small, dark and never long in the same place.
static void quietPage(const Screen& s, uint32_t ms) {
  Text a, b;
  if (s.limit[SESSION].pct >= 0) a.add("5h ").add(percent(s, SESSION, ms)).add("%");
  if (s.limit[WEEK].pct >= 0) a.add(a.n ? "  7d " : "7d ").add(percent(s, WEEK, ms)).add("%");
  b.add(ago(s.age + passed(s, ms)).at).add(" ago");
  const uint32_t minute = ms / 60000;
  const int x = minute * 37 % (128 - width(a.at)), y = minute * 23 % 44;
  print(x, y, a.at);
  print(x, y + 11, b.at);
}

static void page(const Screen& s, int which, uint32_t ms) {
  if (which == TREND) trendPage(s, ms);
  else limitPage(s, which, ms);
}

uint8_t draw(Screen& s, uint8_t* frame, uint32_t ms) {
  fb = frame;
  for (int i = 0; i < 1024; i++) fb[i] = 0;
  // Moves the picture by a pixel every two minutes, so that the edges do not burn in.
  const int shiftX = ms / 120000 % 2, shiftY = ms / 240000 % 2;
  originX = shiftX;
  originY = shiftY;

  const uint32_t step = ms - s.lastMs;
  s.lastMs = ms;
  const int minute = (s.minute + passed(s, ms) / 60) % 1440;
  const uint8_t light = minute >= NIGHT_FROM || minute < NIGHT_TO ? DIM : BRIGHT;

  if (s.title[0]) {
    messagePage(s.title, s.lines[0], s.lines[1], s.lines[2]);
    return light;
  }
  if (s.limit[SESSION].pct < 0 && s.limit[WEEK].pct < 0) {
    messagePage("Waiting", "for the next answer", "in Claude Code", s.offline ? "(computer not found)" : "");
    return light;
  }

  for (int i = 0; i < 2; i++) {
    const int pct = percent(s, i, ms), level = levelOf(pct);
    if (level == 2 && s.level[i] < 2) s.alarmMs = ms | 1;
    s.level[i] = level;
    // The bar runs to its new value within a second.
    const int32_t goal = (pct < 0 ? 0 : pct > 100 ? 100 : pct) * 10, gap = goal - s.bar[i];
    const int32_t most = step > 1000 ? 1000 : step;
    s.bar[i] += gap > most ? most : gap < -most ? -most : gap;
  }

  // Close to a limit the countdown matters most while nobody can work, so stay awake for it.
  const bool alarm = s.level[SESSION] == 2 || s.level[WEEK] == 2;
  if (s.age + passed(s, ms) >= QUIET_S && !alarm) {
    quietPage(s, ms);
    return QUIET;
  }

  turnPages(s, ms);
  const uint32_t slide = ms - s.slideMs;
  if (s.before != s.page && slide < SLIDE_MS) {
    const int rest = SLIDE_MS - slide;
    const int x = 128 * rest / (int)SLIDE_MS * rest / (int)SLIDE_MS;  // Slows down at the end.
    originX = shiftX + x;
    page(s, s.page, ms);
    originX = shiftX + x - 128;
    page(s, s.before, ms);
  } else {
    s.before = s.page;
    page(s, s.page, ms);
  }

  // Flash for a few seconds when the last five percent begin.
  if (alarm && s.alarmMs && ms - s.alarmMs < ALARM_MS && ms / 500 % 2) {
    for (int i = 0; i < 1024; i++) fb[i] = ~fb[i];
  }
  return light;
}
