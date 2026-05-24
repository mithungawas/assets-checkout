import base64
import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ServiceError(RuntimeError):
    pass


@dataclass
class ResponseData:
    status_code: int
    data: object


@dataclass
class BinaryResponseData:
    status_code: int
    data: bytes
    content_type: str


class SimpleHttpClient:
    def __init__(self, base_url, headers=None, timeout=15):
        self.base_url = base_url.rstrip("/")
        self.headers = headers or {}
        self.timeout = timeout

    def _request(self, method, path, query=None, json_body=None, extra_headers=None):
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query, doseq=True)}"
        headers = {"Accept": "application/json", **self.headers}
        if extra_headers:
            headers.update(extra_headers)
        body = None
        if json_body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(json_body).encode("utf-8")
        request = Request(url, data=body, headers=headers, method=method.upper())
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = response.read().decode("utf-8")
                data = json.loads(payload) if payload else None
                return ResponseData(response.status, data)
        except HTTPError as exc:
            payload = exc.read().decode("utf-8") if exc.fp else ""
            try:
                data = json.loads(payload) if payload else None
            except json.JSONDecodeError:
                data = payload
            raise ServiceError(f"HTTP {exc.code} calling {url}: {data}") from exc
        except URLError as exc:
            raise ServiceError(f"Unable to reach {url}: {exc}") from exc

    def request_bytes(self, method, path, query=None, extra_headers=None):
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query, doseq=True)}"
        headers = dict(self.headers)
        if extra_headers:
            headers.update(extra_headers)
        request = Request(url, headers=headers, method=method.upper())
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = response.read()
                content_type = response.headers.get_content_type() or response.headers.get(
                    "Content-Type", "application/octet-stream"
                )
                return BinaryResponseData(response.status, payload, content_type)
        except HTTPError as exc:
            payload = exc.read() if exc.fp else b""
            content_type = exc.headers.get_content_type() if exc.headers else "application/octet-stream"
            raise ServiceError(f"HTTP {exc.code} calling {url}: {payload[:200]!r}") from exc
        except URLError as exc:
            raise ServiceError(f"Unable to reach {url}: {exc}") from exc


class BasicAuthMixin:
    @staticmethod
    def build_basic_auth_header(username, password):
        raw = f"{username}:{password}".encode("utf-8")
        token = base64.b64encode(raw).decode("ascii")
        return {"Authorization": f"Basic {token}"}
