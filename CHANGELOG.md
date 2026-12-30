# Changelog

All notable changes to this project are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/).

## 2.0.0 (not released yet)

A new start. Version 1 read the login token of Claude Code and called an undocumented address of Anthropic with it. Version 2 takes
the numbers from the status line, which is documented and needs no token.

### Switching from version 1

1. Do not run the old `stop.bat`. It ends every Claude Code session on the computer. To stop the old server, end the `pythonw.exe` or
   `python` process that runs `server.py`, or restart the computer.
2. If you set up the systemd unit, remove it: `sudo systemctl disable --now claude-usage`.
3. Get the new version and run `python usage_display.py setup --autostart`.
4. Flash the display again. Version 1 firmware does not understand the new server.
5. Delete what is left of the old version if you like: `secrets.h`, `server.log`, `server.pid`, `usage_history.json`. The old history is not
   used, because it has no timestamps.

### Added

- `usage_display.py` with `setup`, `start`, `stop`, `status` and `uninstall`, and autostart as an option. It needs no packages.
- WiFi and the pairing code are entered on a phone. The display finds the computer by itself.
- ESP32 as a second board. SH1106 or SSD1306 is chosen during setup.
- Warnings at 80% and 95%, a quiet screen when nothing is going on, dimming at night, and protection against burn-in.
- A website with a simulator that runs the display's own drawing code, and an installer for the firmware.

### Changed

- The trends cover 5 hours and 7 days of real time.
- A projection only appears after one hour of a session or one day of a week.
- The countdown runs on the display. The numbers are much larger.
- Other devices need a pairing code. Requests with foreign host names are refused.
- The dashboard has a new design, made to be read from a distance.

### Removed

- Everything that read the login: the OAuth request, the token refresh that sent `claude -p hi`, `/raw` and `/refresh`.
- The pages for single models and extra usage. There is no documented source for them.
- `start.bat`, `stop.bat`, `run.sh`, the systemd unit and `secrets.h`.
- Docker. The status line runs on the same computer as Claude Code, so a container only adds steps.
- The pixel figure. It was modelled on Anthropic's mascot, and their trademark guidelines require permission for that.

## 1.x

### Added
- Web dashboard at `/` — theme-aware (auto/light/dark), live bars, sparklines,
  per-model breakdown, and connection status, mirroring the OLED.
- Environment-variable configuration: `USAGE_HOST`, `USAGE_PORT`,
  `USAGE_CACHE_TTL`, `USAGE_CACHE_TTL_ERR`, `USAGE_TREND_MAX`,
  `CLAUDE_CREDENTIALS_PATH`, `USAGE_EXPOSE_RAW`.
- Locale support for reset labels: `DISPLAY_LOCALE` (en/de) and `WEEKDAY_LABELS`.
- Firmware: SSD1306 support alongside SH1106 (`OLED_SSD1306`), configurable I2C
  pins (`OLED_SDA`/`OLED_SCL`), display brightness (`OLED_CONTRAST`), and
  optional captive-portal WiFi setup (`USE_WIFI_MANAGER`).
- Cross-platform tooling: `run.sh`, systemd unit, Dockerfile, `.dockerignore`.
- GitHub Actions CI: ruff + pytest for the server, arduino-cli compile for the
  firmware.
- Test suite for the pure server helpers.
- `pyproject.toml`, `LICENSE` (MIT), `.gitattributes`, richer README.

### Changed
- Weekday reset labels now default to English (were hardcoded German).
- `/health` no longer blocks while an upstream fetch is in flight, and reports
  `last_token_refresh_ago_sec`.

### Security
- `/raw` (unfiltered upstream payload, includes account info) is disabled by
  default and localhost-only when enabled via `USAGE_EXPOSE_RAW=1`.
- Optional `USAGE_TOKEN` shared secret gates `/usage` and `/refresh` (via
  `X-Usage-Token` header or `?token=`), so usage can't be scraped by other LAN
  devices. Loopback is exempt; the ESP and dashboard forward the token.

### Fixed
- Cache lock is no longer held across the network fetch, so `/health` stays
  instant and concurrent `/usage` requests don't serialize or stampede upstream.
