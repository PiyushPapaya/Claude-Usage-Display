# Architecture

| File | Job |
| --- | --- |
| `usage_display.py` | Status line command, server and setup, using only Python's standard library |
| `dashboard.html` | The page in the browser |
| `claude_usage_display/claude_usage_display.ino` | WiFi, setup on the phone, finding the computer, fetching the numbers |
| `claude_usage_display/screen.cpp` | Draws every screen into a buffer of 1024 bytes |
| `site/` | The website with the simulator |
| `tools/` | Scripts that build the simulator, the firmware, the pictures and the wiring diagram |

## From Claude Code to the server

Claude Code runs the status line command after each answer and passes it JSON. The part used here is `rate_limits` with the windows `five_hour`
and `seven_day`, each with a percentage and a reset time. Either window can be missing. The
[documentation of the status line](https://code.claude.com/docs/en/statusline) describes the format.

An open session that is idle sends its old numbers again and again. The script compares the API time of each session with the last one it saw and
ignores a message without new API time. For this it remembers the ids of the last 20 sessions.

These files are in `~/.claude-usage-display`:

| File | Content |
| --- | --- |
| `config.json` | Pairing code and your old status line |
| `state.json` | Numbers of the last 7 days with their times |
| `run.json` | Port and stop key of the running server |
| `server.log` | Messages of the server |

## From the server to the display

The server listens on port 8377.

| Request | Answer |
| --- | --- |
| UDP broadcast `usage-display?` | `usage-display 2 8377` |
| `GET /usage` | The numbers as JSON. Other devices send the pairing code in the header `X-Pairing-Code`. |
| `GET /health` | The version of the format, without numbers |
| `GET /` | The page for the browser |

`/usage` looks like this, with made-up numbers and shortened trends:

```json
{
  "v": 2,
  "age": 12,
  "five_hour": { "pct": 42, "resets_in": 7980, "projected": 76, "trend": [-1, 0, 4, 42] },
  "seven_day": { "pct": 68, "resets_in": 207360, "projected": 103, "trend": [70, 78, 2, 68] },
  "minute": 845
}
```

Times are in seconds, so the display can count down without asking. `trend` has 48 points, and -1 means that nothing is known for that time.
`minute` is the time of day and lets the display dim at night.

`projected` assumes that you go on at the average pace of this window. It is `null` in the first hour of a session and on the first day of a
week, because a few percent would lead to wild numbers there.

The server refuses requests with a foreign `Host` header, which stops websites from reading the numbers through your browser.

## The simulator

`screen.cpp` knows nothing about WiFi or Arduino. `tools/build-simulator.mjs` compiles it with the compiler for the ESP32-C3, which is a RISC-V
chip, and stores the machine code in `site/firmware.js`. `site/simulator.js` is an interpreter for these instructions. It calls the same `draw`
function as the real display and paints the buffer on a canvas.

The automatic tests compile the file again and compare the screens, so the website cannot fall behind the firmware.
