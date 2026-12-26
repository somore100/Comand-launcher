"""data -- Where the vault lives, and loading, saving, repairing and normalizing commands.json and config.json."""
from datetime import datetime
import json
import re
from tkinter import messagebox
import os
import shutil
import sys
import tempfile
import tkinter as tk
import uuid
from . import schedule_spec
from .platform_utils import is_mac, is_windows
from .theme import DEFAULT_ICON, UNCATEGORIZED


# Data storage location (configurable, auto-organized by default)
# ---------------------------------------------------------------------------
def app_config_dir():
    """Where the small pointer config file lives (this itself is fixed --
    it's just a breadcrumb telling the app where the *real* data folder is)."""
    if is_windows():
        base = os.getenv("APPDATA", os.path.expanduser("~"))
        return os.path.join(base, "CommandVault")
    if is_mac():
        return os.path.expanduser("~/Library/Application Support/CommandVault")
    return os.path.expanduser("~/.config/command-vault")


def app_config_file():
    return os.path.join(app_config_dir(), "config.json")


def default_data_dir():
    """The organized default folder Command Vault stores its data in."""
    if is_windows():
        base = os.getenv("APPDATA", os.path.expanduser("~"))
        return os.path.join(base, "CommandVault", "data")
    if is_mac():
        return os.path.expanduser("~/Library/Application Support/CommandVault/data")
    return os.path.expanduser("~/.local/share/command-vault")


def _warn(title, message):
    try:
        messagebox.showwarning(title, message)
    except Exception:  # noqa: BLE001 - no Tk root yet (headless / MCP mode)
        print(f"[{title}] {message}", file=sys.stderr)


def _load_config():
    path = app_config_file()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if isinstance(cfg, dict):
            return cfg
        problem = "it isn't a JSON object"
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        problem = str(e)
    except OSError:
        return {}  # unreadable right now: don't treat it as damaged
    return _recover_config(path, problem)


