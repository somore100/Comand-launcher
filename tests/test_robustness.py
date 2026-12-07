"""Startup/data robustness (malformed vaults, damaged config, missing data folder) and MCP timeouts."""
import json
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import data as cv_data
from cmdvault import mcp_server as mcp


@pytest.fixture
def home(tmp_path, monkeypatch):
    cfg_dir, data_dir = tmp_path / "cfg", tmp_path / "data"
    cfg_dir.mkdir()
    data_dir.mkdir()
    monkeypatch.setattr(cv_data, "app_config_dir", lambda: str(cfg_dir))
    monkeypatch.setattr(cv_data, "default_data_dir", lambda: str(data_dir))
    monkeypatch.setattr(cv_data, "_DATA_DIR_OVERRIDE", None)
    monkeypatch.setattr(cv_data, "_warn", lambda *a, **k: None)
    return cfg_dir, data_dir


def test_malformed_vault_fields_do_not_crash_loading():
    raw = {"categories": None, "settings": [], "commands": [
        {"name": None, "command": 5, "category": None, "run_mode": 3, "autostart": "yes",
         "schedule_window_start": 8, "routine": "x", "admin_mode": 7, "icon": None},
        "junk", 3, {"name": "ok", "command": "echo", "category": "A"}]}
    data = cv_data._normalize_vault_data(raw)
    first, second = data["commands"]
    assert first["category"] == cv_data.UNCATEGORIZED and first["run_mode"] == "terminal"
    assert first["autostart"] is False and first["routine"] == {} and first["admin_mode"] == "off"
    assert isinstance(first["name"], str) and isinstance(first["command"], str)
    assert data["categories"] == [] and data["settings"] == {} and second["category"] == "A"
    # the legacy flat-list format tolerates junk rows too
    legacy = cv_data._normalize_vault_data([None, 4, {"name": None, "command": "echo"}, {"name": "n", "command": 5}])
    assert [c["command"] for c in legacy["commands"]] == ["echo", "5"]


def test_damaged_config_keeps_the_custom_data_folder_and_the_bad_file(home):
    cfg_dir, data_dir = home
    custom = data_dir.parent / "my-vault"
    custom.mkdir()
    # a torn write of a real config: the path is JSON-escaped (backslashes doubled on Windows) like json.dump does
    (cfg_dir / "config.json").write_text('{"data_dir": %s, "other": ' % json.dumps(str(custom)))
    assert cv_data.get_data_dir() == str(custom)
    assert list(cfg_dir.glob("config.json.corrupted-*"))
    assert json.loads((cfg_dir / "config.json").read_text())["data_dir"] == str(custom)


def test_damaged_config_without_a_recoverable_folder_falls_back_and_keeps_the_file(home):
    cfg_dir, data_dir = home
    (cfg_dir / "config.json").write_text("[1, 2]")
    assert cv_data.get_data_dir() == str(data_dir)
    assert list(cfg_dir.glob("config.json.corrupted-*"))


def test_missing_custom_data_folder_is_reported_not_recreated(home):
    cfg_dir, data_dir = home
    gone = data_dir.parent / "unplugged-drive" / "vault"
    (cfg_dir / "config.json").write_text(json.dumps({"data_dir": str(gone)}))
    with pytest.raises(cv_data.DataFolderUnavailable):
        cv_data.get_data_dir()
    assert not gone.exists() and not gone.parent.exists()
    cv_data.use_default_data_dir_this_session()
    assert cv_data.get_data_dir() == str(data_dir)
    assert json.loads((cfg_dir / "config.json").read_text())["data_dir"] == str(gone)  # setting untouched


@pytest.mark.skipif(os.name == "nt", reason="uses sleep and process groups")
def test_mcp_timeout_kills_the_whole_process_group(tmp_path):
    marker = tmp_path / "finished"
    entry = {"id": "t1", "name": "slow", "entry_type": "command", "command": f"(sleep 3; touch {marker}) & wait"}
    result = mcp.run_entry_headless(entry, {}, 1)
    assert result["timed_out"] is True and result["exit_code"] is None
    time.sleep(3.5)
    assert not marker.exists()  # the child did not keep going after the timeout


@pytest.mark.skipif(os.name == "nt", reason="uses head and yes")
def test_mcp_output_is_bounded():
    entry = {"id": "t2", "name": "loud", "entry_type": "command", "command": "yes x | head -c 3000000"}
    result = mcp.run_entry_headless(entry, {}, 30)
    assert len(result["output"]) <= mcp.MAX_OUTPUT and result["output_truncated"] is True
    assert result["exit_code"] == 0
