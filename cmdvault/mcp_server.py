"""mcp_server -- let AI assistants use Command Vault through the Model Context Protocol.

Start it with `command-vault --mcp` (an MCP client launches this itself, talking
JSON-RPC over stdin/stdout). Nothing is exposed by default: an entry is only
visible and runnable here when you tick "Let AI assistants run this entry" in
its Edit dialog. Tools:

  list_entries  the entries you allowed, with the inputs ({{placeholders}}) each takes
  run_entry     run one of them (no window) and return its exit code and output
  get_last_run  the last result of a scheduled entry (same data as the Last run button)

Deliberately NOT possible: creating, editing or deleting entries, running entries
that need administrator rights, or running anything you haven't allowed. Input
values from the AI are rejected if they contain shell syntax, so they can't change
what the command does (no shell characters, no leading "-", no absolute or ".." paths). Entries whose command
calls sudo/pkexec/doas are never exposed. Every AI run is appended to mcp-log.txt in Command Vault's
settings folder.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from .config import APP_NAME, APP_VERSION
from .data import app_config_dir, load_data
from .execution import is_program_path, program_command, resolve_exec_command
from .placeholders import PLACEHOLDER_RE, extract_placeholders, fill_placeholders, placeholder_labels, placeholder_specs
from .runstatus import read_run_log_tail, read_run_status

PROTOCOL_VERSION = "2024-11-05"
MAX_OUTPUT = 16 * 1024
DEFAULT_TIMEOUT = 60
MAX_TIMEOUT = 600
UNSAFE_VALUE_CHARS = set("`$;&|<>(){}\\\"'\n\r\x00*?[]~!#%")

TOOLS = [
    {
        "name": "list_entries",
        "description": "List the Command Vault entries the user has allowed AI assistants to run, with the "
                       "inputs each one takes.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "run_entry",
        "description": "Run one allowed Command Vault entry (no window) and return its exit code and output. "
                       "Use list_entries first to see names and inputs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entry": {"type": "string", "description": "Entry name (or id)."},
                "inputs": {"type": "object", "description": "Values for the entry's inputs, by name.",
                           "additionalProperties": {"type": "string"}},
                "timeout_seconds": {"type": "integer", "description": f"Stop after this long (default "
                                    f"{DEFAULT_TIMEOUT}, max {MAX_TIMEOUT})."},
            },
            "required": ["entry"],
        },
    },
    {
        "name": "get_last_run",
        "description": "Result (exit code, time, output) of the last scheduled run of an allowed entry.",
        "inputSchema": {"type": "object", "properties": {"entry": {"type": "string"}}, "required": ["entry"]},
    },
]


class ToolError(Exception):
    """A problem to report back to the AI as a tool error (not a protocol error)."""


# ---------------------------------------------------------------------------
# Which entries are exposed
# ---------------------------------------------------------------------------
_ELEVATION_RE = re.compile(r"(?<![\w./-])(sudo|pkexec|doas)(?![\w-])")


def allowed_entries(data, flag="ai_allowed"):
    """Entries the user opted in. Entries that need admin rights are never exposed, and neither are entries
    whose command calls sudo/pkexec/doas by hand (the admin setting is only 'off' for those)."""
    return [e for e in data.get("commands", [])
            if e.get(flag) and e.get("admin_mode", "off") == "off"
            and not _ELEVATION_RE.search(e.get("command", ""))]


def find_entry(entries, ref):
    ref = (ref or "").strip()
    for e in entries:
        if e["id"] == ref:
            return e
    matches = [e for e in entries if e["name"].strip().lower() == ref.lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ToolError(f"More than one allowed entry is called '{ref}'; use its id.")
    raise ToolError(f"No allowed entry called '{ref}'. Use list_entries to see what is available.")


def _describe_input(name, default, label, spec):
    info = {"name": name, "default": default, "label": label}
    if spec and spec["kind"] == "choice":
        info.update(type="choice", choices=spec["options"])
    elif spec and spec["kind"] == "check":
        info.update(type="checkbox", flag=spec["options"], note="pass true to add the flag, false to leave it out")
    elif spec and spec["kind"] in ("file", "folder"):
        info.update(type=spec["kind"])
    return info


_TRUE = {"true", "yes", "on", "1"}
_FALSE = {"false", "no", "off", "0", ""}


def describe_entry(entry):
    inputs = extract_placeholders(entry.get("command", "")) if entry.get("entry_type") != "routine" else []
    labels = placeholder_labels(entry.get("command", ""))
    specs = placeholder_specs(entry.get("command", ""))
    return {
        "id": entry["id"],
        "name": entry["name"],
        "category": entry.get("category", ""),
        "type": entry.get("entry_type", "command"),
        "inputs": [_describe_input(n, d, labels.get(n, ""), specs.get(n)) for n, d in inputs],
        "scheduled": bool(entry.get("schedule_enabled")),
    }


def _quote_state_at(command, index):
    """Which quote ('\'' or '"') the shell would be inside at command[index], or None if outside any."""
    state, i = None, 0
    while i < index:
        c = command[i]
        if state is None:
            if c == "\\":
                i += 1  # escaped character
            elif c in ("'", '"'):
                state = c
        elif state == '"':
            if c == "\\":
                i += 1
            elif c == '"':
                state = None
        elif c == "'":
            state = None
        i += 1
    return state


def _always_quoted(command, name):
    """True when every {{name}} in the command really sits inside quotes (tracked with the shell's own rules, so
    '""{{x}}""' does not count), so spaces in a value stay one argument."""
    found = False
    for m in PLACEHOLDER_RE.finditer(command):
        if m.group(1) != name:
            continue
        found = True
        if _quote_state_at(command, m.start()) is None:
            return False
    return found


def check_inputs(entry, inputs):
    """Validated {name: value} for the entry's placeholders, or ToolError."""
    inputs = inputs or {}
    if not isinstance(inputs, dict):
        raise ToolError("'inputs' must be an object of name: value.")
    wanted = extract_placeholders(entry.get("command", "")) if entry.get("entry_type") != "routine" else []
    names = {n for n, _d in wanted}
    unknown = set(inputs) - names
    if unknown:
        raise ToolError(f"Unknown input(s): {', '.join(sorted(unknown))}. This entry takes: "
                        f"{', '.join(sorted(names)) or 'no inputs'}.")
    values = {}
    specs = placeholder_specs(entry.get("command", ""))
    for name, default in wanted:
        spec = specs.get(name) or {"kind": "text", "options": None}
        if name not in inputs:
            # the user's own default is trusted
            if spec["kind"] == "choice":
                default = default if default in spec["options"] else spec["options"][0]
            elif spec["kind"] == "check":
                default = spec["options"] if default.strip().lower() in _TRUE else ""
            values[name] = default
            continue
        if spec["kind"] == "choice":
            if str(inputs[name]) not in spec["options"]:
                raise ToolError(f"'{name}' must be one of: {', '.join(spec['options'])}.")
            values[name] = str(inputs[name])
            continue
        if spec["kind"] == "check":
            word = str(inputs[name]).strip().lower()
            if word in _TRUE or str(inputs[name]) == spec["options"]:
                values[name] = spec["options"]
            elif word in _FALSE:
                values[name] = ""
            else:
                raise ToolError(f"'{name}' is a checkbox: pass true or false.")
            continue
        value = str(inputs[name])
        if "\\" in value or value.startswith("/") or ".." in re.split(r"[/\\]", value):
            raise ToolError(f"The value for '{name}' looks like a path outside the command's own folder "
                            f"(a leading '/', a '..' segment or a backslash); an assistant may only supply plain "
                            f"words, names or URLs.")
        if value.startswith("-"):
            raise ToolError(f"The value for '{name}' starts with '-', which a program would read as an option.")
        if any(c.isspace() for c in value) and not _always_quoted(entry.get("command", ""), name):
            raise ToolError(f"The value for '{name}' contains spaces, which would split it into several "
                            f"arguments; use a single word.")
        bad = sorted({c for c in value if c in UNSAFE_VALUE_CHARS})
        if bad:
            raise ToolError(f"The value for '{name}' contains characters that could change what the command "
                            f"does ({' '.join(repr(c) for c in bad)}); use plain text.")
        values[name] = value
    return values


