from __future__ import annotations

import json
import mimetypes
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from zigo_aisales_config import __version__


class ApiError(RuntimeError):
    def __init__(self, *, status: int, detail: Any) -> None:
        self.status = int(status)
        self.detail = detail
        super().__init__(f"Agent API request failed ({status}): {detail}")


class ZigoAiSalesClient:
    def __init__(self, *, base_url: str, token: str, timeout_seconds: float = 30.0) -> None:
        normalized_url = str(base_url or "").strip().rstrip("/")
        parsed_url = urlparse(normalized_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("base_url must be an absolute HTTPS URL")
        if parsed_url.username or parsed_url.password:
            raise ValueError("base_url must not contain credentials")
        if parsed_url.scheme != "https" and parsed_url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("base_url must use HTTPS except for localhost acceptance")
        if not str(token or "").startswith("zigo_at_"):
            raise ValueError("a zigo_at_ Agent Token is required")
        self.base_url = normalized_url
        self._token = str(token)
        self.timeout_seconds = float(timeout_seconds)

    def capabilities(self) -> dict[str, Any]:
        return self._request("GET", "/tenant/api/agent/v1/capabilities")

    def accounts(self) -> dict[str, Any]:
        return self._request("GET", "/tenant/api/agent/v1/accounts")

    def get_config(
        self,
        resource: str,
        *,
        scope: str = "tenant",
        account_id: int = 0,
        channel_type: str = "",
        template_key: str = "",
    ) -> dict[str, Any]:
        query = {"scope": scope, "account_id": int(account_id)}
        if channel_type:
            query["channel_type"] = channel_type
        if template_key:
            query["template_key"] = template_key
        return self._request("GET", f"/tenant/api/agent/v1/config/{resource}?{urlencode(query)}")

    def preview(self, manifest: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/tenant/api/agent/v1/previews", {"manifest": manifest})

    def plan(self, manifest: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/tenant/api/agent/v1/plans", {"manifest": manifest})

    def get_plan(self, plan_id: str) -> dict[str, Any]:
        return self._request("GET", f"/tenant/api/agent/v1/plans/{plan_id}")

    def apply(self, plan_id: str, *, confirmation: str, idempotency_key: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/tenant/api/agent/v1/plans/{plan_id}/apply",
            {"confirmation": confirmation, "idempotency_key": idempotency_key},
        )

    def verify(self, change_id: str) -> dict[str, Any]:
        return self._request("POST", f"/tenant/api/agent/v1/changes/{change_id}/verify", {})

    def rollback(self, change_id: str, *, confirmation: str, reason: str = "") -> dict[str, Any]:
        return self._request(
            "POST",
            f"/tenant/api/agent/v1/changes/{change_id}/rollback",
            {"confirmation": confirmation, "reason": reason},
        )

    def list_media_assets(self) -> dict[str, Any]:
        return self._request("GET", "/tenant/api/agent/v1/media-assets")

    def upload_media_asset(self, file_path: Path, *, confirmation: str) -> dict[str, Any]:
        path = Path(file_path)
        if not path.is_file():
            raise ValueError(f"file not found: {path}")
        boundary = f"----zigo-{uuid.uuid4().hex}"
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        parts = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"confirmation\"\r\n\r\n{confirmation}\r\n".encode(),
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
                f"Content-Type: {content_type}\r\n\r\n"
            ).encode(),
            path.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ]
        return self._request(
            "POST",
            "/tenant/api/agent/v1/media-assets",
            raw_body=b"".join(parts),
            content_type=f"multipart/form-data; boundary={boundary}",
        )

    def _request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
        *,
        raw_body: bytes | None = None,
        content_type: str = "application/json",
    ) -> dict[str, Any]:
        body = raw_body
        if json_body is not None:
            body = json.dumps(json_body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {self._token}",
            "User-Agent": f"zigo-aisales/{__version__}",
        }
        if body is not None:
            headers["Content-Type"] = content_type
        request = Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = response.read()
                return self._decode_json(payload, status=int(response.status))
        except HTTPError as exc:
            payload = exc.read()
            decoded = self._decode_json(payload, status=int(exc.code), allow_non_object=True)
            detail = decoded.get("detail", decoded) if isinstance(decoded, dict) else decoded
            raise ApiError(status=int(exc.code), detail=detail) from None
        except URLError as exc:
            raise ApiError(status=0, detail=str(exc.reason)) from None

    @staticmethod
    def _decode_json(payload: bytes, *, status: int, allow_non_object: bool = False) -> dict[str, Any]:
        if not payload:
            return {}
        try:
            decoded = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(status=status, detail="server returned invalid JSON") from exc
        if isinstance(decoded, dict):
            return decoded
        if allow_non_object:
            return {"response": decoded}
        raise ApiError(status=status, detail="server returned a non-object JSON response")
