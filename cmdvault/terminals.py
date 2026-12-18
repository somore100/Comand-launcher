"""terminals -- Runs entries: terminal detection and launch, silent background runs and stopping them."""
from tkinter import messagebox
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
from . import background
from .browser import prefix_exec_cmd
from .data import _load_config
from .execution import is_program_path, program_command, resolve_exec_command
from .privilege import ADMIN_REMEMBER, apply_admin, command_allowed, find_sudo_calls
from .placeholders import (PlaceholderDialog, extract_placeholders, fill_placeholders, placeholder_labels,
                           placeholder_specs)


# Terminal selection: auto-detect, or a user-chosen/custom preference
# ---------------------------------------------------------------------------
NAMED_LINUX_TERMINALS = {
    "GNOME Terminal": lambda cmd: ["gnome-terminal", "--", "bash", "-c", cmd + "\nexec bash"],
    "Konsole": lambda cmd: ["konsole", "-e", "bash", "-c", cmd + "\nexec bash"],
    "Xfce Terminal": lambda cmd: ["xfce4-terminal", "-e", "bash", "-c", cmd + "\nexec bash"],
    "COSMIC Terminal": lambda cmd: ["cosmic-term", "-e", "bash", "-c", cmd + "\nexec bash"],
    "xterm": lambda cmd: ["xterm", "-e", "bash", "-c", cmd + "\nexec bash"],
    "Alacritty": lambda cmd: ["alacritty", "-e", "bash", "-c", cmd + "\nexec bash"],
    "kitty": lambda cmd: ["kitty", "bash", "-c", cmd + "\nexec bash"],
    "Terminator": lambda cmd: ["terminator", "-x", "bash", "-c", cmd + "\nexec bash"],
    "Ptyxis": lambda cmd: ["ptyxis", "--", "bash", "-c", cmd + "\nexec bash"],
    "GNOME Console": lambda cmd: ["kgx", "--", "bash", "-c", cmd + "\nexec bash"],
    "foot": lambda cmd: ["foot", "bash", "-c", cmd + "\nexec bash"],
    "WezTerm": lambda cmd: ["wezterm", "start", "--", "bash", "-c", cmd + "\nexec bash"],
}

