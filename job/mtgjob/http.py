"""HTTP mínimo con la biblioteca estándar: User-Agent propio, reintentos y pausa entre llamadas."""
from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.request

USER_AGENT = "mtg-commander-analyzer/1.0 (+https://github.com/parsiomnium/mtg-commander)"
ACCEPT = "application/json;q=0.9,*/*;q=0.8"

_last_call: dict[str, float] = {}


def _throttle(host: str, min_interval: float) -> None:
    now = time.monotonic()
    wait = _last_call.get(host, 0) + min_interval - now
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.monotonic()


def request_json(url: str, *, method: str = "GET", body=None, headers: dict | None = None,
                 min_interval: float = 0.12, retries: int = 5, timeout: float = 60):
    host = url.split("/")[2]
    data = None
    hdrs = {"User-Agent": USER_AGENT, "Accept": ACCEPT, "Accept-Encoding": "gzip"}
    if headers:
        hdrs.update(headers)
    if body is not None:
        data = json.dumps(body).encode()
        hdrs.setdefault("Content-Type", "application/json")
    last_err = None
    for attempt in range(retries):
        _throttle(host, min_interval)
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            last_err = e
            if e.code in (429, 500, 502, 503, 504):
                retry_after = e.headers.get("Retry-After") if e.headers else None
                try:
                    wait = float(retry_after) if retry_after else 0
                except ValueError:
                    wait = 0
                time.sleep(max(wait, 3 * (attempt + 1)))
                continue
            detail = e.read()[:500].decode(errors="replace")
            raise RuntimeError(f"{method} {url} -> HTTP {e.code}: {detail}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{method} {url} falló tras {retries} intentos: {last_err}")
