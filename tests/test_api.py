"""The local API: opt-in entries only, token required, web pages and odd requests refused."""
import http.client
import json
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import api
from cmdvault import data as cv_data

TOKEN = "t" * 40


def _entry(name, command, **kw):
    e = cv_data._blank_entry(name, command)
    e.update(kw)
    return e


@pytest.fixture
def server(tmp_path, monkeypatch):
    entries = [_entry("hello", 'echo "hi {{who:world}}"', api_allowed=True),
               _entry("ai only", "echo ai", ai_allowed=True),
               _entry("root", "sudo true", api_allowed=True)]
    monkeypatch.setattr(api, "load_data", lambda: {"commands": entries})
    monkeypatch.setattr(api, "app_config_dir", lambda: str(tmp_path))
    srv = api.make_server(0, token=TOKEN)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _call(srv, method, path, body=None, token=TOKEN, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=20)
    head = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        head["Content-Type"] = "application/json"
    head.update(headers or {})
    conn.request(method, path, body=json.dumps(body) if isinstance(body, dict) else body, headers=head)
    res = conn.getresponse()
    out = res.status, json.loads(res.read())
    conn.close()
    return out


def test_only_opted_in_entries_are_listed_and_run(server):
    try:
        status, body = _call(server, "GET", "/v1/entries")
        assert status == 200 and [e["name"] for e in body["entries"]] == ["hello"]
        status, body = _call(server, "POST", "/v1/run", {"entry": "hello", "inputs": {"who": "api"}})
        assert status == 200 and body["exit_code"] == 0 and "hi api" in body["output"]
        for name in ("ai only", "root", "nothing"):
            assert _call(server, "POST", "/v1/run", {"entry": name})[0] == 404
    finally:
        server.shutdown()
        server.server_close()


def test_strangers_and_web_pages_are_refused(server):
    try:
        run = {"entry": "hello"}
        assert _call(server, "GET", "/v1/entries", token=None)[0] == 401
        assert _call(server, "POST", "/v1/run", run, token="x" * 40)[0] == 401
        for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"},
                        {"Host": "evil.example"}):
            assert _call(server, "POST", "/v1/run", run, headers=headers)[0] == 403, headers
        assert _call(server, "POST", "/v1/run", "{}", headers={"Content-Type": "text/plain"})[0] == 415
        assert _call(server, "POST", "/v1/run", "not json")[0] == 400
        # only the declared size is sent large, so no half-sent body can upset the connection
        assert _call(server, "POST", "/v1/run", "x", headers={"Content-Length": str(api.MAX_BODY + 1)})[0] == 413
        assert _call(server, "POST", "/v1/run", {"entry": "hello", "inputs": {"who": "a; id"}})[0] == 400
        assert _call(server, "GET", "/v1/nothing")[0] == 404
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.shutdown()
        server.server_close()


def test_token_is_private_and_stable(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "app_config_dir", lambda: str(tmp_path))
    first = api.load_or_create_token()
    assert len(first) >= 32 and api.load_or_create_token() == first
    if os.name != "nt":
        assert os.stat(api.token_path()).st_mode & 0o077 == 0
