<p align="center"><img src="site/logo.svg" width="96" height="96" alt=""></p>
<h1 align="center">Claude Usage Display</h1>

<p align="center">
  <b>A small display on your desk that shows how much of your Claude limits is used and when they reset.</b><br>
  An ESP8266, a 128×64 OLED and four wires. It never touches your Claude login.
</p>

<p align="center">
  <a href="https://github.com/PiyushPapaya/Claude-Usage-Display/actions/workflows/ci.yml"><img alt="Tests" src="https://github.com/PiyushPapaya/Claude-Usage-Display/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="ESP8266 and ESP32" src="https://img.shields.io/badge/board-ESP8266%20%7C%20ESP32-17418f">
  <img alt="SH1106 and SSD1306" src="https://img.shields.io/badge/display-SH1106%20%7C%20SSD1306-17418f">
  <img alt="Python 3.9 or newer, no packages" src="https://img.shields.io/badge/python-3.9%2B%2C%20no%20packages-1c7a43">
</p>

<p align="center">
  <a href="https://piyushpapaya.github.io/Claude-Usage-Display/"><b>Try it in the browser</b></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-it-shows">What it shows</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="#similar-projects">Comparison</a> ·
  <a href="#questions">Questions</a>
</p>

![The display turns from the session page to the week and the trend, then the session passes 95 percent and the screen flashes](docs/demo.gif)

<sub>Made with the simulator and sample data. The simulator runs the display's own drawing code.</sub>

<!-- PHOTO: put a picture of the real device here, for example docs/device.jpg -->

Claude Code tells you about your limits when you type `/usage`. This puts the same two numbers where you can see them while you
work, and warns you before you run into a limit. If you do not want to build anything, the numbers are also on a page in your browser.

## What it shows

![Six screens: session, week, trend, above 95 percent, computer not found, quiet](docs/pages.gif)

- The session (5 hours) and the week (7 days), with a countdown to the reset.
- `end ~75%`: where you land if you go on at this window's average pace. It appears after one hour of a session or one day of a week.
- The course of the last 5 hours and the last 7 days.
- A bright title from 80%. At 95% the screen flashes for ten seconds and stays on that page.
- After 30 minutes without news from Claude Code, only a small dark line that wanders around to spare the OLED. It dims from 22:00 to 7:00.
- In the browser also a mark on each bar: where you would be if you used the limit evenly.
- How old the numbers are, or that the computer does not answer.

The page in the browser:

![Dashboard with two large numbers: session 42 percent, week 84 percent](site/dashboard.png)

## Quick start