def _recover_config(path, problem):
    """config.json is damaged (torn write, bad edit). Keep the bad file, recover the data folder path from it
    if it is still readable, and say so -- silently falling back to the default folder made a custom vault
    look empty and orphaned it."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        text = ""
    recovered = {}
    m = re.search(r'"data_dir"\s*:\s*("(?:[^"\\]|\\.)*")', text)
    if m:
        try:
            candidate = json.loads(m.group(1))
            if isinstance(candidate, str) and os.path.isdir(candidate):
                recovered["data_dir"] = candidate
        except ValueError:
            pass
    quarantined = f"{path}.corrupted-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    try:
        shutil.move(path, quarantined)
    except OSError:
        quarantined = None
    try:
        _save_config(recovered)
    except OSError:
        pass
    _warn("Command Vault",
          f"Command Vault's settings file was damaged ({problem}).\n\n"
          + (f"The bad file was kept as:\n{quarantined}\n\n" if quarantined else "")
          + (f"Your data folder was recovered: {recovered['data_dir']}" if recovered
             else "Your data folder setting couldn't be recovered, so the default folder is used. If you had "
                  "chosen a custom folder, set it again in Settings > Data Storage; your vault there is untouched."))
    return recovered


def _save_config(cfg):
    """Atomic (temp file + os.replace): config.json is written from background
    threads too, and a torn write would reset the data folder to the default."""
    os.makedirs(app_config_dir(), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".config-", suffix=".tmp", dir=app_config_dir())
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(cfg, f, indent=4)
        os.replace(tmp, app_config_file())
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------


class DataFolderUnavailable(OSError):
    """The configured data folder is missing or unusable (e.g. an unplugged drive)."""


_DATA_DIR_OVERRIDE = None


def use_default_data_dir_this_session():
    """Start with the default folder for this run only; the saved setting is left alone."""
    global _DATA_DIR_OVERRIDE
    _DATA_DIR_OVERRIDE = default_data_dir()
    os.makedirs(_DATA_DIR_OVERRIDE, exist_ok=True)


def get_data_dir():
    """Returns the folder commands.json lives in, creating the organized
    default on first run (and migrating a legacy commands.json that used
    to sit next to the script, if one is found). A custom folder that no longer
    exists is NOT recreated: that is how an unplugged drive ended up as an empty
    vault plus a stray local folder. DataFolderUnavailable is raised instead."""
    if _DATA_DIR_OVERRIDE:
        os.makedirs(_DATA_DIR_OVERRIDE, exist_ok=True)
        return _DATA_DIR_OVERRIDE
    cfg = _load_config()
    data_dir = cfg.get("data_dir")

    if not data_dir or not isinstance(data_dir, str):
        data_dir = default_data_dir()
        os.makedirs(data_dir, exist_ok=True)

        legacy = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "commands.json")
        target = os.path.join(data_dir, "commands.json")
        if os.path.exists(legacy) and not os.path.exists(target):
            try:
                shutil.copy(legacy, target)
            except OSError:
                pass

        cfg["data_dir"] = data_dir
        _save_config(cfg)
    elif not os.path.isdir(data_dir):
        raise DataFolderUnavailable(
            f"Your data folder isn't available:\n{data_dir}\n\n"
            "If it is on a drive or network share, connect it and try again.")

    return data_dir


def get_data_file():
    return os.path.join(get_data_dir(), "commands.json")


def set_data_dir(new_dir, move_existing=True):
    """Switch Command Vault's data folder, optionally moving the existing
    commands.json into the new location."""
    try:
        old_file = get_data_file()
    except DataFolderUnavailable:
        old_file = None  # the old folder is gone; just point at the new one
    os.makedirs(new_dir, exist_ok=True)
    new_file = os.path.join(new_dir, "commands.json")

    if move_existing and old_file and os.path.exists(old_file) and not os.path.exists(new_file):
        shutil.move(old_file, new_file)

    cfg = _load_config()
    cfg["data_dir"] = new_dir
    _save_config(cfg)


# ---------------------------------------------------------------------------


# Data layer
# ---------------------------------------------------------------------------
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def valid_schedule_time(value):
    return value == "" or (isinstance(value, str) and bool(_TIME_RE.match(value)))


def strip_persistence(data):
    """For vaults that came from someone else (Import): switch off everything that would
    run or arm on its own -- startup, schedules, hotkeys, AI access, admin rules and
    custom browser-profile folders -- so nothing starts without the user turning it on."""
    for cmd in data.get("commands", []):
        cmd.update(autostart=False, schedule_enabled=False, hotkey_display="", hotkey_pynput="",
                   ai_allowed=False, api_allowed=False, admin_mode="off", admin_rule_hash="", browser_profile_dir="")
    return data


_TEXT_FIELDS = {"working_dir": "", "category": UNCATEGORIZED, "icon": DEFAULT_ICON, "hotkey_display": "",
                "hotkey_pynput": "", "browser_profile_dir": "", "admin_rule_hash": ""}
_FLAG_FIELDS = ("autostart", "schedule_enabled", "browser_profile", "ai_allowed", "api_allowed")
_CHOICES = {"admin_mode": ("off", "ask", "remember")}  # anything else must not mean "elevated"
_STRING_CHOICES = {"run_mode": "terminal", "entry_type": "command"}  # unknown text is kept, other types are not


def _coerce_entry_types(cmd):
    """A hand-edited or imported vault can hold nulls and wrong types. One such field used to stop the app
    starting (and Import saved the bad vault first). Anything of the wrong type falls back to its default."""
    for key, default in _TEXT_FIELDS.items():
        value = cmd.get(key)
        if not isinstance(value, str) or (key == "category" and not value.strip()):
            cmd[key] = default
    for key in _FLAG_FIELDS:
        if key in cmd and cmd[key] is not True and cmd[key] is not False:
            cmd[key] = False
    for key, allowed in _CHOICES.items():
        if key in cmd and cmd[key] not in allowed:
            cmd[key] = allowed[0]
    for key, default in _STRING_CHOICES.items():
        if key in cmd and not isinstance(cmd[key], str):
            cmd[key] = default
    if not isinstance(cmd.get("routine", {}), dict):
        cmd["routine"] = {}


def _normalize_vault_data(raw):
    """Shared normalization for a parsed commands.json payload: migrates the
    old flat-list format and fills in defaults for any fields added since
    an entry was first saved. Used by both load_data() and vault Import."""
    # Old format: a plain list of {"name": ..., "command": ...}
    if isinstance(raw, list):
        commands = []
        categories = set()
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            command = str(entry.get("command") or "").strip()
            if not name and not command:
                continue  # drop empty legacy placeholder rows
            categories.add(UNCATEGORIZED)
            commands.append(_blank_entry(name, command))
        return {"categories": sorted(categories), "commands": commands, "settings": {}}

    if not isinstance(raw, dict):
        return {"categories": [], "commands": [], "settings": {}}
    raw.setdefault("categories", [])
    raw.setdefault("commands", [])
    raw.setdefault("settings", {})
    if not isinstance(raw["commands"], list):
        raw["commands"] = []
    if not isinstance(raw["categories"], list):
        raw["categories"] = []
    raw["categories"] = [c for c in raw["categories"] if isinstance(c, str) and c.strip()]
    if not isinstance(raw["settings"], dict):
        raw["settings"] = {}
    raw["commands"] = [c for c in raw["commands"] if isinstance(c, dict)]
    seen_ids = set()
    for cmd in raw["commands"]:
        # Ids end up in file names, cron lines and folder paths, so only plain ones are accepted.
        entry_id = cmd.get("id")
        if not isinstance(entry_id, str) or not SAFE_ID_RE.match(entry_id) or entry_id in seen_ids:
            cmd["id"] = str(uuid.uuid4())
        seen_ids.add(cmd["id"])
        for key in ("name", "command"):
            if not isinstance(cmd.get(key), str):
                cmd[key] = "" if cmd.get(key) is None else str(cmd[key])
        _coerce_entry_types(cmd)
        if not valid_schedule_time(cmd.get("schedule_time", "")):
            cmd["schedule_time"] = ""
            cmd["schedule_enabled"] = False
        schedule_spec.sanitize(cmd)
        cmd.setdefault("working_dir", "")
        cmd.setdefault("run_mode", "terminal")
        cmd.setdefault("entry_type", "command")
        cmd.setdefault("category", UNCATEGORIZED)
        cmd.setdefault("icon", DEFAULT_ICON)
        cmd.setdefault("autostart", False)
        cmd.setdefault("hotkey_display", "")
        cmd.setdefault("hotkey_pynput", "")
        cmd.setdefault("schedule_enabled", False)
        cmd.setdefault("schedule_days", [])  # empty list means "every day"
        cmd.setdefault("schedule_time", "")  # "HH:MM", 24h (the first time, or the interval window start)
        cmd.setdefault("schedule_mode", "times")  # "times" (fixed times each day) or "interval" (repeat every N min)
        cmd.setdefault("schedule_times", [])
        cmd.setdefault("schedule_interval", 0)  # minutes, for "interval"
        cmd.setdefault("schedule_window_start", "")
        cmd.setdefault("schedule_window_end", "")
        cmd.setdefault("browser_profile", False)
        cmd.setdefault("browser_profile_dir", "")  # "" = default per-entry folder
        cmd.setdefault("routine", {})  # {"steps": [...], "show_browser": bool} for entry_type "routine"
        cmd.setdefault("ai_allowed", False)  # may AI assistants run this through the MCP server?
        cmd.setdefault("api_allowed", False)  # may other programs run this through the local API?
        cmd.setdefault("admin_mode", "off")  # off | ask | remember (sudo handling)
        cmd.setdefault("admin_rule_hash", "")  # hash of the installed sudoers rule
    return raw


def load_data():
    """Load commands.json, migrating the old flat-list format if needed."""
    data_file = get_data_file()
    if not os.path.exists(data_file):
        return {"categories": [], "commands": [], "settings": {}}

    try:
        with open(data_file, "r") as f:
            raw = json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as e:
        # A partial write from a crash, a bad manual edit, or a disk issue
        # can leave commands.json unparsable. Quarantine the bad file, then
        # try the .bak that save_data() keeps (the vault as of the previous
        # save) before giving up and starting empty -- recovering silently
        # from a good recent copy beats losing everything over one bad write.
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        quarantined = f"{data_file}.corrupted-{timestamp}"
        try:
            shutil.move(data_file, quarantined)
        except OSError:
            quarantined = None

        backup_file = data_file + ".bak"
        recovered = None
        if os.path.exists(backup_file):
            try:
                with open(backup_file, "r") as f:
                    recovered = json.load(f)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                recovered = None

        try:
            if recovered is not None:
                messagebox.showwarning(
                    "Command Vault",
                    "Your commands.json file appears to be corrupted and "
                    f"couldn't be read ({e}).\n\n"
                    + (f"The bad file has been saved as:\n{quarantined}\n\n"
                       if quarantined else "")
                    + "Recovered your vault from the most recent backup instead."
                )
            else:
                messagebox.showwarning(
                    "Command Vault",
                    "Your commands.json file appears to be corrupted and "
                    f"couldn't be read ({e}).\n\n"
                    + (f"The bad file has been saved as:\n{quarantined}\n\n"
                       if quarantined else "")
                    + "No usable backup was found either. Starting with an empty vault."
                )
        except tk.TclError:
            pass  # no Tk root yet (e.g. called before mainloop is set up)

        if recovered is not None:
            recovered = _normalize_vault_data(recovered)
            try:
                save_data(recovered)  # write it back, or the next launch would find no vault
            except OSError:
                pass
            return recovered
        return {"categories": [], "commands": [], "settings": {}}

    return _normalize_vault_data(raw)


def _blank_entry(name="", command=""):
    return {
        "id": str(uuid.uuid4()),
        "name": name,
        "command": command,
        "working_dir": "",
        "run_mode": "terminal",
        "entry_type": "command",
        "category": UNCATEGORIZED,
        "icon": DEFAULT_ICON,
        "autostart": False,
        "hotkey_display": "",
        "hotkey_pynput": "",
        "schedule_enabled": False,
        "schedule_days": [],
        "schedule_time": "",
        "schedule_mode": "times",
        "schedule_times": [],
        "schedule_interval": 0,
        "schedule_window_start": "",
        "schedule_window_end": "",
        "browser_profile": False,
        "browser_profile_dir": "",
        "routine": {},
        "ai_allowed": False,
        "api_allowed": False,
        "admin_mode": "off",
        "admin_rule_hash": "",
    }


def save_data(data):
    """Writes commands.json atomically: serialize to a temp file in the same
    directory, fsync it, then os.replace() it into place. os.replace() is
    atomic on both POSIX and Windows, so a crash or power loss can only ever
    leave the OLD file intact or the NEW file fully written -- never a
    half-written commands.json. Before that swap, the previous good file
    (if any) is copied to commands.json.bak, as a second line of defense
    independent of Export/Import.

    Keep this atomic. Do not go back to a plain open(..., "w") here -- that
    reintroduces the exact corruption case _normalize_vault_data's caller
    (load_data) has to quarantine and recover from."""
    data_file = get_data_file()

    if os.path.exists(data_file):
        try:
            shutil.copy2(data_file, data_file + ".bak")
        except OSError:
            pass  # best-effort; don't block saving over a backup failure

    data_dir = os.path.dirname(data_file) or "."
    fd, tmp_path = tempfile.mkstemp(prefix=".commands-", suffix=".json.tmp", dir=data_dir)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, data_file)
    except Exception:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
