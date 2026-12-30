# Setup

The [quick start](../README.md#quick-start) is enough for most people. This page has the rest.

## Commands

Run them in the folder of the project. On macOS and Linux write `python3`.

| Command | What it does |
| --- | --- |
| `python usage_display.py setup` | Adds the status line to Claude Code and starts the server. With `--autostart` the server also starts when you log in. |
| `python usage_display.py status` | Shows what is running, the pairing code, the address of the computer and the numbers |
| `python usage_display.py start` | Starts the server |
| `python usage_display.py stop` | Stops the server and leaves all other programs alone |
| `python usage_display.py uninstall` | Stops the server, restores your old status line and deletes the saved numbers |

Claude Code calls the script in this folder, so run `setup` again if you move the folder.

If you use a different Claude config folder, set `CLAUDE_CONFIG_DIR` to it before you run `setup`.

## Open the page on a phone

`status` shows the address of the computer, for example `192.168.0.20`. Open `http://192.168.0.20:8377` on a phone in the same WiFi and type
in the pairing code. The phone remembers it.

## Flash with the Arduino IDE

1. Open *File, Preferences* and add the address for your board under *Additional boards manager URLs*. Then install the board package.
   - ESP8266: `https://arduino.esp8266.com/stable/package_esp8266com_index.json`
   - ESP32: `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
2. Install the libraries U8g2, ArduinoJson and WiFiManager (by tzapu).
3. Open `claude_usage_display/claude_usage_display.ino`, choose *NodeMCU 1.0* or *ESP32 Dev Module*, and upload.

You do not have to edit the code. If a newer library causes trouble, use the versions in
[.github/setup-arduino.sh](../.github/setup-arduino.sh).

## Change the settings of the display

Hold the FLASH button for three seconds, or BOOT on an ESP32. The display opens its own WiFi again and shows the password. You can then change
the WiFi, the pairing code, the address of the computer and the type of display. After five minutes without input it restarts.

## When something does not work

### The numbers do not arrive

The display or the page says that it is waiting.

- Ask Claude Code something in the terminal. The limits come with the first answer of a session.
- Run `python usage_display.py status` and check that the status line is installed.
- Claude Code runs no status line in a folder you have not trusted yet. It also runs none if `disableAllHooks` is set in its settings.
- With an API key there are no limits to show.

### The display does not find the computer

It says "Looking" or "Computer not found".

- Check with `python usage_display.py status` that the server is running.
- The display and the computer must be in the same network. Guest networks often keep devices apart.
- On Windows the firewall may block Python. Allow it for your network.
- Type in the address of the computer in the settings of the display. This also turns the search off.

### The display says "Wrong code"

Hold the button for three seconds and type in the code that `status` shows. After ten wrong codes the computer refuses an address for a minute.

### The display does not find your WiFi

These boards only know 2.4 GHz networks.

### The picture is shifted by two pixels

Your display has an SSD1306 controller. Tick the box for it in the settings of the display.

### The screen stays black

Compare the wires with the printed labels, because the order of the pins differs between displays. Some displays speak SPI and I2C and have to
be set to I2C first, usually with small resistors on the back.
