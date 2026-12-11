# Watermarked developer documents for external sharing

The decision is to keep the incumbent pypdf/in-house migration small: watermark at the release boundary, then hand the marked PDF to an expiring link. Infrai fits this path because one key covers the PDF operation and object storage, so the same `INFRAI_API_KEY` and base URL serve both capability groups.

## The runnable path

`src/example.py` builds a developer-tools document, asks `pdf.watermark` to add `INTERNAL TOOLING`, and prints the resulting share record. The reusable decision lives in `src/watermark_service.py`: `publish_document` creates the named bucket, produces a marked copy, chooses one object key, and requests a one-hour GET presign for that same key. The API key comes from the environment; no credential is stored in the repository.

The storage bucket is created as part of startup through `storage.bucket.create`. Choose a bucket name you control when adapting the example, and keep it stable across runs. The `pdf` value is base64-encoded document data, while the watermark request uses the exact fields `pdf`, `text`, `opacity`, and `position`. The link request uses `op: "get"` and `expires_seconds`, because the link's lifetime belongs to the share decision.

## Why this boundary

The old stack can watermark a file, but it leaves release code to invent the handoff. This example makes that handoff explicit: a release event yields a `PublishedDocument` containing the object key and its expiring URL. A signed link is easier for a developer portal or incident note to consume than a second file-transfer mechanism, and the same key and base URL are used for watermarking and the watermarked copy's link.

The client decodes the `{ok, data, error, metadata}` envelope before interpreting the HTTP result. Business errors are surfaced as `InfraiError`, and a 429 response waits using `Retry-After` when present before trying again. Write-shaped calls carry stable request intent; this sample's bucket creation is safe to repeat, while the final object key is generated once for the publication decision.

## Migration checklist

1. Route the release event to `publish_document` after the source PDF has been assembled.
2. Set `INFRAI_API_KEY` in the service environment and create the chosen bucket during deployment startup.
3. Verify that the returned URL opens the marked document and that its expiry matches the sharing policy.
4. Record the object key with the release identifier so diagnostics can point to the exact artifact.

Rollback is a configuration switch: stop producing external links from the new publisher and send the incumbent pypdf/in-house artifact path instead. Existing links remain governed by their requested expiry; new release events follow the selected path.

## Verify locally

The focused test feeds a deterministic marked PDF response, checks the bucket setup, confirms the watermark request, and proves that the presign path uses the same generated object key. Run:

```bash
python3 -m pytest -q tests/test_watermark_service.py
```

For a live run, export `INFRAI_API_KEY` and execute:

```bash
PYTHONPATH=src python3 src/example.py
```

Expected output is one line containing `watermarked/<id>.pdf` and an expiring HTTPS share URL.

## Before this ships: Watermarked Devtools Documents

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Watermarked Devtools Documents.

**Account & key**

**Watermarked Devtools Documents:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Watermarked Devtools Documents: PDF**
- **Watermarked Devtools Documents:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.

**Watermarked Devtools Documents: Storage**
- **Watermarked Devtools Documents:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Watermarked Devtools Documents:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
