"""shortcuts -- turn an entry into a standalone app-menu shortcut (a .desktop file) on Linux.

The shortcut is a snapshot: a small script holding the entry's command plus a .desktop file that
runs it. It does not need Command Vault to be open (or installed), and editing the entry later
doesn't change it until "Shortcut" is used again. Only our own files (cv-shortcut-<id>.desktop)
are ever written or removed.
"""
import os

from .browser import browser_env_line
from .execution import program_command, quote_path, resolve_exec_command
from .placeholders import extract_placeholders
from .platform_utils import is_linux
from .privilege import ADMIN_REMEMBER, apply_admin


def supported():
    return is_linux()


def applications_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "applications")


def scripts_dir():
    """Outside Command Vault's data folder, so moving or deleting the vault leaves shortcuts working."""
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "command-vault-shortcuts")


def desktop_path(entry_id):
    return os.path.join(applications_dir(), f"cv-shortcut-{entry_id}.desktop")


def script_path(entry_id):
    return os.path.join(scripts_dir(), f"cv-{entry_id}.sh")


def exists(entry_id):
    return os.path.exists(desktop_path(entry_id))


def problem(entry):
    """Why this entry can't become a shortcut, or "" if it can."""
    if not supported():
        return "Shortcuts are only available on Linux for now."
    if entry.get("entry_type") == "routine":
        return "Routines need Command Vault's automation setup, so they can't run on their own yet."
    if entry.get("entry_type") != "appimage" and extract_placeholders(entry.get("command", "")):
        return "This entry asks for values before it runs, which only Command Vault can do."
    if entry.get("admin_mode") == ADMIN_REMEMBER:
        return ("This entry uses a passwordless sudo rule that belongs to the entry (it is removed with it). "
                "Switch administrator rights to \"Ask\" or off first.")
    if not (entry.get("command") or "").strip():
        return "This entry has no command."
    return ""


def build_script(entry):
    command = entry["command"]
    silent = entry.get("run_mode") == "silent"
    keep_open = "" if silent else "; exec bash"
    lines = ["#!/bin/bash", "# Created by Command Vault. Safe to delete."]
    if silent:
        # no window to show errors in, so keep the last run's output next to the script
        lines.append(f'exec > {quote_path(os.path.join(scripts_dir(), entry["id"] + ".log"))} 2>&1')
    working_dir = os.path.expanduser(entry.get("working_dir") or "")
    if working_dir:
        fail = 'echo "Folder not found."' + keep_open + ("; exit 1" if silent else "")
        lines.append(f"cd {quote_path(working_dir)} || {{ {fail}; }}")
    env_line = browser_env_line(entry)
    if env_line:
        lines.append(env_line)
    if entry.get("entry_type") == "appimage":
        path = command.strip()
        if path.lower().endswith(".appimage"):
            lines.append(f"chmod u+x {quote_path(path)} 2>/dev/null || true")
        exec_cmd = program_command(path)
    else:
        exec_cmd = resolve_exec_command(command)
    lines.append(apply_admin(entry, exec_cmd, silent=silent))
    if not silent:
        lines.append("exec bash")  # keep the window open, like Run does
    return "\n".join(lines) + "\n"


def _clean(text):
    """One line without control characters: a newline in a name would add keys to the file."""
    return "".join(c for c in str(text) if c.isprintable()).strip().replace("\\", "\\\\")


def _exec_argument(path):
    """Quoting rules of the Desktop Entry spec for an argument of Exec=."""
    for c in ("\\", '"', "`", "$"):
        path = path.replace(c, "\\" + c)
    path = path.replace("\\", "\\\\")  # the string-value escape is applied on top of the quoting
    return '"' + path.replace("%", "%%") + '"'


def build_desktop(entry):
    program = entry.get("entry_type") == "appimage"
    return ("[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={_clean(entry.get('name')) or 'Command'}\n"
            f"Exec=bash {_exec_argument(script_path(entry['id']))}\n"
            f"Icon={'application-x-executable' if program else 'utilities-terminal'}\n"
            f"Terminal={'false' if entry.get('run_mode') == 'silent' or program else 'true'}\n"
            "Categories=Utility;\n")


def create(entry):
    """Writes (or refreshes) the shortcut; returns the .desktop path. Raises ValueError/OSError."""
    why = problem(entry)
    if why:
        raise ValueError(why)
    if entry.get("entry_type") == "appimage":
        entry = dict(entry, run_mode="silent")  # a program opens its own window; no terminal needed
    os.makedirs(scripts_dir(), exist_ok=True)
    os.makedirs(applications_dir(), exist_ok=True)
    script = script_path(entry["id"])
    with open(script, "w", encoding="utf-8") as f:
        f.write(build_script(entry))
    os.chmod(script, 0o700)
    target = desktop_path(entry["id"])
    with open(target, "w", encoding="utf-8") as f:
        f.write(build_desktop(entry))
    os.chmod(target, 0o755)
    return target


def remove(entry_id):
    for path in (desktop_path(entry_id), script_path(entry_id), os.path.join(scripts_dir(), entry_id + ".log")):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
