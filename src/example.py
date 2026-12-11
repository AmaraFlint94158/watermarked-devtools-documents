import base64

from watermark_service import WatermarkRequest, client_from_environment, publish_document


def main() -> None:
    sample_pdf = base64.b64encode(
        b"%PDF-1.4\n"
        b"1 0 obj\n<</Type/Catalog/Pages 2 0 R>>\nendobj\n"
        b"2 0 obj\n<</Type/Pages/Count 0/Kids[]>>\nendobj\n"
        b"xref\n0 3\n0000000000 65535 f \n"
        b"0000000009 00000 n \n0000000054 00000 n \n"
        b"trailer\n<</Size 3/Root 1 0 R>>\nstartxref\n100\n%%EOF\n"
    ).decode("ascii")
    result = publish_document(
        client_from_environment(),
        WatermarkRequest(pdf=sample_pdf, text="INTERNAL TOOLING", opacity=0.18),
    )
    print(f"Share {result.object_key} at {result.signed_url}")


if __name__ == "__main__":
    main()
