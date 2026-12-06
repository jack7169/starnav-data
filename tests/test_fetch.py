import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pipeline import config
from pipeline.fetch import Fetcher, FetchError


def _start(state):
    """A local HTTP server driven by state["mode"]; it records each request's Authorization."""

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            state["hits"] += 1
            state.setdefault("auth", []).append(self.headers.get("Authorization"))
            mode = state["mode"]
            if mode == "redirect-once":
                state["mode"] = "echo"
                self.send_response(302)
                self.send_header("Location", state["location"])
                self.end_headers()
            elif mode in ("500", "403", "404", "429"):
                self.send_response(int(mode))
                self.end_headers()
            elif mode == "etag":
                if self.headers.get("If-None-Match") == '"x"':
                    self.send_response(304)
                    self.send_header("ETag", '"x"')
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.send_header("ETag", '"x"')
                    self.end_headers()
                    self.wfile.write(b"hello")
            elif mode == "204":
                self.send_response(204)
                self.end_headers()
            elif mode == "short":
                self.send_response(200)
                self.send_header("Content-Length", "100")
                self.end_headers()
                self.wfile.write(b"x" * 10)
                self.wfile.flush()
                self.close_connection = True
            elif mode == "big":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"x" * 2000)
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(self.headers.get("User-Agent", "").encode())

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{srv.server_port}/"
    return srv


@pytest.fixture
def server():
    state = {"hits": 0, "mode": "echo"}
    srv = _start(state)
    yield state
    srv.shutdown()
    srv.server_close()


def test_authorization_not_carried_to_another_host_on_redirect(server):
    other = {"hits": 0, "mode": "echo"}
    srv = _start(other)                                     # same address, another port
    try:
        server["mode"], server["location"] = "redirect-once", other["url"] + "moved"
        res = Fetcher(sleep=lambda s: None).get(server["url"], max_bytes=1000,
                                                headers={"Authorization": "Bearer secret"})
        assert res.body.decode() == config.USER_AGENT
        assert server["auth"] == ["Bearer secret"] and other["auth"] == [None]
    finally:
        srv.shutdown()
        srv.server_close()


def test_authorization_kept_on_a_same_host_redirect(server):
    server["mode"], server["location"] = "redirect-once", server["url"] + "moved"
    Fetcher(sleep=lambda s: None).get(server["url"], max_bytes=1000,
                                      headers={"Authorization": "Bearer secret"})
    assert server["auth"] == ["Bearer secret", "Bearer secret"]


def test_sends_user_agent(server):
    res = Fetcher(sleep=lambda s: None).get(server["url"], max_bytes=1000)
    assert res.body.decode() == config.USER_AGENT


def test_conditional_get_returns_304(server):
    server["mode"] = "etag"
    f = Fetcher(sleep=lambda s: None)
    first = f.get(server["url"], max_bytes=1000)
    assert first.status == 200 and first.etag == '"x"'
    second = f.get(server["url"], max_bytes=1000, etag=first.etag)
    assert second.status == 304 and second.body is None


def test_oversize_body_raises(server):
    server["mode"] = "big"
    with pytest.raises(FetchError):
        Fetcher(sleep=lambda s: None).get(server["url"], max_bytes=1000)


def test_requests_are_spaced(server):
    now = [100.0]
    sleeps = []

    def sleep(s):
        sleeps.append(s)
        now[0] += s

    f = Fetcher(clock=lambda: now[0], sleep=sleep)
    f.get(server["url"], max_bytes=1000)
    f.get(server["url"], max_bytes=1000)
    assert len(sleeps) == 1 and sleeps[0] >= 0.99


def test_server_error_retries_then_raises(server):
    server["mode"] = "500"
    sleeps = []
    f = Fetcher(sleep=sleeps.append, clock=lambda: 0.0)
    with pytest.raises(FetchError):
        f.get(server["url"], max_bytes=1000)
    assert server["hits"] == 3
    assert [s for s in sleeps if s >= 5] == [5.0, 10.0]


@pytest.mark.parametrize("code, words", [("404", "HTTP 404"), ("403", "HTTP 403 Forbidden"),
                                         ("429", "HTTP 429 Too Many Requests")])
def test_client_error_fails_after_one_request(server, code, words):
    server["mode"] = code
    sleeps = []
    f = Fetcher(sleep=sleeps.append, clock=lambda: 0.0)
    with pytest.raises(FetchError, match=f"{words}.*not retried"):
        f.get(server["url"], max_bytes=1000)
    assert server["hits"] == 1
    assert [s for s in sleeps if s >= 5] == []


def test_truncated_body_retries_then_raises(server):
    server["mode"] = "short"
    sleeps = []
    f = Fetcher(sleep=sleeps.append, clock=lambda: 0.0)
    with pytest.raises(FetchError):
        f.get(server["url"], max_bytes=1000)
    assert server["hits"] == 3
    assert [s for s in sleeps if s >= 5] == [5.0, 10.0]


def test_non_200_success_status_raises(server):
    server["mode"] = "204"
    with pytest.raises(FetchError):
        Fetcher(sleep=lambda s: None).get(server["url"], max_bytes=1000)
