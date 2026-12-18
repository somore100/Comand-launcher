"""Silent-run tracking (running / Stop) and the lock that keeps crontab edits from overlapping."""
import json
import os
import subprocess
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import scheduling as cv_sched
from cmdvault import terminals as cv_terminals

posix_only = pytest.mark.skipif(os.name == "nt", reason="uses sleep and process groups")


def _wait_for(cond, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


@posix_only
def test_silent_run_is_tracked_and_can_be_stopped():
    entry = {"id": "bg-test-1", "name": "Sleeper", "command": "sleep 30", "run_mode": "silent",
             "entry_type": "command", "admin_mode": "off"}
    messages = []
    cv_terminals.run_entry(entry, log=messages.append)
    try:
        assert cv_terminals.running_count("bg-test-1") == 1
        assert "bg-test-1" in cv_terminals.running_ids()
        assert cv_terminals.stop_entry("bg-test-1") == 1
        assert _wait_for(lambda: cv_terminals.running_count("bg-test-1") == 0)
        assert _wait_for(lambda: any("stopped" in m or "finished" in m for m in messages))
        assert "bg-test-1" not in cv_terminals.running_ids()
    finally:
        cv_terminals.stop_entry("bg-test-1")


@posix_only
def test_silent_run_that_finishes_is_forgotten_and_reports_exit_code():
    entry = {"id": "bg-test-2", "name": "Quick", "command": "echo hello; exit 3", "run_mode": "silent",
             "entry_type": "command", "admin_mode": "off"}
    messages = []
    cv_terminals.run_entry(entry, log=messages.append)
    assert _wait_for(lambda: any("exit code 3" in m for m in messages))
    assert any("hello" in m for m in messages)
    assert _wait_for(lambda: "bg-test-2" not in cv_terminals.running_ids())


def test_stop_entry_with_nothing_running_returns_zero():
    assert cv_terminals.stop_entry("never-started") == 0


def test_schedule_changes_do_not_overlap(monkeypatch):
    active, overlaps = [0], []

    def fake(entry, enabled):
        active[0] += 1
        if active[0] > 1:
            overlaps.append(True)
        time.sleep(0.05)
        active[0] -= 1
    monkeypatch.setattr(cv_sched, "_set_entry_schedule", fake)
    threads = [threading.Thread(target=cv_sched.set_entry_schedule, args=({"id": str(i)}, True)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not overlaps


@posix_only
def test_launch_in_terminal_reports_missing_and_failing_terminals():
    env = os.environ.copy()
    ok, why = cv_terminals.launch_in_terminal(lambda c: ["no-such-terminal-xyz", c], "echo", None, env)
    assert not ok and "not installed" in why
    ok, why = cv_terminals.launch_in_terminal(lambda c: ["sh", "-c", "echo boom >&2; exit 3"], "echo", None, env)
    assert not ok and "code 3" in why and "boom" in why
    ok, _ = cv_terminals.launch_in_terminal(lambda c: ["sh", "-c", "exit 0"], "echo", None, env)
    assert ok
    # A silent non-zero exit is the user's own command's exit code coming back through the terminal (foot does
    # this): the terminal worked, so no other terminal may be tried (it would run the command twice).
    ok, _ = cv_terminals.launch_in_terminal(lambda c: ["sh", "-c", "exit 3"], "echo", None, env)
    assert ok
    ok, _ = cv_terminals.launch_in_terminal(lambda c: ["sleep", "2"], "echo", None, env)
    assert ok  # still running after the short wait = it came up


def test_terminals_are_ordered_for_the_desktop(monkeypatch):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME")
    order = [cv_terminals._program_of(b) for b in cv_terminals._ordered_for_desktop(cv_terminals.TERMINAL_BUILDERS)]
    assert order[:3] == ["ptyxis", "kgx", "gnome-terminal"]
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    order = [cv_terminals._program_of(b) for b in cv_terminals._ordered_for_desktop(cv_terminals.TERMINAL_BUILDERS)]
    assert order[0] == "konsole"


@posix_only
def test_silent_run_survives_non_utf8_output_and_finishes():
    entry = {"id": "bg-test-3", "name": "Binary", "run_mode": "silent", "entry_type": "command", "admin_mode": "off",
             "command": "printf 'a\\377b\\n'; head -c 300000 /dev/zero | tr '\\0' x; echo; echo done"}
    messages = []
    cv_terminals.run_entry(entry, log=messages.append)
    assert _wait_for(lambda: any("finished (exit code 0)" in m for m in messages), 15)
    assert any("done" in m for m in messages)


@posix_only
def test_second_instance_lock_is_reported_as_already_running(tmp_path, monkeypatch):
    from cmdvault import instance as cv_instance
    monkeypatch.setattr(cv_instance, "app_config_dir", lambda: str(tmp_path))
    first = cv_instance.acquire_single_instance_lock(lambda: None, strict=True)
    try:
        assert first not in (None, cv_instance.ALREADY_RUNNING)
        assert cv_instance.acquire_single_instance_lock(lambda: None, strict=True) is cv_instance.ALREADY_RUNNING
        assert cv_instance.acquire_single_instance_lock(lambda: None) is None  # old behaviour unchanged
    finally:
        cv_instance.release_single_instance_lock(first)


def test_children_get_the_original_library_path_not_pyinstallers(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/command-vault/_internal")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/usr/lib/custom")
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "/opt/command-vault")
    env = cv_terminals.child_process_env()
    assert env["LD_LIBRARY_PATH"] == "/usr/lib/custom" and "LD_LIBRARY_PATH_ORIG" not in env
    assert "_PYI_APPLICATION_HOME_DIR" not in env
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG")
    assert "LD_LIBRARY_PATH" not in cv_terminals.child_process_env()


@posix_only
def test_a_terminal_killed_by_a_signal_counts_as_failed():
    ok, why = cv_terminals.launch_in_terminal(lambda c: ["sh", "-c", "kill -9 $$"], "echo", None, os.environ.copy())
    assert not ok and "signal" in why


@pytest.fixture
def run_home(tmp_path, monkeypatch):
    from cmdvault import background as cv_bg
    from cmdvault import runstatus
    monkeypatch.setattr(runstatus, "app_config_dir", lambda: str(tmp_path))
    return cv_bg


@posix_only
def test_background_job_is_found_again_after_a_restart_and_can_be_stopped(run_home):
    cv_bg = run_home
    entry = {"id": "bg-test-4", "name": "Service", "command": "sleep 30", "run_mode": "silent",
             "entry_type": "command", "admin_mode": "off"}
    cv_terminals.run_entry(entry, log=lambda _m: None)
    try:
        assert cv_bg.is_running("bg-test-4")
        cv_bg._PROCS.clear()  # what a restarted Command Vault no longer remembers: only the pid file is left
        assert cv_bg.is_running("bg-test-4") and "bg-test-4" in cv_bg.running_ids()
        assert cv_bg.stop("bg-test-4") == 1
        assert _wait_for(lambda: not cv_bg.is_running("bg-test-4"))
    finally:
        cv_bg.stop("bg-test-4")


@posix_only
def test_a_reused_pid_is_never_treated_as_our_job_or_killed(run_home):
    cv_bg = run_home
    os.makedirs(cv_bg.run_status_dir(), exist_ok=True)
    victim = subprocess.Popen(["sleep", "30"])
    try:
        with open(cv_bg.pid_path("old-job"), "w") as f:
            json.dump({"pid": victim.pid, "start": "not-the-real-start-time", "name": "old"}, f)
        assert not cv_bg.is_running("old-job")
        assert cv_bg.stop("old-job") == 0
        assert victim.poll() is None  # untouched
        assert not os.path.exists(cv_bg.pid_path("old-job"))
    finally:
        victim.kill()
        victim.wait()


@posix_only
def test_starting_a_running_service_again_is_refused(run_home):
    cv_bg = run_home
    entry = {"id": "bg-test-5", "name": "Once", "command": "sleep 30", "run_mode": "silent",
             "entry_type": "command", "admin_mode": "off"}
    messages = []
    cv_terminals.run_entry(entry, log=messages.append)
    try:
        cv_terminals.run_entry(entry, log=messages.append)
        assert any("already running" in m for m in messages)
        assert cv_terminals.running_count("bg-test-5") == 1
    finally:
        cv_bg.stop("bg-test-5")
        _wait_for(lambda: not cv_bg.is_running("bg-test-5"))
