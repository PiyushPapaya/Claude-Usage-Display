"""Tests for usage_display.py. Everything happens in temporary folders:

    python -m unittest discover tests
"""

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "usage_display.py"
sys.path.insert(0, str(ROOT))

import usage_display as ud

NOW = 1_800_000_000
HOUR, DAY = 3600, 86400


def message(five=None, week=None, session="a", api_ms=1):
    limits = {}
    if five:
        limits["five_hour"] = {"used_percentage": five[0], "resets_at": five[1]}
    if week:
        limits["seven_day"] = {"used_percentage": week[0], "resets_at": week[1]}
    return {"session_id": session, "cost": {"total_api_duration_ms": api_ms}, "rate_limits": limits}


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Readings(unittest.TestCase):
    def test_both_windows(self):
        state = {}
        self.assertTrue(ud.record(message((41.6, NOW + HOUR), (12, NOW + 3 * DAY)), state, NOW))
        out = ud.summary(state, NOW + 60)
        self.assertEqual(out["five_hour"]["pct"], 42)
        self.assertEqual(out["five_hour"]["resets_in"], HOUR - 60)
        self.assertEqual(out["seven_day"]["pct"], 12)
        self.assertEqual(out["age"], 60)

    def test_missing_windows(self):
        state = {}
        self.assertFalse(ud.record({"session_id": "a"}, state, NOW))
        self.assertFalse(ud.record({"rate_limits": None}, state, NOW))
        self.assertFalse(ud.record(message(), state, NOW))
        self.assertTrue(ud.record(message(week=(5, NOW + DAY)), state, NOW))
        out = ud.summary(state, NOW)
        self.assertIsNone(out["five_hour"]["pct"])
        self.assertEqual(out["five_hour"]["trend"], [-1] * ud.TREND_POINTS)
        self.assertEqual(out["seven_day"]["pct"], 5)

    def test_broken_values_are_ignored(self):
        state = {}
        self.assertFalse(ud.record(message((None, NOW), ("7", NOW)), state, NOW))
        self.assertFalse(ud.record({"rate_limits": {"five_hour": 3}, "cost": 1}, state, NOW))

    def test_no_data(self):
        out = ud.summary({}, NOW)
        self.assertIsNone(out["age"])
        self.assertIsNone(out["seven_day"]["pct"])

    def test_expired_window_counts_as_zero(self):
        state = {}
        ud.record(message((97, NOW + HOUR), (30, NOW + DAY)), state, NOW)
        out = ud.summary(state, NOW + 2 * HOUR)
        self.assertEqual((out["five_hour"]["pct"], out["five_hour"]["resets_in"]), (0, 0))
        self.assertIsNone(out["five_hour"]["projected"])
        self.assertEqual(out["seven_day"]["pct"], 30)
        self.assertEqual(out["five_hour"]["trend"][-1], 0)
        self.assertIn(97, out["five_hour"]["trend"])

    def test_idle_session_does_not_bring_back_old_numbers(self):
        state = {}
        ud.record(message((10, NOW + HOUR), session="old", api_ms=5), state, NOW)
        ud.record(message((50, NOW + HOUR), session="new", api_ms=9), state, NOW + 100)
        self.assertFalse(ud.record(message((10, NOW + HOUR), session="old", api_ms=5), state, NOW + 200))
        out = ud.summary(state, NOW + 200)
        self.assertEqual((out["five_hour"]["pct"], out["age"]), (50, 100))

    def test_trend_spans_real_time(self):
        state = {}
        reset = NOW + 7 * DAY
        for hour in range(7 * 24):
            ud.record(message(week=(hour / 2, reset), api_ms=hour + 1), state, NOW + hour * HOUR)
        trend = ud.summary(state, NOW + 7 * DAY - HOUR)["seven_day"]["trend"]
        self.assertEqual(trend, sorted(trend))
        self.assertLess(trend[1], 5)
        self.assertGreater(trend[-1], 80)

    def test_history_stays_small(self):
        state = {}
        for i in range(3000):
            ud.record(message((1, NOW + 9 * HOUR), (1, NOW + 9 * DAY), api_ms=i), state, NOW + i * 10)
        self.assertLessEqual(len(state["five_hour"]), 400)
        self.assertLessEqual(len(state["seven_day"]), 400)
        self.assertEqual(state["five_hour"][-1][0], NOW + 29990)

    def test_projection_needs_enough_of_the_window(self):
        early, later = {}, {}
        ud.record(message(week=(1, NOW + 7 * DAY - HOUR)), early, NOW)
        self.assertIsNone(ud.summary(early, NOW)["seven_day"]["projected"])
        ud.record(message(week=(30, NOW + 5 * DAY)), later, NOW)
        self.assertEqual(ud.summary(later, NOW)["seven_day"]["projected"], 105)
        full = {}
        ud.record(message(week=(100, NOW + 5 * DAY)), full, NOW)
        self.assertIsNone(ud.summary(full, NOW)["seven_day"]["projected"])

    def test_broken_state_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            for content in (b"", b"{", b"[1]", b"\xff\xfe\x00"):
                path.write_bytes(content)
                self.assertEqual(ud.read_json(path), {})
        odd = {"five_hour": [1, [2], ["a", 1, 2], None], "seven_day": "x", "updated": "y", "sessions": []}
        self.assertIsNone(ud.summary(odd, NOW)["five_hour"]["pct"])
        self.assertTrue(ud.record(message((3, NOW + HOUR)), odd, NOW))


