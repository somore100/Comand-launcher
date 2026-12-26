"""selftest -- a built-in check of what Command Vault really does, for source runs and packaged builds.

    command-vault --selftest [--no-windows] [--report FILE]

It runs in a throw-away home folder: your vault, crontab, autostart entries and sudo rules are not
touched. Checks do the real thing (run a command, open a terminal, write a file) and then look for the
result, instead of only asking whether a function returned. With windows allowed, a terminal opens
briefly and closes again.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

from .config import APP_VERSION
from .platform_utils import is_linux, is_mac, is_windows

# Variables that decide where Command Vault keeps things; all of them point into the sandbox.
_HOME_VARS = ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_DATA_HOME")
_SANDBOX_MARK = "CV_SELFTEST_SANDBOX"
_REAL_ENV = "CV_SELFTEST_REAL_HOME_VARS"


class Skip(Exception):
    """A check that doesn't apply here (wrong OS, no display, tool not installed)."""


def _relaunch_argv():
    if getattr(sys, "frozen", False):
        return [sys.executable]
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    return [sys.executable, main]


def run_in_sandbox(args, report=None, timeout=240):
    """Starts a second copy of the app whose home folder is a temporary one, and runs the checks there.
    Returns (exit_code, report_text)."""
    from .terminals import child_process_env
    sandbox = tempfile.mkdtemp(prefix="cv-selftest-")
    own_report = report or os.path.join(sandbox, "report.txt")
    env = child_process_env()
    env[_REAL_ENV] = json.dumps({v: os.environ.get(v) for v in _HOME_VARS})
    for var in _HOME_VARS:
        path = os.path.join(sandbox, var.lower())
        os.makedirs(path, exist_ok=True)
        env[var] = path
    env[_SANDBOX_MARK] = sandbox
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # a packaged build starting itself again
    try:
        try:
            proc = subprocess.run(_relaunch_argv() + ["--selftest", "--report", own_report] + args,
                                  env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  errors="replace", timeout=timeout)
            code, extra = proc.returncode, (proc.stderr or "")
        except subprocess.TimeoutExpired:
            code, extra = 1, f"FAIL  the self-test did not finish within {timeout} s"
        try:
            with open(own_report, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError:
            text = ""
        if code != 0 and extra.strip():
            text += "\n--- error output ---\n" + extra.strip()[-3000:]
        return code, text
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def main(argv):
    """Entry point for --selftest. The first process makes the sandbox, the second one runs the checks."""
    report = argv[argv.index("--report") + 1] if "--report" in argv else None
    passthrough = ["--no-windows"] if "--no-windows" in argv else []
    if not os.environ.get(_SANDBOX_MARK):
        code, text = run_in_sandbox(passthrough, report=os.path.abspath(report) if report else None)
        _say(text)
        return code
    return _run_checks(windows="--no-windows" not in argv, report=report)


def _say(text):
    if sys.stdout:  # a windowed Windows build has no console; the report file still has everything
        try:
            print(text, flush=True)
        except (OSError, UnicodeError):
            print(text.encode("ascii", "replace").decode(), flush=True)


def _wait_for(condition, seconds=15, pump=None):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        if pump:
            pump()
        time.sleep(0.05)
    return condition()


def _entry(**kw):
    from .data import _blank_entry
    entry = _blank_entry(kw.pop("name", "selftest"), kw.pop("command", "echo ok"))
    entry.update(kw)
    return entry


def _write_marker(path):
    return f'echo ok> "{path}"' if is_windows() else f'echo ok > "{path}"'


# ---------------------------------------------------------------------------
# Checks: each returns a short detail string, raises Skip, or raises anything else to fail
# ---------------------------------------------------------------------------
def check_save_and_load(work):
    from .data import get_data_file, load_data, save_data
    save_data({"categories": ["A"], "commands": [_entry(name="one")], "settings": {}})
    save_data({"categories": ["A"], "commands": [_entry(name="two")], "settings": {}})
    assert load_data()["commands"][0]["name"] == "two", "saved entry did not come back"
    assert os.path.exists(get_data_file() + ".bak"), "no backup of the previous save"
    return "saved, reloaded, backup kept"


def check_damaged_vault_recovery(work):
    from .data import get_data_file, load_data
    with open(get_data_file(), "w", encoding="utf-8") as f:
        f.write('{"commands": [')
    assert load_data()["commands"], "nothing recovered from the backup"
    return "recovered from the backup"


def _run_silently(entry, messages, seconds=20):
    from .terminals import run_entry
    run_entry(entry, log=messages.append)
    assert _wait_for(lambda: any("finished (exit code" in m for m in messages), seconds), \
        "no 'finished' message; output: " + " | ".join(messages[-5:])


def check_silent_run(work):
    marker = os.path.join(work, "silent.txt")
    messages = []
    _run_silently(_entry(command=_write_marker(marker), run_mode="silent"), messages)
    assert os.path.exists(marker), "the command ran but wrote nothing: " + " | ".join(messages[-5:])
    return "command ran and wrote its file"


def check_working_directory(work):
    folder = os.path.join(work, "folder with spaces")
    os.makedirs(folder)
    messages = []
    _run_silently(_entry(command="echo ok> here.txt", run_mode="silent", working_dir=folder), messages)
    assert os.path.exists(os.path.join(folder, "here.txt")), "did not run in the working directory"
    return "ran inside the folder"


def check_script_file(work):
    marker = os.path.join(work, "script.txt")
    name = "my script.bat" if is_windows() else "my script.sh"
    script = os.path.join(work, name)
    with open(script, "w", encoding="utf-8") as f:
        f.write(("@echo off\n" if is_windows() else "") + _write_marker(marker) + "\n")
    messages = []
    _run_silently(_entry(command=script, run_mode="silent"), messages)
    assert os.path.exists(marker), "script did not run: " + " | ".join(messages[-5:])
    return "a script path with spaces ran"


def check_stop(work):
    from .terminals import run_entry, running_count, stop_entry
    command = "ping -n 30 127.0.0.1 >nul" if is_windows() else "sleep 30"
    entry = _entry(command=command, run_mode="silent")
    run_entry(entry, log=lambda _m: None)
    try:
        assert _wait_for(lambda: running_count(entry["id"]) == 1, 5), "not shown as running"
        assert stop_entry(entry["id"]) == 1, "Stop found nothing to stop"
        assert _wait_for(lambda: running_count(entry["id"]) == 0, 10), "still running after Stop"
    finally:
        stop_entry(entry["id"])
    return "started, shown as running, stopped"


def check_input_boxes(work):
    from .placeholders import extract_placeholders, fill_placeholders, placeholder_specs
    command = 'echo "{{who:world|Who?}}" {{m|Mode|choice:a,b}} {{d||check:--dry}}'
    assert [n for n, _ in extract_placeholders(command)] == ["who", "m", "d"], "input boxes not recognised"
    specs = placeholder_specs(command)
    assert specs["m"]["kind"] == "choice" and specs["d"]["options"] == "--dry", "box kinds not recognised"
    assert fill_placeholders(command, {"who": "there", "m": "b", "d": ""}) == 'echo "there" b ', "not filled in"
    return "text, dropdown and checkbox boxes found and filled"


def check_service_survives_restart(work):
    """A background job must keep going and be found again when the window that started it is gone."""
    if is_windows():
        raise Skip("POSIX only")
    from . import background
    from .terminals import run_entry
    entry = _entry(command="sleep 60", run_mode="silent", name="service")
    run_entry(entry, log=lambda _m: None)
    try:
        assert background.is_running(entry["id"]), "not running"
        background._PROCS.clear()  # as after a restart: only the pid file remains
        assert background.is_running(entry["id"]), "not found again from its pid file"
        assert background.stop(entry["id"]) == 1, "could not be stopped"
        assert _wait_for(lambda: not background.is_running(entry["id"]), 10), "still running after Stop"
    finally:
        background.stop(entry["id"])
    return "kept running without its window, found again, stopped"


def check_child_environment(work):
    from .terminals import child_process_env
    env = child_process_env()
    bundle = getattr(sys, "_MEIPASS", None)
    if not bundle:
        raise Skip("only matters in packaged builds")
    leaked = [v for v in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH") if bundle in env.get(v, "")]
    assert not leaked, f"{', '.join(leaked)} still points into the app bundle; started programs may break"
    return "started programs get your own library path"


def check_terminal(work):
    """The terminal Run would use has to open AND execute the command, not merely start."""
    from .terminals import _program_of, child_process_env, get_terminal_builders, launch_in_terminal
    if is_linux() and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise Skip("no display")
    marker = os.path.join(work, "terminal.txt")
    command = _write_marker(marker) + ("\nexit" if is_windows() else "\nexit 0")
    env = child_process_env()
    for var, value in json.loads(os.environ.get(_REAL_ENV, "{}")).items():
        if value is None:
            env.pop(var, None)
        else:
            env[var] = value  # the terminal runs with your real home, as it does from the app
    notes = []
    for builder in get_terminal_builders():
        ok, why = launch_in_terminal(builder, command, work, env, log=notes.append)
        if ok:
            name = _program_of(builder)
            assert _wait_for(lambda: os.path.exists(marker), 20), \
                f"{name} reported success but the command never ran. " + " ".join(notes[-2:]).strip()
            return f"{name} opened and ran the command"
        notes.append(why)
    raise AssertionError("no terminal could be started: " + "; ".join(n for n in notes if "not installed" not in n))


def check_shortcut(work):
    from . import shortcuts
    if not shortcuts.supported():
        raise Skip("Linux only")
    marker = os.path.join(work, "shortcut.txt")
    entry = _entry(command=_write_marker(marker), run_mode="silent", name="Shortcut test")
    shortcuts.create(entry)
    try:
        subprocess.run(["bash", shortcuts.script_path(entry["id"])], check=True, timeout=30)
        assert os.path.exists(marker), "the shortcut's script did not run the command"
        if shutil.which("desktop-file-validate"):
            res = subprocess.run(["desktop-file-validate", shortcuts.desktop_path(entry["id"])],
                                 capture_output=True, text=True, timeout=30)
            assert res.returncode == 0, res.stdout.strip()
    finally:
        shortcuts.remove(entry["id"])
    assert not shortcuts.exists(entry["id"]), "not removed"
    return "created, ran on its own, removed"


def check_scheduler(work):
    from . import schedule_spec
    fields, error = schedule_spec.make_spec("interval", "", 10, "08:30", "09:15")
    assert not error, error
    lines = schedule_spec.cron_schedules(dict(_entry(), **fields))
    assert lines == [("30,40,50", "8", "*"), ("0,10", "9", "*")], f"wrong schedule lines: {lines}"
    tool = "schtasks" if is_windows() else "crontab"
    assert shutil.which(tool), f"'{tool}' is not installed, so schedules can't be registered"
    return f"run times correct, {tool} available (nothing was registered)"


def check_single_instance(work):
    from . import instance
    first = instance.acquire_single_instance_lock(lambda: None, strict=True)
    try:
        assert first not in (None, instance.ALREADY_RUNNING), "could not take the lock"
        assert instance.acquire_single_instance_lock(lambda: None, strict=True) is instance.ALREADY_RUNNING, \
            "a second copy could start"
    finally:
        if first not in (None, instance.ALREADY_RUNNING):
            instance.release_single_instance_lock(first)
    return "a second copy is refused"


def check_command_line(work):
    from .data import save_data
    entry = _entry(name="From a script", command='echo "got {{word:x}}"')
    save_data({"categories": [], "commands": [entry], "settings": {}})
    res = subprocess.run(_relaunch_argv() + ["--run", "From a script", "--set", "word=hello"],
                         capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                         env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
    assert res.returncode == 0, f"exit code {res.returncode}: {res.stderr.strip()[-300:]}"
    if not (is_windows() and getattr(sys, "frozen", False)):  # a windowed Windows build has no output
        assert "got hello" in res.stdout, f"unexpected output: {res.stdout!r}"
    return "another process ran an entry by name and got its output"


def check_local_api(work):
    import threading
    import urllib.error
    import urllib.request
    from . import api
    from .data import save_data
    entry = _entry(name="over http", command="echo from-api", api_allowed=True)
    save_data({"categories": [], "commands": [entry], "settings": {}})
    server = api.make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/v1/run"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never via a proxy
        body = json.dumps({"entry": "over http"}).encode()
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {server.token}"}
        with opener.open(urllib.request.Request(url, body, headers), timeout=30) as res:
            assert "from-api" in json.load(res)["output"], "wrong output"
        try:
            opener.open(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=30)
            raise AssertionError("a request without the token was accepted")
        except urllib.error.HTTPError as e:
            assert e.code == 401, f"expected 401, got {e.code}"
    finally:
        server.shutdown()
        server.server_close()
    return "runs an allowed entry over HTTP and refuses callers without the token"


def check_ai_server(work):
    from . import mcp_server as mcp
    data = {"commands": [_entry(name="hello", command="echo from-ai", ai_allowed=True),
                         _entry(name="hidden", command="echo no")]}
    listed = [e["name"] for e in mcp.call_tool("list_entries", {}, data)["entries"]]
    assert listed == ["hello"], f"wrong entries exposed: {listed}"
    result = mcp.call_tool("run_entry", {"entry": "hello"}, data)
    assert result["exit_code"] == 0 and "from-ai" in result["output"], f"run failed: {result}"
    return "lists only allowed entries and runs them"


def check_windows_build(work):
    """Builds the real main window and the Add Entry dialog with this build's Tk, and clicks Run."""
    if is_linux() and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise Skip("no display")
    from .app import CommandVault
    from .data import save_data
    from .entry_dialog import EntryDialog
    marker = os.path.join(work, "gui.txt")
    entry = _entry(command=_write_marker(marker), run_mode="silent", name="From the window")
    save_data({"categories": [], "commands": [entry], "settings": {}})
    app = CommandVault(instance_lock=None)
    try:
        app.update()
        assert app.tree.exists(entry["id"]), "the entry is not in the list"
        app.tree.selection_set(entry["id"])
        app._run_selected()
        assert _wait_for(lambda: os.path.exists(marker), 15, pump=app.update), "Run did nothing"
        dialog = EntryDialog(app, ["Uncategorized"], entry=entry)
        app.update()
        dialog.destroy()
    finally:
        app.destroy()
    return "window, list, Run and Edit dialog work"


CHECKS = [
    ("Save and load", check_save_and_load, False),
    ("Damaged data file", check_damaged_vault_recovery, False),
    ("Silent run", check_silent_run, False),
    ("Working directory", check_working_directory, False),
    ("Script file", check_script_file, False),
    ("Stop button", check_stop, False),
    ("Background service", check_service_survives_restart, False),
    ("Input boxes", check_input_boxes, False),
    ("Environment of started programs", check_child_environment, False),
    ("Schedules", check_scheduler, False),
    ("Single instance", check_single_instance, False),
    ("Command line (--run)", check_command_line, False),
    ("Local API", check_local_api, False),
    ("AI assistant server", check_ai_server, False),
    ("App shortcuts", check_shortcut, False),
    ("Main window", check_windows_build, True),
    ("Terminal", check_terminal, True),
]


def _quiet_dialogs():
    """No check may sit waiting on a message box: print what it would have said instead."""
    from tkinter import messagebox
    shown = []

    def fake(title="", message="", **_kw):
        shown.append(f"{title}: {message}")
        return False
    for name in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel",
                 "askretrycancel"):
        setattr(messagebox, name, fake)
    return shown


def _run_checks(windows, report):
    sandbox = os.environ[_SANDBOX_MARK]
    from .data import app_config_dir, default_data_dir, _save_config
    # Refuse to run if anything would still point at the real folders.
    for path in (app_config_dir(), default_data_dir()):
        if not os.path.abspath(path).startswith(os.path.abspath(sandbox)):
            if not is_mac():
                raise SystemExit(f"Self-test aborted: {path} is outside the sandbox.")
    _save_config({"auto_update_check": False})  # the self-test makes no network requests
    shown = _quiet_dialogs()
    kind = "packaged build" if getattr(sys, "frozen", False) else "from source"
    lines = [f"Command Vault {APP_VERSION} self-test ({kind}, {sys.platform}, Python {sys.version.split()[0]})", ""]
    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0}
    for title, check, opens_windows in CHECKS:
        work = tempfile.mkdtemp(dir=sandbox)
        before = len(shown)
        try:
            if opens_windows and not windows:
                raise Skip("--no-windows")
            status, detail = "PASS", check(work)
        except Skip as e:
            status, detail = "SKIP", str(e)
        except Exception as e:  # noqa: BLE001 - every failure is a result
            where = traceback.extract_tb(e.__traceback__)[-1]
            status = "FAIL"
            detail = f"{e or type(e).__name__} [{os.path.basename(where.filename)}:{where.lineno}]"
            if len(shown) > before:
                detail += " | dialog: " + shown[-1].replace("\n", " ")
        counts[status] += 1
        lines.append(f"{status}  {title}: {detail}")
        if report:  # written as we go, so a hang still shows how far it got
            with open(report, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
    lines += ["", f"{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped"]
    text = "\n".join(lines)
    if report:
        with open(report, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    _say(text)
    return 1 if counts["FAIL"] else 0
