<p align="center"><img src="site/logo.svg" width="96" height="96" alt=""></p>
<h1 align="center">Claude Usage Display</h1>

<p align="center">
  <b>A small display on your desk that shows how much of your Claude limits you have used and when they reset.</b><br>
  Free and open source, built from an ESP8266, an OLED and four wires.
</p>

<p align="center">
  <a href="https://github.com/PiyushPapaya/Claude-Usage-Display/actions/workflows/ci.yml"><img alt="Tests" src="https://github.com/PiyushPapaya/Claude-Usage-Display/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Python 3.9 or newer" src="https://img.shields.io/badge/python-%E2%89%A5%203.9-3776ab">
  <img alt="ESP8266 and ESP32" src="https://img.shields.io/badge/board-ESP8266%20%7C%20ESP32-17418f">
  <img alt="SH1106 and SSD1306" src="https://img.shields.io/badge/display-SH1106%20%7C%20SSD1306-17418f">
</p>

<p align="center">
  <a href="https://piyushpapaya.github.io/Claude-Usage-Display/">Try it in the browser</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-it-can-do">What it can do</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#similar-projects">Comparison</a> ·
  <a href="#privacy-and-safety">Privacy</a> ·
  <a href="#questions">Questions</a> ·
  <a href="#documentation">Documentation</a>
</p>

![The display turns from the session to the week and the trend. Then the session passes 95 percent and the screen flashes](docs/demo.gif)

<sub>Recorded from the simulator with sample data. The simulator runs the same drawing code as the real display.</sub>

<!-- PHOTO: put a picture of the real device here, for example docs/device.jpg -->

Claude Code shows your limits when you type `/usage`. In the middle of a long task you rarely do, and then the limit arrives as a
surprise. This display keeps both numbers next to your keyboard, counts down to the reset and lights up when you get close.

It answers questions like these at a glance:

- How much of this session is left?
- Can I start something big now, or should I wait for the reset at 14:17?
- Will the week last until Friday if I go on like this?

You can also skip the hardware. The same numbers are on a page in your browser, on the computer itself or on a phone.

## See it work

### On your desk

The display turns between the session, the week and a trend. It knows when the numbers are old, and it goes dark when you stop working.

![Six screens: session, week, trend, session above 95 percent, computer not found, and the quiet screen](docs/pages.gif)

### In the browser

This page is made to be read from across the room. The mark on each bar shows where you would be now if you used the limit evenly, so in this
picture the session is fine and the week is going too fast.

![Dashboard with two large numbers: session 42 percent, week 84 percent, each with a bar, the time until the reset and a chart](site/dashboard.png)

<sub>Both pictures show sample data. You can move the sliders yourself in the <a href="https://piyushpapaya.github.io/Claude-Usage-Display/">simulator</a>.</sub>

## What it can do

| | On the display | In the browser |
| --- | --- | --- |
| Session and week | Percent used and a countdown, one page each | Both at once, in large numbers |
| Pace | Where you land if you go on like this, for example `end ~76%` | The same as a sentence, and the mark for even use |
| History | The last 5 hours and the last 7 days | The same as larger charts |
| Close to a limit | A bright title from 80%. From 95% it flashes for ten seconds and stays on that page | Amber from 80%, red from 95% |
| Nothing new | Shows the age of the numbers after 10 minutes. After 30 minutes only a small dark line is left | Shows the age of the numbers |
| At night | Dims from 22:00 to 7:00 | Follows the dark mode of your system |

## Quick start

