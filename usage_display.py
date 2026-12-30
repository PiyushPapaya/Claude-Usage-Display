#!/usr/bin/env python3
"""Claude Usage Display: shows your Claude usage limits on a small OLED and in the browser.

Claude Code passes the limits to its status line command. `statusline` is that command: it saves
the two windows on this computer, then runs the status line you had before. `serve` hands the
numbers to the display and the dashboard. Nothing here reads your login or contacts Anthropic.
"""

import argparse
import hmac
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer

VERSION = "2.0.0"
API = 2  # Version of the JSON that the display reads.
PORT = int(os.environ.get("USAGE_DISPLAY_PORT", "8377"))  # TCP for the data, UDP to be found.
HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("USAGE_DISPLAY_HOME") or Path.home() / ".claude-usage-display")
CONFIG, STATE, RUN, LOG = (HOME / n for n in ("config.json", "state.json", "run.json", "server.log"))

HOUR, DAY = 3600, 86400
# name: (length of the window, time between two saved readings, how much must pass for a projection)
WINDOWS = {"five_hour": (5 * HOUR, 60, HOUR), "seven_day": (7 * DAY, 30 * 60, DAY)}
TREND_POINTS = 48
CODE_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # No characters that look alike on the display.
AUTOSTART_NAME = "ClaudeUsageDisplay"


# ---------------------------------------------------------------- files