# ---------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------
def _clean_env():
    env = os.environ.copy()
    for var in ("APPIMAGE", "APPDIR", "ARGV0", "OWD"):
        env.pop(var, None)
    return env


def build_command(entry, values):
    command = entry["command"]
    if entry.get("entry_type") == "appimage":
        if not is_program_path(command):
            raise ToolError(f"Program not found: {command}")
        exec_cmd = program_command(command)
    else:
        exec_cmd = resolve_exec_command(fill_placeholders(command, values))
    from .browser import prefix_exec_cmd
    return prefix_exec_cmd(entry, exec_cmd)


def log_ai_run(entry, values, result):
    try:
        with open(os.path.join(app_config_dir(), "mcp-log.txt"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')}  {entry['name']}  inputs={json.dumps(values)}  "
                    f"-> {result}\n")
    except OSError:
        pass


def _kill_group(proc):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (OSError, ProcessLookupError):
        try:
            proc.kill()
        except OSError:
            pass


def run_entry_headless(entry, values, timeout):
    working_dir = entry.get("working_dir") or None
    if working_dir and not os.path.isdir(working_dir):
        raise ToolError(f"Working directory not found: {working_dir}")
    cmd = build_command(entry, values)
    started = time.time()
    proc = subprocess.Popen(cmd, shell=True, cwd=working_dir, env=_clean_env(), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=(os.name != "nt"))
    keep = MAX_OUTPUT * 4  # bytes: enough for MAX_OUTPUT characters of any text, bounded however much is printed
    tail, total = bytearray(), [0]

    def drain():
        try:
            while True:
                chunk = proc.stdout.read(65536)
                if not chunk:
                    return
                total[0] += len(chunk)
                tail.extend(chunk)
                if len(tail) > keep:
                    del tail[:len(tail) - keep]
        except (OSError, ValueError):
            pass

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_group(proc)  # the whole group: a shell's children used to keep running after the "timeout"
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    reader.join(timeout=5)
    text = bytes(tail).decode("utf-8", "replace")
    return {"exit_code": None if timed_out else proc.returncode, "timed_out": timed_out,
            "seconds": round(time.time() - started, 1), "output": text[-MAX_OUTPUT:],
            "output_truncated": total[0] > len(tail) or len(text) > MAX_OUTPUT}


# ---------------------------------------------------------------------------
# Tool dispatch
# ---------------------------------------------------------------------------
def call_tool(name, arguments, data=None):
    """Runs a tool; returns a JSON-able result or raises ToolError."""
    if data is None:
        try:
            data = load_data()
        except OSError as e:
            raise ToolError(f"Command Vault's data folder isn't available: {e}")
    entries = allowed_entries(data)
    arguments = arguments or {}
    if name == "list_entries":
        return {"entries": [describe_entry(e) for e in entries]}
    if name == "run_entry":
        entry = find_entry(entries, arguments.get("entry"))
        values = check_inputs(entry, arguments.get("inputs"))
        try:
            timeout = int(arguments.get("timeout_seconds") or DEFAULT_TIMEOUT)
        except (TypeError, ValueError):
            raise ToolError("timeout_seconds must be a whole number.")
        timeout = max(1, min(timeout, MAX_TIMEOUT))
        result = run_entry_headless(entry, values, timeout)
        log_ai_run(entry, values, f"exit {result['exit_code']}" + (" (timed out)" if result["timed_out"] else ""))
        return result
    if name == "get_last_run":
        entry = find_entry(entries, arguments.get("entry"))
        status = read_run_status(entry["id"])
        if status is None:
            raise ToolError("This entry has no recorded scheduled run yet.")
        return {"exit_code": status["exit_code"], "when": status["when"],
                "output": read_run_log_tail(entry["id"], MAX_OUTPUT)}
    raise ToolError(f"Unknown tool: {name}")


def handle_message(msg, data=None):
    """One JSON-RPC message in, response dict out (None for notifications)."""
    method, msg_id, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if method is None:
        return None  # a response to something we never sent
    if msg_id is None:
        return None  # notification (e.g. notifications/initialized)
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": APP_NAME.lower().replace(" ", "-"), "version": APP_VERSION}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            payload = call_tool(params.get("name"), params.get("arguments"), data)
            result = {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}], "isError": False}
        except ToolError as e:
            result = {"content": [{"type": "text", "text": str(e)}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _redirect_dialogs_to_stderr():
    """Library code (e.g. corrupt-vault recovery) may call tkinter message boxes; there is no
    window in MCP mode and stdout carries the protocol, so send them to stderr instead."""
    from tkinter import messagebox

    def to_stderr(title=None, message=None, *a, **k):
        print(f"[{title}] {message}", file=sys.stderr, flush=True)
        return True
    for name in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel"):
        setattr(messagebox, name, to_stderr)


def serve(stdin=None, stdout=None):
    """Blocking stdio loop: one JSON message per line."""
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    _redirect_dialogs_to_stderr()
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("not an object")
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            try:
                reply = handle_message(msg)
            except Exception as e:  # noqa: BLE001 - never crash the loop on a bad request
                reply = {"jsonrpc": "2.0", "id": msg.get("id"),
                         "error": {"code": -32603, "message": f"Internal error: {e}"}}
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
    return 0


def client_config_snippet():
    """JSON an MCP client (Claude Desktop, Claude Code, ...) needs to start this server."""
    if getattr(sys, "frozen", False) and not os.environ.get("APPIMAGE"):
        command, args = sys.executable, ["--mcp"]
    elif os.environ.get("APPIMAGE"):
        command, args = os.environ["APPIMAGE"], ["--mcp"]
    else:
        command, args = sys.executable, [os.path.abspath(sys.argv[0]), "--mcp"]
    return json.dumps({"mcpServers": {"command-vault": {"command": command, "args": args}}}, indent=2)