You need [Claude Code](https://claude.com/claude-code) in the terminal with a Pro, Max or Ultra plan, and Python 3.9 or newer.

**1. Set up the computer,** in one of two ways.

- **With three commands.** On macOS and Linux write `python3` instead of `python`.

  ```bash
  git clone https://github.com/PiyushPapaya/Claude-Usage-Display.git
  cd Claude-Usage-Display
  python usage_display.py setup --autostart
  ```

- **Let Claude Code do it.** Paste this into Claude Code:

  ```text
  Set up Claude Usage Display for me.
  Follow https://raw.githubusercontent.com/PiyushPapaya/Claude-Usage-Display/main/llms-install.md
  ```

Setup adds a [status line](https://code.claude.com/docs/en/statusline) to Claude Code, starts a small server and prints a pairing code.
If you already have a status line, it stays and is still shown. After the next answer in Claude Code, your numbers are at
<http://localhost:8377>. You can stop here if you only want the page.

**2. Connect the parts.** They cost €10.80 without shipping, wires and USB cable.

![Wiring: GND to GND, VCC to 3V3, SCL to D1, SDA to D2](site/wiring.svg)

| Part | Price on 30 December 2026 |
| --- | --- |
| [NodeMCU v3 with ESP8266](https://www.berrybase.de/search?search=nodemcu+esp8266) | €3.90 at BerryBase |
| [1.3 inch OLED, 128×64, I2C](https://www.berrybase.de/search?search=oled+1.3) | €6.90 at BerryBase |
| 4 jumper wires with sockets on both ends | |
| USB cable that carries data | |

An ESP32 works too, with SDA on GPIO 21 and SCL on GPIO 22.

**3. Install the firmware.** Open [the website](https://piyushpapaya.github.io/Claude-Usage-Display/#setup) in Chrome or Edge, connect the board
by USB and press the button there. Nobody has tried this with a real board yet. If it fails, use the
[Arduino IDE](docs/setup.md#flash-with-the-arduino-ide).

**4. Pair it.** The display shows a WiFi name and a password. Join that network with your phone, open `192.168.4.1`, choose your own WiFi and
type in the pairing code. The display finds the computer by itself.

The [setup guide](docs/setup.md) covers all commands, phones, uninstalling and what to do when something does not work.

## How it works

```mermaid
flowchart LR
  C[Claude Code] -->|status line| S[usage_display.py<br>on your computer]
  S -->|WiFi| D[Display]
  S --> B[Page in your browser]
```

After each answer, Claude Code runs the status line command and hands it the current limits. The command saves them on your computer. A small
server passes them on to the display, which asks every ten seconds, and to the page in your browser.

The display looks for the computer with a broadcast in your network. If the router gives the computer a new address, the display finds it again.

The simulator on the website has no drawing code of its own. It runs the compiled firmware file that draws the screen, in a small RISC-V
interpreter written in JavaScript. The [architecture notes](docs/architecture.md) have the details.

## Privacy and safety

- It does not read your Claude login and does not contact Anthropic. It uses none of your limit.
- The numbers are saved in `~/.claude-usage-display` on your computer. Uninstalling deletes them.
- Other devices need the pairing code. The connection inside your network is not encrypted, so somebody who records the traffic could read
  the code and the percentages. The code gives access to nothing else.
- Setup saves a copy of your Claude Code settings and changes only the status line. `python usage_display.py uninstall` puts the old one back.
- The website has no tracking. Its installer button loads ESP Web Tools from unpkg.com.

## Good to know

- Version 2 has not run on a real board yet. The firmware compiles for both boards, and all its screens were checked in the simulator.
  If you build one, please [tell us how it went](https://github.com/PiyushPapaya/Claude-Usage-Display/issues).
- New numbers arrive only with an answer in Claude Code in the terminal. What you use on the web or on your phone shows up with the next one.
- Limits for single models and extra usage are missing, because Claude Code does not pass them on.
- The computer part was tried by hand on Windows. On macOS and Linux only the automatic tests have run.
- Guest networks often keep devices apart. The display cannot reach the computer there.

## Similar projects

There are several, and another one may suit you better. This table comes from reading their documentation on 30 December 2026; we did not
run them. [Tell us](https://github.com/PiyushPapaya/Claude-Usage-Display/issues) if something is wrong or out of date.

| | Claude Usage Display (this one) | [HermannBjorgvin/<br>Clawdmeter](https://github.com/HermannBjorgvin/Clawdmeter) | [JonLaRue/<br>claude-usage-display](https://github.com/JonLaRue/claude-usage-display) | [eriknurgulde/<br>ClawdBuddy](https://github.com/eriknurgulde/ClawdBuddy) | [gokulraj381/<br>Claude-usage-monitor](https://github.com/gokulraj381/Claude-usage-monitor) | [vin100time/<br>clawdmeter-web](https://github.com/vin100time/clawdmeter-web) |
| --- | --- | --- | --- | --- | --- | --- |
| Hardware | ESP8266 or ESP32, OLED 128×64 | Many ESP32 boards with colour screens | ESP32-S3 with a colour AMOLED | ESP32, OLED 128×64 | ESP32-C3, OLED 128×64 | ESP32, OLED 128×64 |
| Gets the numbers from | Status line | Your login token | Status line | Status line | A login token stored on the device | Your login token |
| Updates while Claude Code is closed | No | Yes | No | No | Yes | Yes |
| Try it before you build it | Yes, in the browser | A simulator for developers | No | A window on the PC | No | A web page with your own data |
| Also covers | | What Claude is doing, desktop app, buttons | Session details, help page | What Claude is doing, clock, weather, air quality | Telegram alerts | Bar above the Windows taskbar, limits per model |

Take this one if you want cheap parts and a tool that leaves your login alone. Take Clawdmeter if you want a colour screen and a desktop
app, and ClawdBuddy if you want a character that acts out what Claude is doing.

## Questions

**Is this allowed?** The status line and the limits in it are [documented by Anthropic](https://code.claude.com/docs/en/statusline).
Their [terms](https://code.claude.com/docs/en/legal-and-compliance) forbid developers to collect Claude login tokens. Version 1 read
that token, and version 2 no longer does.

**Why does the display say "Waiting"?** The limits arrive with the first answer of a session. Ask Claude Code something. If nothing changes,
see [the setup guide](docs/setup.md#the-numbers-do-not-arrive).

**Does it work with an API key?** No. Only Pro, Max and Ultra plans have these limits.

**Which display should I buy?** Any 128×64 OLED with I2C and an SH1106 or SSD1306 controller. The 1.3 inch ones mostly have the SH1106.

**I used version 1. How do I switch?** The [changelog](CHANGELOG.md#switching-from-version-1) lists the steps. Do not run the old `stop.bat`,
because it ends every Claude Code session on the computer.

## Documentation

| | |
| --- | --- |
| [Setup](docs/setup.md) | All commands, the Arduino IDE, phones, uninstalling, and help when something does not work |
| [Architecture](docs/architecture.md) | How the parts work together, the data format, and how the simulator runs the firmware |
| [Contributing](CONTRIBUTING.md) | Tests, simulator and firmware builds |
| [Changelog](CHANGELOG.md) | What changed in each version |
| [For AI agents](llms-install.md) | Instructions with which an agent sets up the computer for you |

## Contributing

Bug reports, photos of finished devices and pull requests are welcome. The tests need no hardware and no Claude account.

If you want to draw your own pictures for such a display, try [OLED Display Studio](https://github.com/PiyushPapaya/OLED-Display-Studio) by the
same author.

## Credits and license

[MIT](LICENSE) © PiyushPapaya. The pixel font comes from the Adafruit GFX Library, and the website uses Archivo. [NOTICE](NOTICE) names everyone
whose work is in here.

This is an independent project and is not affiliated with or endorsed by Anthropic. Claude is a trademark of Anthropic.