class Sandbox(unittest.TestCase):
    """A temporary home and Claude folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="usage display ")
        self.addCleanup(folder.cleanup)
        self.home, self.claude = Path(folder.name) / "home", Path(folder.name) / "claude"
        self.claude.mkdir()
        self.settings = self.claude / "settings.json"
        self.port = free_port()
        self.env = {**os.environ, "USAGE_DISPLAY_HOME": str(self.home), "CLAUDE_CONFIG_DIR": str(self.claude),
                    "USAGE_DISPLAY_PORT": str(self.port)}

    def tool(self, *args, data=b"", check=True):
        done = subprocess.run([sys.executable, str(TOOL), *args], input=data, env=self.env,
                              capture_output=True, timeout=30, check=False)
        if check:
            self.assertEqual(done.returncode, 0, done.stderr.decode(errors="replace"))
        return done

    def setup_tool(self):
        self.addCleanup(self.tool, "stop", check=False)
        self.tool("setup")

    def status_line(self, data):
        """Run the installed command like Claude Code does."""
        command = json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"]["command"]
        return subprocess.run(command, input=data, env=self.env, capture_output=True, shell=True,
                              timeout=30, check=False)


class Install(Sandbox):
    def test_other_settings_stay_and_uninstall_restores_every_byte(self):
        original = '{\r\n    "model": "opus",\r\n    "hooks": {"Stop": []},\r\n    "note": "Grüße \\u00e9"\r\n}'.encode()
        self.settings.write_bytes(original)
        self.setup_tool()
        now = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertTrue(ud.is_ours(now.pop("statusLine")))
        self.assertEqual(now, json.loads(original))
        self.assertEqual([p.read_bytes() for p in self.claude.glob("settings.json.backup-*")], [original])
        self.tool("setup")  # A second time changes nothing.
        self.assertEqual(len(list(self.claude.glob("settings.json.backup-*"))), 1)
        self.tool("uninstall")
        self.assertEqual(self.settings.read_bytes(), original)
        self.assertFalse(self.home.exists())

    def test_changes_made_in_between_survive_uninstall(self):
        self.settings.write_text('{"model": "opus"}')
        self.setup_tool()
        settings = json.loads(self.settings.read_text())
        settings["theme"] = "dark"
        self.settings.write_text(json.dumps(settings))
        self.tool("uninstall")
        self.assertEqual(json.loads(self.settings.read_text()), {"model": "opus", "theme": "dark"})

    def test_existing_status_line_is_kept_shown_and_restored(self):
        script = self.claude / "mine.py"
        script.write_text("import json, sys; print('mine', json.load(sys.stdin)['session_id'])")
        old = {"type": "command", "padding": 2,
               "command": f"{ud.shell_path(sys.executable)} {ud.shell_path(script)}"}
        self.settings.write_text(json.dumps({"statusLine": old}))
        self.setup_tool()
        self.assertEqual(json.loads(self.settings.read_text())["statusLine"]["padding"], 2)
        data = json.dumps(message((42, time.time() + HOUR), session="s1")).encode()
        self.assertEqual(self.status_line(data).stdout.decode().strip(), "mine s1")
        self.assertIn("42 %", self.tool("status").stdout.decode())
        self.tool("uninstall")
        self.assertEqual(json.loads(self.settings.read_text()), {"statusLine": old})

    def test_status_line_that_was_replaced_later_is_left_alone(self):
        self.setup_tool()
        self.settings.write_text('{"statusLine": {"type": "command", "command": "other"}}')
        self.tool("uninstall")
        self.assertIn("other", self.settings.read_text())

    def test_broken_settings_are_not_touched(self):
        self.settings.write_text("{ // comment\n}")
        self.assertNotEqual(self.tool("setup", check=False).returncode, 0)
        self.assertEqual(self.settings.read_text(), "{ // comment\n}")

    def test_own_status_line(self):
        self.setup_tool()
        self.assertIn(b"waiting", self.status_line(b"{}").stdout)
        self.assertIn(b"waiting", self.status_line(b"not json").stdout)
        data = json.dumps(message((7, time.time() + HOUR), (80, time.time() + DAY))).encode()
        self.assertEqual(self.status_line(data).stdout.decode().strip(), "5h 7% | week 80%")


@unittest.skipUnless(os.name == "nt", "Windows looks for programs in the current folder")
class WindowsShell(unittest.TestCase):
    def test_programs_in_the_current_folder_are_ignored(self):
        before = os.getcwd()
        with tempfile.TemporaryDirectory() as folder:
            for name in ("bash.exe", "powershell.exe"):
                (Path(folder) / name).write_bytes(b"")
            os.chdir(folder)
            try:
                for system in ("", "MINGW64"):
                    path = os.pathsep.join([".", "", os.environ["PATH"]])
                    with mock.patch.dict(os.environ, {"MSYSTEM": system, "PATH": path}):
                        shell = Path(ud.windows_shell()[0])
                    self.assertTrue(shell.is_absolute() and shell.is_file())
                    self.assertNotEqual(shell.parent.resolve(), Path(folder).resolve())
            finally:
                os.chdir(before)


class StartStop(Sandbox):
    def test_start_does_not_wait_for_a_name_lookup(self):
        with mock.patch("socket.getfqdn", side_effect=AssertionError("looked up a name")):
            ud.Server(("0.0.0.0", 0), "abcd2345").server_close()

    def test_stop_ends_only_the_server(self):
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)  # claude"])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        self.setup_tool()
        self.assertIn(b"Already running", self.tool("start").stdout)
        self.assertIn(b"running, http", self.tool("status").stdout)
        self.tool("stop")
        self.assertIn(b"stopped", self.tool("status").stdout)
        self.assertIsNone(other.poll())
        self.assertIn(b"Not running", self.tool("stop").stdout)

    def test_old_run_file_does_no_harm(self):
        self.home.mkdir()
        (self.home / "run.json").write_text(json.dumps({"port": free_port(), "stop_key": "x"}))
        self.assertIn(b"Not running", self.tool("stop").stdout)


class Access(unittest.TestCase):
    def setUp(self):
        self.server = ud.Server(("127.0.0.1", 0), "abcd2345", "stop")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        patch = mock.patch.object(ud, "read_json", return_value={})
        patch.start()
        self.addCleanup(patch.stop)

    def ask(self, path, method="GET", **headers):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, headers={k.replace("_", "-"): v for k, v in headers.items()})
        answer = connection.getresponse()
        return answer.status, answer.read()

    def from_lan(self):
        accept = self.server.get_request
        patch = mock.patch.object(self.server, "get_request", lambda: (accept()[0], ("192.168.1.9", 5000)))
        patch.start()
        self.addCleanup(patch.stop)
        # The server may already be waiting in the real get_request.
        self.ask("/health")

    def test_same_computer_needs_no_code(self):
        self.assertEqual(self.ask("/usage")[0], 200)
        self.assertEqual(self.ask("/")[0], 200)
        self.assertEqual(self.ask("/nothing")[0], 404)

    def test_network_needs_the_code(self):
        self.from_lan()
        self.assertEqual(self.ask("/usage")[0], 401)
        self.assertEqual(self.ask("/usage", X_Pairing_Code="wrong")[0], 401)
        self.assertEqual(self.ask("/usage", X_Pairing_Code="ABCD2345 ")[0], 200)
        self.assertEqual(self.ask("/health")[1], b'{"v":2,"ok":true}')

    def test_guessing_is_slowed_down(self):
        self.from_lan()
        for _ in range(10):
            self.assertEqual(self.ask("/usage", X_Pairing_Code="guess")[0], 401)
        self.assertEqual(self.ask("/usage", X_Pairing_Code="abcd2345")[0], 429)

    def test_foreign_host_names_are_refused(self):
        for host in ("evil.example", "evil.example:8377", "127.0.0.1.evil.example", ""):
            self.assertEqual(self.ask("/usage", Host=host)[0], 403, host)
        for host in ("localhost:8377", "127.0.0.1", "192.168.1.5:8377", "[::1]:8377", socket.gethostname()):
            self.assertEqual(self.ask("/usage", Host=host)[0], 200, host)

    def test_no_website_may_read_the_answer(self):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request("GET", "/usage", headers={"Origin": "https://evil.example"})
        self.assertIsNone(connection.getresponse().getheader("Access-Control-Allow-Origin"))

    def test_stop_needs_the_key(self):
        self.assertEqual(self.ask("/stop")[0], 404)
        self.assertEqual(self.ask("/stop", "POST")[0], 403)
        self.assertEqual(self.ask("/stop", "POST", X_Stop_Key="wrong")[0], 403)

    def test_discovery(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server, \
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            server.bind(("127.0.0.1", 0))
            threading.Thread(target=ud.answer_discovery, args=(server, 8377), daemon=True).start()
            client.settimeout(5)
            client.sendto(b"something else", server.getsockname())
            client.sendto(b"usage-display?", server.getsockname())
            self.assertEqual(client.recv(64), b"usage-display 2 8377")


if __name__ == "__main__":
    unittest.main()
