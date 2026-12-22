"""cli -- run entries from scripts, terminals and other programs, without opening the window.

    command-vault --list
    command-vault --run "Backup" [--set folder=docs] [--set dry=true] [--raw]

The entry's output goes straight to the caller and its exit code is returned (2 means Command Vault
itself refused: unknown entry, bad value). Values given with --set are checked so that a program
passing them along can't slip in extra shell syntax; --raw turns that check off for your own use.
"""
import os
import subprocess
import sys

from .browser import prefix_exec_cmd
from .data import load_data
from .execution import is_program_path, program_command, resolve_exec_command
from .placeholders import extract_placeholders, fill_placeholders, placeholder_specs
from .platform_utils import is_windows
from .privilege import apply_admin

USAGE = 'usage: command-vault --list\n       command-vault --run NAME_OR_ID [--set name=value ...] [--raw]'
_TRUE, _FALSE = {"true", "yes", "on", "1"}, {"false", "no", "off", "0", ""}
# Characters that let a value change what a command does (spaces and leading "-" are handled separately).
_UNSAFE = set("`$;&|<>(){}\\\"'\n\r\x00*?[]!#%")


class CliError(Exception):
    """A problem with the request, reported to the caller (exit code 2)."""


def parse_args(argv):
    """-> (action, entry_ref, {name: value}, raw)."""
    action, ref, values, raw = None, None, {}, False
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--list":
            action = "list"
        elif arg == "--run":
            if not args:
                raise CliError("--run needs the name or id of an entry.\n" + USAGE)
            action, ref = "run", args.pop(0)
        elif arg == "--set":
            if not args or "=" not in args[0]:
                raise CliError("--set needs name=value.\n" + USAGE)
            name, _, value = args.pop(0).partition("=")
            values[name] = value
        elif arg == "--raw":
            raw = True
        else:
            raise CliError(f"Unknown option: {arg}\n{USAGE}")
    if not action:
        raise CliError(USAGE)
    return action, ref, values, raw


def find_entry(entries, ref):
    for entry in entries:
        if entry["id"] == ref:
            return entry
    matches = [e for e in entries if e["name"].strip().lower() == ref.strip().lower()]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise CliError(f"More than one entry is called '{ref}'; use its id: "
                       + ", ".join(e["id"] for e in matches))
    raise CliError(f"No entry called '{ref}'. See: command-vault --list")


def resolve_values(entry, given, raw=False):
    """Values for every input box: what the caller gave, otherwise the box's default. Never prompts."""
    command = entry.get("command", "")
    wanted = extract_placeholders(command) if entry.get("entry_type") != "appimage" else []
    unknown = set(given) - {name for name, _ in wanted}
    if unknown:
        raise CliError(f"'{entry['name']}' has no input called {', '.join(sorted(unknown))}. It takes: "
                       f"{', '.join(n for n, _ in wanted) or 'no inputs'}.")
    specs = placeholder_specs(command)
    values = {}
    for name, default in wanted:
        kind, options = specs[name]["kind"], specs[name]["options"]
        value = given.get(name, default)
        if kind == "check":
            word = value.strip().lower()
            if word in _TRUE or value == options:
                value = options
            elif word in _FALSE:
                value = ""
            else:
                raise CliError(f"'{name}' is a checkbox: use true or false.")
        elif kind == "choice":
            if name not in given and value not in options:
                value = options[0]
            elif value not in options:
                raise CliError(f"'{name}' must be one of: {', '.join(options)}.")
        elif name in given and not raw:
            _check_text(command, name, value)
        values[name] = value
    return values


def _check_text(command, name, value):
    from .mcp_server import _always_quoted  # the same quote tracking the AI server uses
    bad = sorted({c for c in value if c in _UNSAFE})
    if bad:
        raise CliError(f"The value for '{name}' contains {' '.join(map(repr, bad))}, which the shell would act "
                       f"on. Use --raw if you really mean it.")
    if value.startswith("-"):
        raise CliError(f"The value for '{name}' starts with '-', which a program would read as an option "
                       f"(--raw allows it).")
    if any(c.isspace() for c in value) and not _always_quoted(command, name):
        raise CliError(f"The value for '{name}' has spaces; put quotes around {{{{{name}}}}} in the entry, "
                       f"or use --raw.")


def build_command(entry, values):
    command = entry["command"]
    if entry.get("entry_type") == "appimage":
        if not is_program_path(command):
            raise CliError(f"Program not found: {command}")
        exec_cmd = program_command(command)
    else:
        exec_cmd = resolve_exec_command(fill_placeholders(command, values))
    return prefix_exec_cmd(entry, apply_admin(entry, exec_cmd))


def run(entry, values):
    from .terminals import child_process_env
    working_dir = os.path.expanduser(entry.get("working_dir") or "") or None
    if working_dir and not os.path.isdir(working_dir):
        raise CliError(f"Working directory not found: {working_dir}")
    command = build_command(entry, values)
    sys.stdout.flush() if sys.stdout else None
    if is_windows():
        return subprocess.call(command, shell=True, cwd=working_dir, env=child_process_env())
    code = subprocess.call(["bash", "-c", command], cwd=working_dir, env=child_process_env())
    return code if code >= 0 else 128 - code  # killed by a signal: the usual shell convention


def main(argv):
    from .mcp_server import _redirect_dialogs_to_stderr
    _redirect_dialogs_to_stderr()  # there is no window here
    try:
        action, ref, given, raw = parse_args(argv)
        try:
            entries = load_data().get("commands", [])
        except OSError as e:
            raise CliError(f"Command Vault's data folder isn't available: {e}")
        if action == "list":
            for entry in entries:
                inputs = ", ".join(n for n, _ in extract_placeholders(entry.get("command", "")))
                print(f"{entry['name']}\t{entry.get('category', '')}\t{entry['id']}"
                      + (f"\tinputs: {inputs}" if inputs else ""))
            return 0
        entry = find_entry(entries, ref)
        return run(entry, resolve_values(entry, given, raw))
    except CliError as e:
        print(f"command-vault: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
