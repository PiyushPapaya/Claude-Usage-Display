// Everything the display shows. This file and screen.cpp know nothing about Arduino, WiFi or the
// OLED driver, so the simulator on the website runs the very same code.
#pragma once
#include <stdint.h>

enum { SESSION, WEEK, TREND, PAGES };
const int TREND_POINTS = 48;

// Only 32-bit numbers and text, in a fixed order: site/simulator.js writes into this struct.
struct Limit {
  int32_t pct = -1;        // -1: unknown
  int32_t resetsIn = 0;    // seconds, counted from receivedMs
  int32_t projected = -1;  // percent at the end of the window, -1: too early to say
  int32_t trend[TREND_POINTS] = {};  // oldest first, -1: unknown
};

struct Screen {
  Limit limit[2];          // SESSION, WEEK
  int32_t age = 0;         // seconds since Claude Code last sent numbers, counted from receivedMs
  int32_t minute = 720;    // of the day
  uint32_t receivedMs = 0;
  int32_t offline = 0;     // the computer does not answer
  char title[24] = "";     // If set, this message is shown instead of the numbers.
  char lines[3][24] = {};

  // Used by draw() only.
  uint32_t lastMs = 0, pageMs = 0, slideMs = 0, alarmMs = 0;
  int32_t page = SESSION, before = SESSION;
  int32_t level[2] = {0, 0};
  int32_t bar[2] = {0, 0};
};

// Draws one frame. `frame` has 1024 bytes in the order of U8g2's buffer: 8 rows of 128 bytes,
// each byte is 8 pixels from top to bottom. Returns the brightness, 0 to 255.
extern "C" uint8_t draw(Screen& s, uint8_t* frame, uint32_t ms);
