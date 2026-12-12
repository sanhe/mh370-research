"""Small, synchronous v1 client with a fixed origin and no redirect handling."""

from __future__ import annotations

import http.client
import json
import re
from typing import Any
from urllib.parse import urlencode, urlsplit
from uuid import UUID

Document = dict[str, Any]
MAX_REQUEST = 65_536
MAX_RESPONSE = 1_048_576
ACCEPTED_STATUSES = ("published", "pending")
# An unchanged retry can return a later review decision.
RECEIPT_STATUSES = ACCEPTED_STATUSES + (
    "invalid",
    "corrections",
    "rejected",
    "appealed",
    "escalated",
    "withdrawn",
)


class ResearchError(Exception):
    """Invalid input, protocol or remote failure."""


def identifier(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}", value):
        raise ResearchError("Invalid resource identifier")
    return value


def json_equal(left: object, right: object) -> bool:
    """Compare decoded JSON, where true and false are distinct from 1 and 0."""
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(json_equal(v, right[k]) for k, v in left.items())
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            json_equal(x, y) for x, y in zip(left, right, strict=True)
        )
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    return left == right


def document(raw: bytes) -> Document:
    def unique(pairs: list[tuple[str, Any]]) -> Document:
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ResearchError("Duplicate JSON key")
        return obj

    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        # Python's parser accepts non-finite numbers by default, even with parse_constant set.
        json.dumps(result, allow_nan=False)
    except (ValueError, RecursionError) as exc:
        raise ResearchError("Invalid JSON") from exc
    if not isinstance(result, dict):
        raise ResearchError("Expected a JSON object")
    return result


class Client:
    """Supply an origin only, e.g. http://127.0.0.1:8080. No ambient credentials or proxies."""

    def __init__(self, origin: str, token: str | None = None, *, timeout: float = 10):
        if not origin or re.search(r"[\s\\?#\x00-\x1f\x7f]", origin):
            raise ResearchError("Set MH370_URL to a trusted server origin")
        parsed = urlsplit(origin)
        if not parsed.hostname or parsed.username is not None or parsed.path not in ("", "/"):
            raise ResearchError("Provide only a scheme, host and optional port in MH370_URL")
        if parsed.scheme != "https" and not (
            parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        ):
            raise ResearchError("HTTPS required outside loopback")
        if token is not None and not re.fullmatch(r"[!-~]{1,2048}", token):
            raise ResearchError("Invalid token format")
        self._host = parsed.hostname
        self._port = parsed.port
        self._https = parsed.scheme == "https"
        self._token = token
        self._timeout = timeout

    def _request(
        self,
        path: str,
        data: Document | None = None,
        *,
        key: str | None = None,
        authenticated: bool = False,
    ) -> Document:
        headers = {"Accept": "application/json", "User-Agent": "open-search-mh370/1.0"}
        body = None
        if data is not None or authenticated:
            if not self._token:
                raise ResearchError("Set MH370_TOKEN for authenticated requests")
            headers["Authorization"] = "Bearer " + self._token
        if data is not None:
            body = json.dumps(data, allow_nan=False, separators=(",", ":"), ensure_ascii=False).encode()
            if len(body) > MAX_REQUEST:
                raise ResearchError("Request exceeds 64 KiB")
            headers["Content-Type"] = "application/json"
        if key is not None:
            headers["Idempotency-Key"] = str(UUID(key))
        transport = http.client.HTTPSConnection if self._https else http.client.HTTPConnection
        conn = transport(self._host, self._port, timeout=self._timeout)
        try:
            conn.request(
                "GET" if data is None else "POST", "/api/v1" + path, body=body, headers=headers
            )
            response = conn.getresponse()
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ResearchError("Response exceeds 1 MiB")
            if response.status not in (200, 201):
                # Never print arbitrary HTML, control characters or echoed credentials.
                reason = "Request failed"
                try:
                    error = document(raw).get("error")
                    if isinstance(error, str):
                        reason = json.dumps(error[:250])
                except ResearchError:
                    pass
                if self._token:
                    reason = reason.replace(self._token, "[redacted]")
                raise ResearchError(f"HTTP {response.status}: {reason}")
            return document(raw)
        except (OSError, http.client.HTTPException) as exc:
            raise ResearchError(f"Connection failed ({type(exc).__name__})") from exc
        finally:
            conn.close()

    def protocol(self) -> Document:
        return self._request("/protocol")

    def spec(self) -> Document:
        return self._request("/openapi.json")

    def map(self) -> Document:
        return self._request("/map")

    def _search(
        self, path: str, kind: str, q: str, category: str, offset: int, record_id: str | None = None
    ) -> Document:
        if len(q) > 180 or offset < 0:
            raise ResearchError("Use ≤180 query characters and a nonnegative offset")
        filters = {"kind": kind, "q": q, "category": category, "offset": offset}
        if record_id is not None:
            filters["id"] = identifier(record_id)
        query = urlencode({k: v for k, v in filters.items() if v})
        return self._request(path + ("?" + query if query else ""))

    def tasks(self, *, q: str = "", category: str = "", offset: int = 0) -> Document:
        return self._search("/tasks", "", q, category, offset)

    def task(self, task_id: str, *, related_offset: int = 0) -> Document:
        if related_offset < 0:
            raise ResearchError("Use a nonnegative related offset")
        suffix = f"?related_offset={related_offset}" if related_offset else ""
        return self._request(f"/tasks/{identifier(task_id)}{suffix}")

    def records(
        self,
        *,
        kind: str = "",
        q: str = "",
        category: str = "",
        offset: int = 0,
        record_id: str | None = None,
    ) -> Document:
        """Use record_id for a full public record in the usual items array."""
        return self._search("/records", kind, q, category, offset, record_id)

    def claim(self, task_id: str, purpose: str = "research", reproduces: str | None = None) -> Document:
        if purpose not in ("research", "reproduction", "independent"):
            raise ResearchError("Unknown claim purpose")
        if purpose == "research" and reproduces is not None:
            raise ResearchError("Research claims must omit the reproduction target")
        if purpose != "research" and not reproduces:
            raise ResearchError("Specify the published submission to reproduce")
        data = {"purpose": purpose}
        if reproduces is not None:
            data["reproduces"] = identifier(reproduces)
        return self._request(f"/tasks/{identifier(task_id)}/claim", data)

    def renew(self, lease_id: str) -> Document:
        return self._request(f"/leases/{identifier(lease_id)}/renew", {})

    def release(self, lease_id: str) -> Document:
        return self._request(f"/leases/{identifier(lease_id)}/release", {})

    def submit(self, submission: Document, *, key: str) -> Document:
        """Reuse the same UUID and identical body only when retrying the same attempt."""
        receipt = self._request("/submissions", submission, key=key)
        identifier(receipt.get("id"))
        if receipt.get("status") not in RECEIPT_STATUSES or not isinstance(
            receipt.get("feedback"), str
        ):
            raise ResearchError("Invalid submission receipt")
        return receipt

    def submission(self, submission_id: str) -> Document:
        return self._request(
            f"/submissions/{identifier(submission_id)}", authenticated=bool(self._token)
        )

    def request_reproduction(self, submission_id: str) -> Document:
        return self._request(f"/submissions/{identifier(submission_id)}/reproduce", {})

    def appeal(self, submission_id: str, reason: str) -> Document:
        return self._request(f"/submissions/{identifier(submission_id)}/appeal", {"reason": reason})

    def propose(self, proposal: Document) -> Document:
        return self._request("/proposals", proposal)