def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_file(path, data):
    """Replace a file in one step, so that nobody ever reads half of it."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")  # Only the user can read it.
    tmp = Path(tmp)
    with open(handle, "wb") as file:
        file.write(data)
    if path.exists():
        shutil.copymode(path, tmp)
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows, while another process has the file open.
            time.sleep(0.02 * (attempt + 1))
    tmp.unlink(missing_ok=True)
    raise PermissionError(f"{path} is in use")


def write_json(path, data):
    write_file(path, json.dumps(data).encode())


# ---------------------------------------------------------------- readings

def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def readings(state, name):
    """The saved readings [time, percent, reset time] of a window, oldest first."""
    rows = state.get(name)
    return [r for r in rows if isinstance(r, list) and len(r) == 3 and all(map(is_number, r))] \
        if isinstance(rows, list) else []


def record(status, state, now):
    """Add the limits in a status line message to the state. False if there is nothing new."""
    limits = status.get("rate_limits")
    if not isinstance(limits, dict):
        return False
    # Claude Code also redraws the status line of idle sessions, which still hold old numbers.
    # The time a session has spent on API calls only grows when there was a new answer.
    session = str(status.get("session_id"))
    cost = status.get("cost")
    api_ms = cost.get("total_api_duration_ms") if isinstance(cost, dict) else None
    seen = state.get("sessions")
    seen = seen if isinstance(seen, dict) else {}
    if api_ms is not None and seen.get(session) == api_ms:
        return False

    found = False
    for name, (length, gap, _) in WINDOWS.items():
        window = limits.get(name)
        window = window if isinstance(window, dict) else {}
        pct, reset = window.get("used_percentage"), window.get("resets_at")
        if not is_number(pct) or not is_number(reset):
            continue
        found = True
        rows = [r for r in readings(state, name) if r[0] > now - length]
        # The newest reading always counts. It replaces the last one until `gap` has passed.
        if len(rows) > 1 and now - rows[-2][0] < gap:
            rows.pop()
        rows.append([int(now), pct, int(reset)])
        state[name] = rows
    if found:
        seen.pop(session, None)
        state["sessions"] = dict([*seen.items(), (session, api_ms)][-20:])
        state["updated"] = int(now)
    return found


def value_at(rows, when):
    """Percent used at a moment, None if unknown. A window that has reset counts as 0."""
    last = None
    for row in rows:
        if row[0] > when:
            break
        last = row
    if last is None:
        return None
    return 0 if last[2] <= when else last[1]


def summary(state, now):
    """What the display and the dashboard get."""
    updated = state.get("updated")
    updated = updated if is_number(updated) else None
    out = {"v": API, "age": max(0, int(now - updated)) if updated else None}
    for name, (length, _, enough) in WINDOWS.items():
        rows = readings(state, name)
        window = {"pct": None, "resets_in": None, "projected": None}
        if rows:
            read_at, pct, reset = rows[-1]
            left = int(reset - now)
            window["pct"] = round(pct) if left > 0 else 0
            window["resets_in"] = max(0, left)
            elapsed = read_at - (reset - length)
            if left > 0 and pct < 100 and enough <= elapsed <= length:
                window["projected"] = min(999, round(pct * length / elapsed))
        step = length / TREND_POINTS
        points = [value_at(rows, now - length + step * (i + 1)) for i in range(TREND_POINTS)]
        window["trend"] = [-1 if p is None else round(p) for p in points]
        out[name] = window
    local = time.localtime(now)
    out["minute"] = local.tm_hour * 60 + local.tm_min  # Lets the display dim at night.
    return out


# ---------------------------------------------------------------- status line

def windows_shell():
    """Git Bash or PowerShell, by full path. Windows would look in the current folder first, and that may be
    a project somebody else wrote."""
    if os.environ.get("MSYSTEM"):
        for folder in os.environ.get("PATH", "").split(os.pathsep):
            bash = Path(folder) / "bash.exe"
            if bash.is_absolute() and bash.is_file():
                return [str(bash), "-c"]
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    return [str(system / "WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-Command"]


def run_previous(command, data):
    """Run the status line that was there before, in the shell Claude Code uses."""
    shell = windows_shell() if os.name == "nt" else ["/bin/sh", "-c"]
    return subprocess.run([*shell, command], input=data, check=False).returncode


def cmd_statusline(_args):
    data = sys.stdin.buffer.read()
    state = {}
    try:
        status = json.loads(data)
        state = read_json(STATE)
        if record(status, state, time.time()):
            write_json(STATE, state)
    except (OSError, ValueError, AttributeError) as error:  # Never break the status line.
        print(f"usage display: {error}", file=sys.stderr)
    previous = read_json(CONFIG).get("previous")
    if isinstance(previous, dict) and previous.get("command"):
        return run_previous(previous["command"], data)
    now = summary(state, time.time())
    parts = [f"{label} {now[name]['pct']}%" for name, label in (("five_hour", "5h"), ("seven_day", "week"))
             if now[name]["pct"] is not None]
    print(" | ".join(parts) or "usage: waiting for the first answer")
    return 0


def settings_path():
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    return ((Path(folder) if folder else Path.home() / ".claude") / "settings.json").resolve()


def shell_path(path):
    """A path that means the same in Git Bash, PowerShell and sh."""
    text = str(path)
    if os.name == "nt":
        if " " in text:
            import ctypes
            short = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.kernel32.GetShortPathNameW(text, short, 1024):
                text = short.value
        text = text.replace("\\", "/")
    return text if re.fullmatch(r"[\w/:.~+-]+", text) else '"' + re.sub(r'(["$`\\])', r"\\\1", text) + '"'


def our_command():
    return f"{shell_path(sys.executable)} {shell_path(HERE / 'usage_display.py')} statusline"


def is_ours(status_line):
    command = status_line.get("command") if isinstance(status_line, dict) else None
    return isinstance(command, str) and re.search(r'usage_display\.py"? statusline$', command) is not None


def load_settings(path):
    raw = path.read_bytes() if path.exists() else b"{}\n"
    try:
        settings = json.loads(raw.decode("utf-8-sig"))
    except ValueError:
        settings = None
    if not isinstance(settings, dict):
        sys.exit(f"{path} is not valid JSON. Nothing was changed. Please repair the file first.")
    return raw, settings


def dump_settings(settings, raw):
    """Write JSON in the style of the file it replaces."""
    text = raw.decode("utf-8-sig")
    indent = re.search(r"^([ \t]+)\S", text, re.MULTILINE)
    out = json.dumps(settings, indent=indent.group(1) if indent else 2, ensure_ascii=False)
    if text.endswith("\n"):
        out += "\n"
    if "\r\n" in text:
        out = out.replace("\n", "\r\n")
    return out.encode()


def install_status_line(config):
    path = settings_path()
    raw, settings = load_settings(path)
    old = settings.get("statusLine")
    if is_ours(old):
        old = config.get("previous")
    else:
        config["previous"] = old
        if path.exists():
            backup = path.with_name(time.strftime("settings.json.backup-%Y%m%d-%H%M%S"))
            shutil.copy2(path, backup)
            config["backup"] = str(backup)
    write_json(CONFIG, config)  # First, so that the old status line is never lost.
    keep = old if isinstance(old, dict) else {}
    settings["statusLine"] = {**keep, "type": "command", "command": our_command()}
    new = dump_settings(settings, raw)
    if new != raw:
        write_file(path, new)
    return path


def remove_status_line(config):
    """Put the old status line back. If only we changed the file, it gets its old bytes back."""
    path = settings_path()
    if not path.exists():
        return False
    raw, settings = load_settings(path)
    if not is_ours(settings.get("statusLine")):
        return False
    if config.get("previous") is not None:
        settings["statusLine"] = config["previous"]
    else:
        del settings["statusLine"]
    new = dump_settings(settings, raw)
    backup = Path(config["backup"]) if config.get("backup") else None
    if backup and backup.exists() and load_settings(backup)[1] == settings:
        new = backup.read_bytes()
    write_file(path, new)
    return True


# ---------------------------------------------------------------- server

class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name == "posix"  # On Windows this would let two servers share the port.

    def __init__(self, address, code, stop_key=""):
        super().__init__(address, Handler)
        self.code, self.stop_key = code, stop_key
        self.failures = {}  # address: times of wrong pairing codes

    def server_bind(self):
        # HTTPServer looks up the name of the computer here, which can take longer than half a minute on macOS.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def code_ok(self, client, given):
        """True, False, or None after too many wrong codes from one address."""
        recent = [t for t in self.failures.get(client, []) if t > time.monotonic() - 60]
        if len(recent) >= 10:
            return None
        if hmac.compare_digest(given.strip().lower().encode(), self.code.encode()):
            return True
        if given:
            self.failures[client] = [*recent, time.monotonic()]
        return False


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def reply(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def host_ok(self):
        """Refuse foreign host names. A website could point its own name at this computer."""
        host = re.sub(r":\d+$", "", self.headers.get("Host", "")).lower()
        name = socket.gethostname().lower()
        return (re.fullmatch(r"\d+\.\d+\.\d+\.\d+|\[[0-9a-f:.]+\]", host) is not None
                or host in ("localhost", name, f"{name}.local"))

    def do_GET(self):
        if not self.host_ok():
            return self.reply(403, {"error": "unknown host name"})
        path = self.path.split("?")[0]
        if path == "/":
            return self.reply(200, (HERE / "dashboard.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/health":
            return self.reply(200, {"v": API, "ok": True})
        if path != "/usage":
            return self.reply(404, {"error": "not found"})
        client = self.client_address[0]
        if client != "127.0.0.1":
            ok = self.server.code_ok(client, self.headers.get("X-Pairing-Code", ""))
            if ok is None:
                return self.reply(429, {"error": "too many wrong codes, wait a minute"})
            if not ok:
                return self.reply(401, {"error": "pairing code needed"})
        self.reply(200, summary(read_json(STATE), time.time()))

    def do_POST(self):
        key = self.headers.get("X-Stop-Key", "")
        if self.path != "/stop" or self.client_address[0] != "127.0.0.1" or not self.server.stop_key \
                or not hmac.compare_digest(key.encode(), self.server.stop_key.encode()):
            return self.reply(403, {"error": "forbidden"})
        self.reply(200, {"ok": True})
        threading.Thread(target=self.server.shutdown).start()

    def log_message(self, *args):
        pass  # A display asks every few seconds. That is not worth a log line.


def answer_discovery(sock, port):
    """The display asks the whole network where the server is. Say: here."""
    while True:
        try:
            data, sender = sock.recvfrom(64)
            if data.strip() == b"usage-display?":
                sock.sendto(f"usage-display {API} {port}".encode(), sender)
        except ConnectionResetError:  # Windows reports that an earlier answer was not delivered.
            continue
        except OSError:
            return


def cmd_serve(_args):
    code = read_json(CONFIG).get("code")
    if not code:
        sys.exit("Run setup first.")
    stop_key = secrets.token_hex(16)
    try:
        server = Server(("0.0.0.0", PORT), code, stop_key)
    except OSError as error:
        sys.exit(f"Port {PORT} is not available: {error}")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("0.0.0.0", PORT))
        threading.Thread(target=answer_discovery, args=(sock, PORT), daemon=True).start()
    except OSError as error:
        print(f"The display cannot find this computer by itself: {error}", file=sys.stderr)
    write_json(RUN, {"port": PORT, "stop_key": stop_key})
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()
        server.server_close()
        if read_json(RUN).get("stop_key") == stop_key:
            RUN.unlink(missing_ok=True)


def running_port():
    """The port of our running server, or None."""
    port = read_json(RUN).get("port")
    if not port:
        return None
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as answer:
            return port if json.load(answer).get("v") == API else None
    except (OSError, ValueError):
        return None


def windowless_python():
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    return str(quiet if os.name == "nt" and quiet.exists() else exe)


def cmd_start(_args):
    if running_port():
        print("Already running.")
        return 0
    if not read_json(CONFIG).get("code"):
        sys.exit("Run setup first.")
    options = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} \
        if os.name == "nt" else {"start_new_session": True}
    with LOG.open("wb") as log:
        process = subprocess.Popen([windowless_python(), str(HERE / "usage_display.py"), "serve"],
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=HOME, **options)
    for _ in range(150):  # A busy computer can need a while.
        if port := running_port():
            print(f"Running. Dashboard: http://localhost:{port}")
            return 0
        if process.poll() is not None:
            break
        time.sleep(0.1)
    print(f"The server did not start.\n{LOG.read_text(errors='replace')}", file=sys.stderr)
    return 1


def cmd_stop(_args):
    """Ask our server to end itself. No other process is touched."""
    port = running_port()
    if not port:
        print("Not running.")
        return 0
    request = urllib.request.Request(f"http://127.0.0.1:{port}/stop", method="POST",
                                     headers={"X-Stop-Key": read_json(RUN).get("stop_key", "")})
    try:
        urllib.request.urlopen(request, timeout=5).close()
    except urllib.error.HTTPError as error:
        print(f"The server refused to stop ({error.code}).", file=sys.stderr)
        return 1
    for _ in range(50):
        if not RUN.exists():
            break
        time.sleep(0.1)
    print("Stopped.")
    return 0


# ---------------------------------------------------------------- setup

def autostart_file():
    if sys.platform == "darwin":
        return Path.home() / "Library/LaunchAgents/claude-usage-display.plist"
    config = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config) / "autostart/claude-usage-display.desktop"


def autostart_text(command):
    if sys.platform == "darwin":
        import plistlib
        return plistlib.dumps({"Label": "claude-usage-display", "ProgramArguments": command,
                               "RunAtLoad": True}).decode()
    quoted = " ".join('"' + re.sub(r'(["$`\\])', r"\\\1", part) + '"' for part in command)
    return f"[Desktop Entry]\nType=Application\nName=Claude Usage Display\nExec={quoted}\n"


def set_autostart(on):
    command = [windowless_python(), str(HERE / "usage_display.py"), "serve"]
    if os.name == "nt":
        import winreg
        run = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, run) as key:
            if on:
                winreg.SetValueEx(key, AUTOSTART_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command))
            else:
                try:
                    winreg.DeleteValue(key, AUTOSTART_NAME)
                except FileNotFoundError:
                    pass
    elif on:
        write_file(autostart_file(), autostart_text(command).encode())
    else:
        autostart_file().unlink(missing_ok=True)


def lan_address():
    """This computer's address in the local network. Nothing is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("192.0.2.1", 9))
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def print_pairing(config):
    print(f"Pairing code:    {config['code']}")
    print(f"This computer:   {lan_address()}")


