"""Watermark and publish a developer document through Infrai."""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """An API envelope reported a business error."""


@dataclass(frozen=True)
class WatermarkRequest:
    pdf: str
    text: str
    opacity: float = 0.2
    position: str = "bottom-right"


@dataclass(frozen=True)
class PublishedDocument:
    object_key: str
    signed_url: str


base_url = "https://api.infrai.cc"


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
    def _request(self, method: str, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method=method,
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
            except URLError as error:
                raise InfraiError(f"transport error: {error.reason}") from error
            try:
                envelope = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                # The watermark endpoint returns the marked PDF as raw bytes.
                return {"ok": True, "data": {"pdf": base64.b64encode(raw).decode("ascii")}}
            if not envelope.get("ok"):
                error = envelope.get("error") or {"message": "request rejected"}
                if status == 429 and attempt < 2:
                    retry_after = error.get("retry_after", 2)
                    time.sleep(float(retry_after) if str(retry_after).replace(".", "", 1).isdigit() else 2**attempt)
                    continue
                raise InfraiError(json.dumps(error, sort_keys=True))
            if status >= 500:
                raise InfraiError(f"service response: {status}")
            return envelope
        raise InfraiError("request retry limit reached")

    def ensure_bucket(self, bucket: str) -> None:
        self._request("POST", "/v1/storage/bucket/create", {"name": bucket})

    def delete_bucket(self, bucket: str) -> None:
        self._request("DELETE", f"/v1/storage/bucket/delete/{bucket}", {})

    def watermark(self, request: WatermarkRequest) -> str:
        envelope = self._request(
            "POST",
            "/v1/pdf/watermark",
            {"pdf": request.pdf, "text": request.text, "opacity": request.opacity, "position": request.position},
        )
        data = envelope.get("data") or {}
        output = data.get("pdf") or data.get("data_base64") or data.get("url")
        if not isinstance(output, str):
            raise InfraiError("watermark response did not include a PDF")
        return output

    def presign(self, bucket: str, key: str, op: str) -> str:
        envelope = self._request(
            "POST",
            f"/v1/storage/object/presign/{bucket}/{key}",
            {"op": op, "expires_seconds": 3600, "content_type": "application/pdf"},
        )
        data = envelope.get("data") or {}
        url = data.get("url")
        if not isinstance(url, str):
            raise InfraiError("presign response did not include a URL")
        return url

    def upload(self, url: str, pdf: str) -> None:
        request = Request(url, data=base64.b64decode(pdf), method="PUT", headers={"Content-Type": "application/pdf"})
        with urlopen(request, timeout=30):
            pass


def publish_document(client: InfraiClient, request: WatermarkRequest, bucket: str = "developer-documents") -> PublishedDocument:
    """Create the marked copy and return its expiring external-share link."""
    client.ensure_bucket(bucket)
    try:
        marked_pdf = client.watermark(request)
        key = f"watermarked/{uuid.uuid4().hex}.pdf"
        client.upload(client.presign(bucket, key, "put"), marked_pdf)
        return PublishedDocument(key, client.presign(bucket, key, "get"))
    except Exception:
        client.delete_bucket(bucket)
        raise


def client_from_environment() -> InfraiClient:
    api_key = os.environ.get("INFRAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set INFRAI_API_KEY before running the example")
    return InfraiClient(api_key)
