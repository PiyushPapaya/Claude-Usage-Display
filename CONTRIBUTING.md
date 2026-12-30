# Contributing

Bug reports, corrections and photos of finished devices are welcome.

| Part | Where | Check |
| --- | --- | --- |
| Server, status line, setup | `usage_display.py` | `python -m unittest discover tests` and `uvx ruff@0.17.8 check .` |
| Browser page | `dashboard.html` | Look at it, in light and dark, wide and narrow |
| What the display shows | `claude_usage_display/screen.cpp` | `node tools/build-simulator.mjs`, then `node --test tests/simulator.test.mjs` |
| WiFi, setup, fetching | `claude_usage_display/claude_usage_display.ino` | `tools/build-firmware.sh`, and a real board if you have one |
| Website | `site/` | `python -m http.server -d site` |

- The tests work in temporary folders and never touch your own Claude Code settings.
- After a change to `screen.cpp`, commit the new `site/firmware.js` too. `node tools/media.mjs` renews the pictures in `docs/`.
- `.github/setup-arduino.sh` installs the cores and libraries for arduino-cli. The simulator needs the ESP32 core, because its compiler is in there.
- The server uses only Python's standard library. Please keep it that way.
- Nothing in here may read Claude credentials or call undocumented endpoints.
- Say in the pull request what you tested, and whether it ran on hardware.
