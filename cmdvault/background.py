"""background -- runs entries silently in the background so they keep going when Command Vault closes.

A background run is a detached shell (its own session) that writes the entry's output to its log file and its
exit code to its status file, the same files scheduled runs use ("Last run" shows them). A small pid file per
entry lets Command Vault show the entry as running, stop it, and pick it up again after a restart. The window
only follows the log to show live output; closing the window leaves the job running.

POSIX only (Linux, macOS). Windows keeps the older pipe-based runs in terminals.py.
"""
import json
import os
import signal
import subprocess
import threading
import time

from .runstatus import (MAX_LOG_BYTES, log_path, posix_status_wrapper, read_run_status, run_status_dir,
                        status_path)

_PROCS = {}          # entry id -> Popen started by this window (so finished ones are reaped)
_LOCK = threading.RLock()
LOG_CAP = 4 * 1024 * 1024   # the window empties a log that grows past this while it is following it


def pid_path(entry_id):
    return os.path.join(run_status_dir(), f"{entry_id}.pid")


def _start_token(pid):
    """Something that changes if the pid is reused by another process (so a stale pid file can't make us
    treat, or kill, an unrelated program)."""
    try:
        if os.path.exists("/proc/self/stat"):
            with open(f"/proc/{pid}/stat", "rb") as f:
                data = f.read().decode("latin-1")
            return data[data.rindex(")") + 2:].split()[19]
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True,
                             timeout=5).stdout.strip()
        return out or None
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def _is_zombie(pid):
    """Finished but not yet collected by its parent: kill(pid, 0) still succeeds on it."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            data = f.read().decode("latin-1")
        return data[data.rindex(")") + 2:].split()[0] == "Z"
    except (OSError, ValueError, IndexError):
        return False


def _read_info(entry_id):
    try:
        with open(pid_path(entry_id), "r", encoding="utf-8") as f:
            info = json.load(f)
        return info if isinstance(info, dict) and isinstance(info.get("pid"), int) else None
    except (OSError, ValueError):
        return None


def _remove_pid(entry_id):
    try:
        os.remove(pid_path(entry_id))
    except OSError:
        pass


def is_running(entry_id):
    with _LOCK:
        proc = _PROCS.get(entry_id)
        if proc is not None:
            if proc.poll() is None:
                return True
            _PROCS.pop(entry_id, None)  # finished and reaped
            _remove_pid(entry_id)
            return False
    info = _read_info(entry_id)
    if not info:
        return False
    try:
        os.kill(info["pid"], 0)
    except ProcessLookupError:
        _remove_pid(entry_id)
        return False
    except PermissionError:
        return False  # somebody else's process
    except OSError:
        return False
    if _is_zombie(info["pid"]):
        _remove_pid(entry_id)
        return False
    token = info.get("start")
    if not token or _start_token(info["pid"]) != token:
        _remove_pid(entry_id)  # the pid now belongs to something else (or can't be verified): never touch it
        return False
    return True


def running_ids():
    try:
        names = os.listdir(run_status_dir())
    except OSError:
        return set()
    return {n[:-4] for n in names if n.endswith(".pid") and is_running(n[:-4])}


def start(entry_id, name, exec_cmd, working_dir, env, emit):
    """Starts the run detached and follows its log in the background. Raises OSError if it can't start."""
    if is_running(entry_id):
        emit(f'  "{name}" is already running. Stop it first if you want to start it again.')
        return None
    os.makedirs(run_status_dir(), exist_ok=True)
    script = "\n".join(["#!/bin/bash"] + posix_status_wrapper(entry_id, [exec_cmd])) + "\n"
    started = time.time()
    proc = subprocess.Popen(["bash", "-c", script], cwd=working_dir, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    with _LOCK:
        _PROCS[entry_id] = proc
    with open(pid_path(entry_id), "w", encoding="utf-8") as f:
        json.dump({"pid": proc.pid, "start": _start_token(proc.pid), "name": name, "time": started}, f)
    emit(f'  (running in the background — it keeps going if you close Command Vault; '
         f'select "{name}" and click Stop to end it)')
    threading.Thread(target=_follow, args=(entry_id, name, emit, started, 0), daemon=True).start()
    return proc


def adopt(entries, emit):
    """After Command Vault starts: pick up jobs an earlier window left running, and show their live output."""
    for entry in entries:
        entry_id = entry.get("id")
        if not entry_id or not is_running(entry_id):
            continue
        info = _read_info(entry_id) or {}
        try:
            offset = os.path.getsize(log_path(entry_id))
        except OSError:
            offset = 0
        emit(f'  "{entry.get("name", "entry")}" is still running from before.')
        threading.Thread(target=_follow, args=(entry_id, entry.get("name", "entry"), emit,
                                               info.get("time", time.time()), offset), daemon=True).start()


def _follow(entry_id, name, emit, started, offset):
    """Shows new log lines as they appear; when the job ends, reports its exit code."""
    path = log_path(entry_id)
    buffer = b""

    def drain():
        nonlocal offset, buffer
        try:
            size = os.path.getsize(path)
            if size < offset:
                offset = 0  # the file was emptied
            if size == offset:
                return
            with open(path, "rb") as f:
                f.seek(offset)
                chunk = f.read(1 << 20)
            offset += len(chunk)
            buffer += chunk
        except OSError:
            return
        *lines, buffer = buffer.split(b"\n")
        for line in lines:
            emit(f'  [{name}] {line.decode("utf-8", "replace").rstrip()}')
        if offset > LOG_CAP:
            try:
                os.truncate(path, 0)  # the job appends, so it carries on writing at the new end
                offset = 0
            except OSError:
                pass

    while is_running(entry_id):
        drain()
        time.sleep(0.3)
    for _ in range(5):  # the last output can land just after the process exits
        drain()
        time.sleep(0.05)
    if buffer:
        emit(f'  [{name}] {buffer.decode("utf-8", "replace").rstrip()}')
    status = read_run_status(entry_id)
    if status and status["mtime"] >= started - 1:
        emit(f'  ■ "{name}" finished (exit code {status["exit_code"]})')
        return
    # No fresh status file: the shell was killed (Stop, logout, kill -9) before it could write one.
    try:
        with open(status_path(entry_id), "w", encoding="utf-8") as f:
            f.write("143\n" + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
    except OSError:
        pass
    emit(f'  ■ "{name}" was stopped (exit code 143)')


def stop(entry_id):
    """Ends the entry's background run (the whole process group). Returns 1 if there was one to stop."""
    if not is_running(entry_id):
        return 0
    info = _read_info(entry_id)
    with _LOCK:
        proc = _PROCS.get(entry_id)
    pid = proc.pid if proc is not None else (info or {}).get("pid")
    if not pid:
        return 0

    def kill(sig):
        try:
            os.killpg(os.getpgid(pid), sig)
        except (OSError, ProcessLookupError):
            try:
                os.kill(pid, sig)
            except OSError:
                pass
    kill(signal.SIGTERM)

    def force():
        for _ in range(50):  # up to 5 s for a polite exit, then insist
            if not is_running(entry_id):
                return
            time.sleep(0.1)
        kill(signal.SIGKILL)
    threading.Thread(target=force, daemon=True).start()
    return 1
