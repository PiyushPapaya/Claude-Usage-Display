# Install Claude Usage Display (instructions for AI agents)

You are setting up Claude Usage Display for a user, normally from Claude Code. Do the steps yourself. Ask the user only where it says so, one thing
at a time and without technical words. Do not edit Claude Code's `settings.json` by hand, because the setup command does that and saves a copy.

## 1. Check Python

`python --version` (`python3` on macOS and Linux) must be 3.9 or newer. If it is missing or older, tell the user and offer to install it.

## 2. Get the project

Ask the user where the folder may stay, because it has to remain there. Then run in that place:

```bash
git clone https://github.com/PiyushPapaya/Claude-Usage-Display.git
cd Claude-Usage-Display
```

## 3. Run setup

Tell the user that this adds a status line to Claude Code and starts a small server on the computer. An existing status line is kept. Ask whether the
server should also start when they log in, and add `--autostart` only after a yes.

```bash
python usage_display.py setup
```

On Windows the firewall may ask about Python. The user has to allow it if they want to use the display or a phone.

## 4. Check

`python usage_display.py status` must say that the server is running and the status line is installed. Then tell the user:

- that the numbers appear after the next answer in Claude Code, at http://localhost:8377,
- the pairing code that `status` shows, if they build the display or want to open the page on a phone,
- that the parts, the wiring and the firmware are described at https://piyushpapaya.github.io/Claude-Usage-Display/#build,
- that `python usage_display.py uninstall` in this folder removes everything again.

If something does not work, read https://raw.githubusercontent.com/PiyushPapaya/Claude-Usage-Display/main/docs/setup.md under
"When something does not work".
