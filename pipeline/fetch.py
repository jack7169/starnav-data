"""Polite HTTP client: User-Agent, request spacing, size limits, retries. urllib only."""
import http.client
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from pipeline.config import MIN_REQUEST_INTERVAL_S, USER_AGENT

_BACKOFF_S = (5.0, 10.0)
_REFUSED = {403: "Forbidden (the server refuses this client)", 429: "Too Many Requests (rate limited)"}


class FetchError(Exception):
    """A source could not be fetched (status, size, or network failure)."""


class SourceFormatError(Exception):
    """A source answered, but with the wrong content."""


@dataclass(frozen=True)
class Fetched:
    status: int
    body: bytes | None
    etag: str | None
    last_modified: str | None


def _origin(url: str) -> tuple[str, str, int | None]:
    parts = urllib.parse.urlsplit(url)
    scheme = parts.scheme.lower()
    return scheme, (parts.hostname or "").lower(), parts.port or {"http": 80, "https": 443}.get(scheme)


class _NoCredentialsElsewhere(urllib.request.HTTPRedirectHandler):
    """Follows redirects, but never carries an Authorization header to another scheme, host or
    port (urllib's own handler copies every header to wherever the redirect points)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and _origin(new.full_url) != _origin(req.full_url):
            new.remove_header("Authorization")
        return new


class Fetcher:
    def __init__(self, user_agent=USER_AGENT, min_interval_s=MIN_REQUEST_INTERVAL_S,
                 timeout_s=60.0, retries=2, clock=time.monotonic, sleep=time.sleep):
        self.user_agent = user_agent
        self.min_interval_s = min_interval_s
        self.timeout_s = timeout_s
        self.retries = retries
        self._clock = clock
        self._sleep = sleep
        self._last_start: float | None = None
        self._opener = urllib.request.build_opener(_NoCredentialsElsewhere)

    def _space(self) -> None:
        if self._last_start is not None:
            wait = self.min_interval_s - (self._clock() - self._last_start)
            if wait > 0:
                self._sleep(wait)
        self._last_start = self._clock()

    def get(self, url: str, *, max_bytes: int, etag=None, last_modified=None,
            headers: dict | None = None) -> Fetched:
        hdrs = {"User-Agent": self.user_agent}
        if etag:
            hdrs["If-None-Match"] = etag
        if last_modified:
            hdrs["If-Modified-Since"] = last_modified
        hdrs.update(headers or {})
        last_err = "unknown error"
        for attempt in range(self.retries + 1):
            if attempt:
                self._sleep(_BACKOFF_S[min(attempt - 1, len(_BACKOFF_S) - 1)])
            self._space()
            req = urllib.request.Request(url, headers=hdrs)
            try:
                with self._opener.open(req, timeout=self.timeout_s) as resp:
                    if resp.status != 200:
                        raise FetchError(f"{url}: unexpected HTTP status {resp.status}")
                    body = resp.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        raise FetchError(f"{url}: body exceeds {max_bytes} bytes")
                    expected = resp.headers.get("Content-Length")
                    if expected and expected.isdigit() and len(body) < int(expected):
                        raise http.client.IncompleteRead(body, int(expected) - len(body))
                    return Fetched(resp.status, body, resp.headers.get("ETag"),
                                   resp.headers.get("Last-Modified"))
            except urllib.error.HTTPError as e:
                if e.code == 304:
                    return Fetched(304, None, e.headers.get("ETag") or etag,
                                   e.headers.get("Last-Modified") or last_modified)
                if 400 <= e.code < 500:   # asking again cannot help, and is impolite after a refusal
                    what = _REFUSED.get(e.code, e.reason or "client error")
                    raise FetchError(f"{url}: HTTP {e.code} {what}, not retried") from e
                last_err = f"HTTP {e.code}"
            except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
                last_err = str(e) or type(e).__name__
        raise FetchError(f"{url}: {last_err} after {self.retries + 1} attempts")