def cmd_setup(args):
    config = read_json(CONFIG)
    config.setdefault("code", "".join(secrets.choice(CODE_ALPHABET) for _ in range(8)))
    path = install_status_line(config)
    print(f"Status line set in {path}")
    if config.get("backup"):
        print(f"Backup of the old file: {config['backup']}")
    if args.autostart:
        set_autostart(True)
        config["autostart"] = True
        write_json(CONFIG, config)
        print("The server will start when you log in.")
    result = cmd_start(args)
    print_pairing(config)
    print("The numbers appear after the next answer in Claude Code.")
    return result


def cmd_status(_args):
    config = read_json(CONFIG)
    if not config.get("code"):
        print("Not set up.")
        return 1
    port = running_port()
    print(f"Server:          {f'running, http://localhost:{port}' if port else 'stopped'}")
    path = settings_path()
    installed = path.exists() and is_ours(load_settings(path)[1].get("statusLine"))
    print(f"Status line:     {'installed' if installed else 'not installed'}")
    print(f"Autostart:       {'on' if config.get('autostart') else 'off'}")
    print_pairing(config)
    now = summary(read_json(STATE), time.time())
    for name, label in (("five_hour", "5-hour window:"), ("seven_day", "7-day window:")):
        pct = now[name]["pct"]
        print(f"{label:<17}{'no data yet' if pct is None else f'{pct} %'}")
    if now["age"] is not None:
        print(f"Last update:     {now['age'] // 60} min ago")
    return 0


