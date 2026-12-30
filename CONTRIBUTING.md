# Contributing

Bug reports, corrections, photos of finished devices and pull requests are welcome. The tests need no hardware and no Claude account. They work in
temporary folders and do not touch your own Claude Code settings.

| What you change | Where it is | How to check it |
| --- | --- | --- |
| Server, status line, setup | `usage_display.py` | `python -m unittest discover tests` and `uvx ruff@0.17.8 check .` |
| Page in the browser | `dashboard.html` | Look at it in light and dark, on a wide and a narrow window |
| Screens of the display | `claude_usage_display/screen.cpp` | `node tools/build-simulator.mjs`, then `node --test tests/simulator.test.mjs` |
| WiFi, setup on the phone, fetching | `claude_usage_display/claude_usage_display.ino` | `tools/build-firmware.sh`, and a real board if you have one |
| Website | `site/` | `python -m http.server -d site` |
| Texts and links | `README.md`, `docs/`, `site/index.html` | `node tools/check-links.mjs` |

`.github/setup-arduino.sh` installs the board packages and libraries for arduino-cli. The simulator needs the ESP32 package as well, because its
compiler is in there. The scripts run with Node.js 24.

If you change `screen.cpp`, commit the new `site/firmware.js` too, and run `node tools/media.mjs` to renew the pictures in `docs/`.

Two rules keep the project what it is. The server uses only Python's standard library, and nothing in here reads Claude credentials or calls
undocumented addresses.

Please write in the pull request what you tested and whether it ran on a real board. [docs/architecture.md](docs/architecture.md) explains how the
parts work together.
