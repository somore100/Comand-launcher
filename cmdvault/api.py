"""api -- a small local web API so other programs on this computer can run entries you allow.

    command-vault --api [--port 8737]      start it (it runs until stopped)
    command-vault --api --show-token       print the secret token

Deliberately narrow: off unless you start it, listens on 127.0.0.1 only, every request needs the token,
requests coming from web pages are refused, only entries ticked "Let other programs run this" are visible,
and entries with administrator rights (or that call sudo) never are. It can't create, change or delete.

    GET  /v1/entries
    GET  /v1/last-run?entry=NAME_OR_ID
    POST /v1/run        {"entry": "NAME_OR_ID", "inputs": {"name": "value"}, "timeout_seconds": 60}
"""
import hmac
import json
import os
import secrets
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import mcp_server as mcp
from .config import APP_VERSION
from .data import app_config_dir, load_data
from .runstatus import read_run_log_tail, read_run_status

DEFAULT_PORT = 8737
MAX_BODY = 64 * 1024
MAX_PARALLEL_RUNS = 4
_run_slots = threading.BoundedSemaphore(MAX_PARALLEL_RUNS)


def token_path():
    return os.path.join(app_config_dir(), "api-token")


def load_or_create_token():
    os.makedirs(app_config_dir(), exist_ok=True)
    path = token_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            token = f.read().strip()
        if len(token) >= 32:
            return token
        os.remove(path)  # empty or damaged: make a new one
    except FileNotFoundError:
        pass
    token = secrets.token_urlsafe(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # readable by you only, from the start
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(token + "\n")
    return token


def log_call(entry_name, result):
    try:
        with open(os.path.join(app_config_dir(), "api-log.txt"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')}  {json.dumps(entry_name)}  -> {result}\n")
    except OSError:
        pass


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Handler(BaseHTTPRequestHandler):
    server_version = "CommandVault"
    sys_version = ""
    timeout = 15  # a client that stops sending must not hold a thread for ever

    def log_message(self, fmt, *args):
        if sys.stderr:  # a windowed Windows build has none
            sys.stderr.write("api: " + (fmt % args) + "\n")

    def _reply(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _check_caller(self):
        # A web page can make your browser send requests to 127.0.0.1. Browsers mark those with Origin or
        # Sec-Fetch-Site, and a rebound domain name shows up in Host: refuse all of them.
        port = self.server.server_address[1]
        if self.headers.get("Host", "") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            raise ApiError(403, "Use http://127.0.0.1 to reach this API.")
        if self.headers.get("Origin") is not None or self.headers.get("Sec-Fetch-Site") is not None:
            raise ApiError(403, "Requests from web pages are not accepted.")
        given = self.headers.get("Authorization", "")
        expected = f"Bearer {self.server.token}"
        if not hmac.compare_digest(given.encode("utf-8", "replace"), expected.encode("utf-8")):
            raise ApiError(401, "Missing or wrong token (command-vault --api --show-token).")

    def _entries(self):
        try:
            data = load_data()
        except OSError as e:
            raise ApiError(503, f"The data folder isn't available: {e}")
        return mcp.allowed_entries(data, flag="api_allowed")

    def _find(self, ref):
        try:
            return mcp.find_entry(self._entries(), ref)
        except mcp.ToolError as e:
            raise ApiError(404, str(e).replace("Use list_entries", "Use GET /v1/entries"))

    def _handle(self, work):
        try:
            self._check_caller()
            self._reply(200, work())
        except ApiError as e:
            self._reply(e.status, {"error": str(e)})
        except mcp.ToolError as e:
            self._reply(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001 - never drop the connection without an answer
            self.log_message("error: %r", e)
            self._reply(500, {"error": "Command Vault hit an internal error."})

    def do_GET(self):
        url = urlsplit(self.path)

        def work():
            if url.path == "/v1/entries":
                return {"version": APP_VERSION, "entries": [mcp.describe_entry(e) for e in self._entries()]}
            if url.path == "/v1/last-run":
                entry = self._find((parse_qs(url.query).get("entry") or [""])[0])
                status = read_run_status(entry["id"])
                if status is None:
                    raise ApiError(404, "This entry has no recorded run yet.")
                return {"exit_code": status["exit_code"], "when": status["when"],
                        "output": read_run_log_tail(entry["id"], mcp.MAX_OUTPUT)}
            raise ApiError(404, "Unknown address.")
        self._handle(work)

    def do_POST(self):
        # Take in the (size-capped) body before answering: refusing with unread data still on the socket makes
        # some systems reset the connection, so the caller would see a network error instead of the reason.
        try:
            declared = int(self.headers.get("Content-Length", ""))
        except ValueError:
            declared = -1
        try:
            raw = self.rfile.read(declared) if 0 <= declared <= MAX_BODY else b""
        except OSError:
            return

        def work():
            if urlsplit(self.path).path != "/v1/run":
                raise ApiError(404, "Unknown address.")
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                raise ApiError(415, "Send Content-Type: application/json.")
            if declared < 0:
                raise ApiError(411, "Content-Length is required.")
            if declared > MAX_BODY:
                raise ApiError(413, "Request too large.")
            try:
                body = json.loads(raw.decode("utf-8"))
                ref = body["entry"]
                timeout = int(body.get("timeout_seconds") or mcp.DEFAULT_TIMEOUT)
                assert isinstance(ref, str)
            except (ValueError, KeyError, TypeError, AssertionError, AttributeError):
                raise ApiError(400, 'Send JSON like {"entry": "name", "inputs": {}}.')
            entry = self._find(ref)
            values = mcp.check_inputs(entry, body.get("inputs"))
            if not _run_slots.acquire(blocking=False):
                raise ApiError(429, f"Already running {MAX_PARALLEL_RUNS} entries; try again shortly.")
            try:
                result = mcp.run_entry_headless(entry, values, max(1, min(timeout, mcp.MAX_TIMEOUT)))
            finally:
                _run_slots.release()
            log_call(entry["name"], f"exit {result['exit_code']}" + (" (timed out)" if result["timed_out"] else ""))
            return result
        self._handle(work)


def make_server(port=DEFAULT_PORT, token=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)  # this computer only, never the network
    server.daemon_threads = True
    server.token = token or load_or_create_token()
    return server


def main(argv):
    mcp._redirect_dialogs_to_stderr()
    if "--show-token" in argv:
        print(load_or_create_token())
        return 0
    port = DEFAULT_PORT
    if "--port" in argv:
        try:
            port = int(argv[argv.index("--port") + 1])
            assert 1024 <= port <= 65535
        except (ValueError, IndexError, AssertionError):
            print("command-vault: --port needs a number from 1024 to 65535.", file=sys.stderr)
            return 2
    try:
        server = make_server(port)
    except OSError as e:
        print(f"command-vault: couldn't listen on port {port}: {e}", file=sys.stderr)
        return 1
    print(f"Command Vault API on http://127.0.0.1:{port}  (token: {token_path()})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
