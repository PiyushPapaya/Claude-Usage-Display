# Changelog

## 2.0.0 (not released yet)

Version 1 read the login token of Claude Code and used it to call an undocumented Anthropic address. Version 2 gets the numbers from the status
line of Claude Code, which is documented and needs no token.

### Switching from version 1

1. Do not run the old `stop.bat`, because it ends every Claude Code session on the computer. To stop the old server, end the `pythonw.exe` or
   `python` process that runs `server.py`, or restart the computer.
2. If you set up the systemd unit, remove it with `sudo systemctl disable --now claude-usage`.
3. Get the new version and run `python usage_display.py setup --autostart`.
4. Flash the display again. The old firmware does not understand the new server.
5. You can delete `secrets.h`, `server.log`, `server.pid` and `usage_history.json`. The old history has no times in it, so version 2 cannot use it.

### Added

- `usage_display.py` with the commands `setup`, `start`, `stop`, `status` and `uninstall`. It needs no packages and can start when you log in.
- You enter the WiFi and the pairing code on a phone, and the display finds the computer by itself.
- ESP32 boards work too. You choose between SH1106 and SSD1306 during setup.
- The display warns at 80% and 95%. It goes dark when nothing happens, dims at night and moves the picture a little against burn-in.
- A website with a simulator that runs the display's own drawing code, and an installer for the firmware.

### Changed

- The trends cover the last 5 hours and the last 7 days. Before, the week showed about three hours.
- The projection appears after one hour of a session or one day of a week.
- The countdown runs on the display, and the numbers are much larger.
- Other devices need a pairing code. The server refuses requests with foreign host names.
- The page in the browser is new. You can read it from across the room, and it shows whether you use the limit faster than evenly.

### Removed

- Everything that used the login: the OAuth request, the token refresh that sent `claude -p hi`, `/raw` and `/refresh`.
- The pages for single models and extra usage, because no documented source has these numbers.
- `start.bat`, `stop.bat`, `run.sh`, the systemd unit and `secrets.h`.
- Docker. The status line has to run on the same computer as Claude Code, so a container only added steps.
- The pixel figure. It was modelled on Anthropic's mascot, and their trademark guidelines ask for permission.

## 1.x

### Added

- Web dashboard at `/` with light and dark theme, bars, small charts, a breakdown per model and the connection status.
- Settings through environment variables: `USAGE_HOST`, `USAGE_PORT`, `USAGE_CACHE_TTL`, `USAGE_CACHE_TTL_ERR`, `USAGE_TREND_MAX`,
  `CLAUDE_CREDENTIALS_PATH`, `USAGE_EXPOSE_RAW`.
- German and English reset labels with `DISPLAY_LOCALE` and `WEEKDAY_LABELS`.
- Firmware: SSD1306 next to SH1106 (`OLED_SSD1306`), other I2C pins (`OLED_SDA`, `OLED_SCL`), brightness (`OLED_CONTRAST`) and optional WiFi
  setup on a phone (`USE_WIFI_MANAGER`).
- `run.sh`, a systemd unit, a Dockerfile and `.dockerignore`.
- GitHub Actions that run ruff and pytest for the server and compile the firmware with arduino-cli.
- Tests for the helper functions of the server.
- `pyproject.toml`, the MIT `LICENSE`, `.gitattributes` and a longer README.

### Changed

- Weekday labels are in English by default. They were always German before.
- `/health` answers while the server is fetching new numbers, and reports `last_token_refresh_ago_sec`.

### Security

- `/raw` returns the unfiltered answer with account information. It is off by default, and `USAGE_EXPOSE_RAW=1` turns it on for the same computer
  only.
- An optional shared secret, `USAGE_TOKEN`, protects `/usage` and `/refresh`. Clients send it in the `X-Usage-Token` header or as `?token=`. The
  same computer does not need it, and the ESP and the dashboard send it along.

### Fixed

- The server no longer holds its cache lock while it fetches from the network. `/health` answers at once, and several `/usage` requests at the same
  time do not wait for each other or cause extra fetches.
