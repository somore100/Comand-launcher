"""command-vault --run / --list: finding entries, filling values safely, and a real run."""
import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import cli


def _entry(command, **kw):
    e = {"id": "c1", "name": "Tool", "command": command, "working_dir": "", "entry_type": "command",
         "admin_mode": "off"}
    e.update(kw)
    return e


def test_arguments_are_parsed():
    assert cli.parse_args(["--run", "My tool", "--set", "a=b=c", "--raw"]) == ("run", "My tool", {"a": "b=c"}, True)
    assert cli.parse_args(["--list"])[0] == "list"
    for bad in ([], ["--run"], ["--run", "x", "--set", "novalue"], ["--run", "x", "--bogus"]):
        with pytest.raises(cli.CliError):
            cli.parse_args(bad)


def test_entries_are_found_by_name_or_id():
    entries = [_entry("a"), _entry("b", id="c2", name="Other"), _entry("c", id="c3", name="other")]
    assert cli.find_entry(entries, "tool")["id"] == "c1" and cli.find_entry(entries, "c2")["name"] == "Other"
    for bad in ("nope", "OTHER"):
        with pytest.raises(cli.CliError):
            cli.find_entry(entries, bad)


def test_values_from_another_program_cannot_add_shell_syntax():
    entry = _entry('tool {{plain}} "{{quoted}}" {{m|Mode|choice:a,b}} {{d||check:--dry}}')
    assert cli.resolve_values(entry, {}) == {"plain": "", "quoted": "", "m": "a", "d": ""}
    ok = cli.resolve_values(entry, {"plain": "/srv/data", "quoted": "two words", "m": "b", "d": "true"})
    assert ok == {"plain": "/srv/data", "quoted": "two words", "m": "b", "d": "--dry"}
    for bad in ({"plain": "x; rm -rf ~"}, {"plain": "$(id)"}, {"plain": "two words"}, {"plain": "-o"},
                {"quoted": 'a" ; id "'}, {"m": "c"}, {"d": "maybe"}, {"nope": "1"}):
        with pytest.raises(cli.CliError):
            cli.resolve_values(entry, bad)
    assert cli.resolve_values(entry, {"plain": "-o x"}, raw=True)["plain"] == "-o x"


@pytest.mark.skipif(os.name == "nt", reason="needs bash")
def test_run_returns_output_and_the_entrys_exit_code(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    code = ("import sys; from cmdvault import cli; "
            "sys.exit(cli.run(%r, {'w': 'hello'}))" % _entry("pwd; echo {{w}}; exit 3", working_dir=str(work)))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    res = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=30)
    assert res.returncode == 3 and res.stdout.split() == [str(work), "hello"], res.stderr