def cmd_uninstall(args):
    config = read_json(CONFIG)
    if cmd_stop(args):
        return 1
    print("Status line restored." if remove_status_line(config) else "The status line was not ours. Left alone.")
    if config.get("autostart"):
        set_autostart(False)
    for path in (CONFIG, STATE, RUN, LOG):
        for _ in range(20):
            try:
                path.unlink(missing_ok=True)
                break
            except PermissionError:  # Windows, until the server process has ended.
                time.sleep(0.1)
    try:
        HOME.rmdir()
    except OSError:
        pass  # Not there, or it holds files that are not ours.
    if config.get("backup"):
        print(f"The backup stays: {config['backup']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Claude usage limits on a small OLED and in the browser.")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    for name, function, text in (
        ("setup", cmd_setup, "connect to Claude Code and start the server"),
        ("start", cmd_start, "start the server in the background"),
        ("stop", cmd_stop, "stop the server"),
        ("status", cmd_status, "show what is running, the pairing code and the numbers"),
        ("uninstall", cmd_uninstall, "stop, restore your status line and delete the saved data"),
        ("serve", cmd_serve, "run the server in this window"),
        ("statusline", cmd_statusline, "used by Claude Code"),
    ):
        command = commands.add_parser(name, help=text)
        command.set_defaults(run=function)
        if name == "setup":
            command.add_argument("--autostart", action="store_true", help="also start the server at login")
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