You need Python 3.9 or newer and [Claude Code](https://claude.com/claude-code) in the terminal, with a Pro, Max or Ultra plan.

**1. On the computer.** There is nothing to install with pip. On macOS and Linux write `python3`.

```bash
git clone https://github.com/PiyushPapaya/Claude-Usage-Display.git
cd Claude-Usage-Display
python usage_display.py setup --autostart
```

This sets a [status line](https://code.claude.com/docs/en/statusline) in Claude Code, starts a small server and prints a pairing code.
A status line you already have is kept and still shown. Without `--autostart` you start the server yourself. Keep the folder where it is.
If Windows asks about the network, allow access, or the display cannot reach the computer.

After the next answer in Claude Code the numbers are at <http://localhost:8377>.

**2. Wire it up.**

![Wiring: GND to GND, VCC to 3V3, SCL to D1, SDA to D2](site/wiring.svg)

| Part | Price | On an ESP32 instead |
| --- | --- | --- |
| [NodeMCU v3 with ESP8266](https://www.berrybase.de/search?search=nodemcu+esp8266) | €3.90 | any board with the classic ESP32 |
| [1.3 inch OLED, 128×64, I2C](https://www.berrybase.de/search?search=oled+1.3) | €6.90 | SDA to GPIO 21, SCL to GPIO 22 |
| 4 jumper wires, a USB data cable | | |

<sub>Prices at BerryBase on 30 December 2026, without shipping. Some displays speak SPI and I2C: make sure yours is set to I2C.</sub>

**3. Flash it.** Open [the website](https://piyushpapaya.github.io/Claude-Usage-Display/#setup) in Chrome or Edge and press the button there.
This way has not been tested with a real board yet. The [Arduino IDE](#flash-with-the-arduino-ide) works too.

**4. Connect it.** The display shows a WiFi name and a password. Join that network with your phone, open `192.168.4.1`, choose your
WiFi and enter the pairing code. The display then looks for the computer by itself. If the picture is shifted by two pixels, tick
the box for the SSD1306.

To change any of this later, hold the FLASH button (BOOT on an ESP32) for three seconds.

<a id="flash-with-the-arduino-ide"></a>
<details>
<summary>Flash with the Arduino IDE</summary>

1. Add the board package: *File, Preferences, Additional boards manager URLs*
   - ESP8266: `https://arduino.esp8266.com/stable/package_esp8266com_index.json`
   - ESP32: `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
2. Install the libraries U8g2, ArduinoJson and WiFiManager (by tzapu).
3. Open `claude_usage_display/claude_usage_display.ino`, choose *NodeMCU 1.0* or *ESP32 Dev Module*, and upload.

There is nothing to fill in before you compile. The versions used here are in [.github/setup-arduino.sh](.github/setup-arduino.sh).

</details>

## Commands

| | |
| --- | --- |
| `python usage_display.py setup` | Connect to Claude Code and start the server. `--autostart` also starts it at login. |
| `python usage_display.py status` | What is running, the pairing code and the numbers |
| `python usage_display.py start`, `stop` | Start or stop the server |
| `python usage_display.py uninstall` | Stop, restore your old status line, delete the saved numbers |

Setup makes a backup of `settings.json` first and changes only the `statusLine` entry. The backup stays when you uninstall.

## How it works

```mermaid
flowchart LR
  C[Claude Code] -->|status line| S[usage_display.py<br>on your computer]
  S -->|WiFi| D[Display]
  S --> B[Page in your browser]
```

Claude Code runs the status line command after each answer and passes it a JSON message. For Pro, Max and Ultra plans it contains
`rate_limits`, with the used percentage and the reset time of both windows. The command saves them, runs your own status line if you
have one, and ends. The server is a separate process that reads the saved numbers. The display asks for them every ten seconds.

The display finds the computer with a broadcast in the local network, so nothing breaks when the router hands out a new address.

[screen.cpp](claude_usage_display/screen.cpp) draws everything and knows nothing about WiFi or Arduino. For the simulator it is compiled
with the ESP32-C3 compiler, and [simulator.js](site/simulator.js) executes those RISC-V instructions in the browser. That way the
drawing code exists only once.

## Privacy

- It does not read your Claude credentials, contact Anthropic or use any of your limit.
- The numbers are in `~/.claude-usage-display` on your computer: percentages, times, and the ids of the last 20 sessions, which it needs
  to tell new numbers from old ones. Uninstalling deletes them.
- Inside your network the data travels over plain HTTP. Other devices need the pairing code, and ten wrong codes in a minute lock an
  address out. Somebody in your network who records the traffic, or answers the display's search in place of your computer, could still
  get the code and with it the percentages. The code opens nothing else. Typing in the address during setup turns the search off.
- The website needs no account and has no tracking. Only its installer button loads something from elsewhere, ESP Web Tools from unpkg.com.

## Good to know

- New numbers only come with an answer in Claude Code in the terminal. Use on the web or on your phone shows up with the next one.
- Limits per model and extra usage are not shown, because Claude Code does not pass them on.
- `disableAllHooks` in the settings of Claude Code turns status lines off, and this with it.
- WiFi networks that keep devices apart, as guest networks often do, do not work.
- Version 2 compiles for both boards and both displays, but it has not run on a real device yet. The server was tested on Windows and Linux.
  If you build one, [tell us how it went](https://github.com/PiyushPapaya/Claude-Usage-Display/issues).

## Similar projects

The idea is not new, and another project may suit you better. This table comes from reading their documentation on 30 December 2026; we did not run them.

| | This one | [Clawdmeter](https://github.com/HermannBjorgvin/Clawdmeter) | [claude-usage-display](https://github.com/JonLaRue/claude-usage-display) | [ClawdBuddy](https://github.com/eriknurgulde/ClawdBuddy) | [Claude-usage-monitor](https://github.com/gokulraj381/Claude-usage-monitor) | [clawdmeter-web](https://github.com/vin100time/clawdmeter-web) |
| --- | --- | --- | --- | --- | --- | --- |
| Hardware | ESP8266 or ESP32, OLED 128×64 | Many ESP32 boards with colour screens | ESP32-S3 with a colour AMOLED | ESP32, OLED 128×64 | ESP32-C3, OLED 128×64 | ESP32, OLED 128×64 |
| Numbers from | Status line | Your login token | Status line | Status line | A login token stored on the device | Your login token |
| Updates without Claude Code running | No | Yes | No | No | Yes | Yes |
| Try it in the browser | Yes | No, a simulator for developers | No | Runs as a window on the PC | No | Has a web page for your own data |
| Also does | | Shows what Claude is doing, desktop app, buttons | Session details, help page | Shows what Claude is doing, clock, weather, air quality | Telegram alerts | Bar above the Windows taskbar, limits per model |

Take Clawdmeter if you want a colour screen and a finished app, and ClawdBuddy if you want a character that acts out what Claude is doing.
Take this one if you want the cheapest parts, or prefer that nothing reads your login.
[Tell us](https://github.com/PiyushPapaya/Claude-Usage-Display/issues) if something in the table is wrong or out of date.

## Questions

**Is this allowed?** Anthropic documents the status line and the limits in it. Its [terms](https://code.claude.com/docs/en/legal-and-compliance)
do not let developers collect or store Claude login tokens, which is why version 2 no longer reads them.

**Why does the display say "Waiting"?** The limits arrive with the first answer in a session. Ask Claude Code something, and check
`python usage_display.py status`. In a folder you have not trusted yet, Claude Code does not run status lines.

**The display says "Looking" and finds nothing.** Is the server running, are both in the same network, and does the firewall let Python
through? You can type in the address of the computer during setup, `status` shows it.

**I use several Claude config folders.** Run `setup` with `CLAUDE_CONFIG_DIR` set to the one you want.

**I used version 1.** The [changelog](CHANGELOG.md) says how to switch.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) has the commands for tests, simulator and firmware. To draw for the same kind of display, try
[OLED Display Studio](https://github.com/PiyushPapaya/OLED-Display-Studio).

## Licence

[MIT](LICENSE) © PiyushPapaya. [NOTICE](NOTICE) names the work of others in here.

This is an independent project. It is not affiliated with or endorsed by Anthropic. Claude is a trademark of Anthropic.