TERMINAL_BUILDERS = [
    lambda cmd: ["cosmic-term", "-e", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["gnome-terminal", "--", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["konsole", "-e", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["xfce4-terminal", "-e", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["ptyxis", "--", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["kgx", "--", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["foot", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["wezterm", "start", "--", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["x-terminal-emulator", "-e", "bash", "-c", cmd + "\nexec bash"],
    lambda cmd: ["osascript", "-e", 'tell application "Terminal" to activate',
                 "-e", 'tell application "Terminal" to do script ' + json.dumps(cmd)],
    lambda cmd: ["wt", "cmd", "/k", cmd],
    lambda cmd: ["cmd", "/k", cmd],
]


def custom_terminal_builder(template):
    def build(cmd):
        # Split the template first, then substitute, so spaces/quotes in the command stay one argument.
        return [part.replace("%CMD%", cmd) for part in shlex.split(template)]
    return build


def get_terminal_builders():
    """Preferred terminal first (if configured), falling back to the full
    auto-detect list either way, for robustness."""
    cfg = _load_config()
    pref = cfg.get("preferred_terminal", "auto")
    builders = []
    if pref == "custom":
        template = cfg.get("custom_terminal_template", "").strip()
        if template:
            builders.append(custom_terminal_builder(template))
    elif pref in NAMED_LINUX_TERMINALS:
        builders.append(NAMED_LINUX_TERMINALS[pref])
    builders.extend(_ordered_for_desktop(TERMINAL_BUILDERS))
    return builders


def _program_of(builder):
    try:
        return builder("true")[0]
    except Exception:  # noqa: BLE001
        return ""


def _ordered_for_desktop(builders):
    """On GNOME the desktop's own terminal (Ptyxis on current Fedora, GNOME Console, gnome-terminal) goes
    first; on KDE it is Konsole. Terminals that aren't installed are tried last, not first."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    if "GNOME" in desktop:
        prefer = ["ptyxis", "kgx", "gnome-terminal"]
    elif "KDE" in desktop:
        prefer = ["konsole"]
    elif "XFCE" in desktop:
        prefer = ["xfce4-terminal"]
    else:
        prefer = []
    rank = {name: i for i, name in enumerate(prefer)}
    return sorted(builders, key=lambda b: (rank.get(_program_of(b), len(prefer)),))


def launch_in_terminal(builder, exec_cmd, working_dir, env, log=None):
    """Starts one terminal. Returns (True, "") if it came up, or (False, reason) if it is missing or
    exited with an error straight away, so the caller can try the next one."""
    argv = builder(exec_cmd)
    if not argv or shutil.which(argv[0]) is None:
        return False, f"{argv[0] if argv else '?'} is not installed"
    if os.name == "nt":
        subprocess.Popen(argv, cwd=working_dir, env=env)  # unchanged on Windows
        return True, ""
    with tempfile.TemporaryFile("w+") as errfile:  # a file, not a pipe: a long-lived terminal can't block on it
        proc = subprocess.Popen(argv, cwd=working_dir, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=errfile, text=True)
        try:
            code = proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            return True, ""  # still running: a terminal window that stays open
        errfile.seek(0)
        err = errfile.read().strip().splitlines()
        if log:
            log(f"  {argv[0]} returned {code}" + (f" and printed: {err[-1]}" if err else " (no output)"))
        if code is not None and code < 0:
            return False, f"{argv[0]} was killed by signal {-code}"
        if code == 0 or not err:
            # Exit 0 = handed to an already-running terminal app. A non-zero exit with nothing printed is
            # the user's own command's exit code coming back through (foot does this): the terminal worked,
            # so do NOT try another one -- that would run the command a second time.
            return True, ""
    return False, f"{argv[0]} exited with code {code}" + (f": {err[-1]}" if err else "")


APPIMAGE_RUNTIME_ENV_VARS = ("APPIMAGE", "APPDIR", "ARGV0", "OWD")


def child_process_env():
    """Environment to launch a user's entry with. When Command Vault itself
    is running as an AppImage, the AppImage runtime sets APPIMAGE/APPDIR/
    ARGV0/OWD on our own process, and subprocess.Popen inherits the full
    parent environment by default -- so every script or app we launch would
    otherwise also see (for example) APPIMAGE=/path/to/CommandVault.AppImage,
    regardless of whether it has anything to do with AppImages. A launched
    entry that happens to also check that variable then behaves as if it
    were itself running from inside CommandVault's AppImage -- wrong, and
    genuinely confusing to debug since it only reproduces when launched via
    Command Vault's own AppImage build, not when run standalone. Strip
    Command Vault's own AppImage-runtime variables before handing the
    environment to a child."""
    env = os.environ.copy()
    for var in APPIMAGE_RUNTIME_ENV_VARS:
        env.pop(var, None)
    if getattr(sys, "frozen", False):
        # A PyInstaller build points LD_LIBRARY_PATH / DYLD_LIBRARY_PATH at its own bundled libraries (and
        # keeps the user's original in *_ORIG). Anything we start (a terminal, the user's program) would then
        # load OUR copies of system libraries and can crash or silently fail. Give children the original.
        for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "LIBPATH"):
            original = env.pop(var + "_ORIG", None)
            if original is not None:
                env[var] = original
            else:
                env.pop(var, None)
        for var in [v for v in env if v.startswith("_PYI_") or v in ("_MEIPASS2", "PYINSTALLER_RESET_ENVIRONMENT")]:
            env.pop(var, None)
    return env


# Silent-mode processes that are still running, by entry id, so the app can show "running" and stop them.
_RUNNING = {}
_RUNNING_LOCK = threading.Lock()


def running_count(entry_id):
    with _RUNNING_LOCK:
        legacy = len([p for p in _RUNNING.get(entry_id, []) if p.poll() is None])
    return legacy + (1 if background.is_running(entry_id) else 0)


def running_ids():
    with _RUNNING_LOCK:
        legacy = {i for i, procs in _RUNNING.items() if any(p.poll() is None for p in procs)}
    return legacy | background.running_ids()


def _kill_tree(proc):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)  # started with start_new_session
    except (OSError, ProcessLookupError):
        try:
            proc.terminate()
        except OSError:
            pass


def stop_entry(entry_id):
    """Stops every silent run of this entry that is still going. Returns how many were stopped."""
    stopped = background.stop(entry_id) if os.name != "nt" else 0
    with _RUNNING_LOCK:
        procs = [p for p in _RUNNING.get(entry_id, []) if p.poll() is None]
    for proc in procs:
        _kill_tree(proc)
    return stopped + len(procs)


def run_entry(entry, log=None):
    """Runs an entry. `log`, if given, is called with short status strings
    for the console panel -- e.g. the resolved command, working dir, and
    (for silent mode) live output as it's produced."""
    def emit(msg):
        if log:
            log(msg)

    command = entry["command"]
    working_dir = entry.get("working_dir") or None
    run_mode = entry.get("run_mode", "terminal")
    entry_type = entry.get("entry_type", "command")
    entry_name = entry.get("name", "entry")

    if working_dir and not os.path.isdir(working_dir):
        messagebox.showerror("Working directory not found", working_dir)
        return

    if entry_type != "appimage":
        placeholders = extract_placeholders(command)
        if placeholders:
            dialog = PlaceholderDialog(entry_name, placeholders, command=command, labels=placeholder_labels(command),
                                       specs=placeholder_specs(command))
            dialog.wait_window()
            if dialog.result is None:
                emit(f'Cancelled "{entry_name}" (values not filled in)')
                return
            command = fill_placeholders(command, dialog.result)

    if entry_type == "appimage":
        if not is_program_path(command):
            messagebox.showerror("Program not found", command)
            return
        if os.path.isfile(command) and not command.lower().endswith((".desktop", ".exe", ".lnk", ".msi")):
            try:
                os.chmod(command, os.stat(command).st_mode | 0o100)  # owner-execute only
            except OSError as e:
                messagebox.showwarning("Couldn't set executable bit", str(e))
        exec_cmd = program_command(command)
    else:
        exec_cmd = resolve_exec_command(command)

    exec_cmd = apply_admin(entry, exec_cmd, silent=(run_mode == "silent"))
    if entry.get("admin_mode") == ADMIN_REMEMBER:
        calls, _ = find_sudo_calls(command)
        missing = [a for u, a in calls if not command_allowed(u, a)]
        if missing:
            emit("  \u26A0 No passwordless rule is active for: "
                 + "; ".join(" ".join(a) for a in missing)
                 + " \u2014 open Edit and Save this entry to set it up.")

    try:
        exec_cmd = prefix_exec_cmd(entry, exec_cmd)
    except OSError as e:
        messagebox.showerror("Browser profile folder", f"Couldn't create the browser profile folder:\n{e}")
        return

    emit(f'\u25B6 Running "{entry_name}" \u2014 {run_mode} mode' + (f' \u00b7 cwd: {working_dir}' if working_dir else ''))
    emit(f'  $ {exec_cmd}')

    if run_mode == "silent" and os.name != "nt":
        entry_id = entry.get("id") or entry_name
        try:
            background.start(entry_id, entry_name, exec_cmd, working_dir, child_process_env(), emit)
        except OSError as e:
            emit(f'  \u2717 Failed to launch "{entry_name}": {e}')
            _on_ui_thread(lambda: messagebox.showerror("Failed to launch", str(e)))
        return

    if run_mode == "silent":
        try:
            proc = subprocess.Popen(
                exec_cmd,
                shell=True,
                cwd=working_dir,
                env=child_process_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                text=True,
                encoding="utf-8",
                errors="replace",  # one odd byte in the output must not stop us reading (the job would hang on a full pipe)
                bufsize=1,
            )
        except Exception as e:
            emit(f'  \u2717 Failed to launch "{entry_name}": {e}')
            messagebox.showerror("Failed to launch", str(e))
            return

        entry_id = entry.get("id") or entry_name
        with _RUNNING_LOCK:
            _RUNNING.setdefault(entry_id, []).append(proc)
        emit(f'  (running in the background \u2014 select "{entry_name}" and click Stop to end it)')

        def reader():
            try:
                for line in proc.stdout:
                    emit(f'  [{entry_name}] {line.rstrip()}')
            except Exception:
                pass
            finally:
                try:  # keep draining so the job can never block on a full pipe
                    while proc.stdout.read(65536):
                        pass
                except Exception:
                    pass
            code = proc.wait()
            with _RUNNING_LOCK:
                procs = _RUNNING.get(entry_id, [])
                if proc in procs:
                    procs.remove(proc)
                if not procs:
                    _RUNNING.pop(entry_id, None)
            emit(f'  \u25A0 "{entry_name}" finished (exit code {code})')
        threading.Thread(target=reader, daemon=True).start()
        return

    def open_terminal():
        _open_in_terminal(exec_cmd, working_dir, entry_name, emit)
    threading.Thread(target=open_terminal, daemon=True).start()  # a launch can take up to ~0.5 s per terminal tried
    return


_ui_poster = None


def set_ui_poster(fn):
    """The app registers a function that runs a callable on the Tk thread, so dialogs from worker threads are safe."""
    global _ui_poster
    _ui_poster = fn


def _on_ui_thread(fn):
    if _ui_poster:
        _ui_poster(fn)
    else:
        fn()


def _open_in_terminal(exec_cmd, working_dir, entry_name, emit):
    problems = []
    for builder in get_terminal_builders():
        try:
            ok, why = launch_in_terminal(builder, exec_cmd, working_dir, child_process_env(), log=emit)
        except (OSError, ValueError) as e:
            ok, why = False, str(e)
        if ok:
            emit(f'  \u2192 Opened in terminal ({_program_of(builder)})')
            return
        if "is not installed" not in why:
            problems.append(why)
            emit(f'  \u26A0 {why} \u2014 trying another terminal')

    emit(f'  \u2717 No terminal found for "{entry_name}"')
    message = ("No supported terminal emulator could be started on this system."
               + ("\n\n" + "\n".join(problems) if problems else "")
               + "\n\nYou can pick one in Settings > Terminal.")
    _on_ui_thread(lambda: messagebox.showerror("No terminal found", message))


# ---------------------------------------------------------------------------
