"""Standalone .desktop shortcuts: files written, safe quoting, refusals, and a real run of the script."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import shortcuts


def _entry(**kw):
    e = {"id": "s1", "name": "My tool", "command": "echo hi", "working_dir": "", "run_mode": "silent",
         "entry_type": "command", "admin_mode": "off"}
    e.update(kw)
    return e


@pytest.fixture
def linux(tmp_path, monkeypatch):
    monkeypatch.setattr(shortcuts, "is_linux", lambda: True)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data dir"))  # a space, to exercise quoting
    return tmp_path


@pytest.mark.skipif(os.name == "nt", reason="needs bash")
def test_shortcut_runs_without_command_vault(linux):
    work = linux / "my project"
    work.mkdir()
    path = shortcuts.create(_entry(command="pwd > out.txt\necho done", working_dir=str(work)))
    assert os.path.basename(path) == "cv-shortcut-s1.desktop"
    subprocess.run(["bash", shortcuts.script_path("s1")], check=True, timeout=20)
    assert (work / "out.txt").read_text().strip() == str(work)
    log = os.path.join(shortcuts.scripts_dir(), "s1.log")
    with open(log) as f:
        assert "done" in f.read()
    shortcuts.remove("s1")
    assert not shortcuts.exists("s1") and not os.path.exists(shortcuts.script_path("s1")) and not os.path.exists(log)


def test_desktop_file_cannot_be_injected_through_the_name(linux):
    text = shortcuts.build_desktop(_entry(name="Evil\nHidden=true\nExec=rm -rf /"))
    assert [line.split("=")[0] for line in text.splitlines()[1:]] == ["Type", "Name", "Exec", "Icon", "Terminal",
                                                                     "Categories"]


def test_terminal_mode_keeps_the_window_open(linux):
    entry = _entry(run_mode="terminal")
    assert "Terminal=true" in shortcuts.build_desktop(entry)
    assert shortcuts.build_script(entry).rstrip().endswith("exec bash")


def test_entries_that_cannot_stand_alone_are_refused(linux):
    assert "asks for values" in shortcuts.problem(_entry(command="echo {{x}}"))
    assert "passwordless" in shortcuts.problem(_entry(admin_mode="remember"))
    assert shortcuts.problem(_entry(entry_type="routine"))
    with pytest.raises(ValueError):
        shortcuts.create(_entry(command="  "))
    assert not shortcuts.exists("s1")
