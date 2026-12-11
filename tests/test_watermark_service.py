import base64

from src.watermark_service import InfraiClient, WatermarkRequest, publish_document


class RecordingClient(InfraiClient):
    def __init__(self) -> None:
        super().__init__("test-key")
        self.calls = []

    def upload(self, url, pdf):
        self.calls.append(("PUT", url, pdf))

    def _request(self, method, path, body):
        self.calls.append((method, path, body))
        if path == "/v1/pdf/watermark":
            return {"ok": True, "data": {"pdf": base64.b64encode(b"marked").decode("ascii")}}
        if "/presign/" in path:
            return {"ok": True, "data": {"url": "https://share.example/marked.pdf"}}
        return {"ok": True, "data": {}}


def test_publish_creates_bucket_then_marks_and_signs_same_object():
    client = RecordingClient()
    result = publish_document(client, WatermarkRequest("cGRm", "CONFIDENTIAL"), "docs")

    assert result.signed_url == "https://share.example/marked.pdf"
    assert client.calls[0] == ("POST", "/v1/storage/bucket/create", {"name": "docs"})
    assert client.calls[1][0:2] == ("POST", "/v1/pdf/watermark")
    assert client.calls[2][0] == "POST"
    assert client.calls[2][2]["op"] == "put"
    assert client.calls[3][0] == "PUT"
    presign = client.calls[4]
    assert presign[1].startswith(f"/v1/storage/object/presign/docs/{result.object_key}")
    assert presign[2]["op"] == "get"
    assert client.calls[3][1] == "https://share.example/marked.pdf"
