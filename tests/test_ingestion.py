"""Verify the bounded text-layer and fixed-target source ingress."""
import asyncio
from base64 import b64encode
import io
import json
import os
import subprocess
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from dissentra.ingestion import IngestionError, MAX_PDF_BYTES, PDF_WORKERS, fetch_vetted_source, parse_pdf_upload


def sample_pdf(*pages, encrypt=False):
    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=300, height=300)
        if text is None:
            continue
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 40 100 Td ({text}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypt:
        writer.encrypt("example-password")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def parse(data, name="lab.pdf"):
    return asyncio.run(parse_pdf_upload(data, name))


def test_genuine_pdf_keeps_physical_page_starts_and_upload_digest():
    from hashlib import sha256

    uploaded = sample_pdf("First measured result.", None, "Third measured result.")
    source = parse(uploaded, "lab dossier.PDF")
    assert source["title"] == "lab dossier"
    assert source["text"] == "First measured result.\n\n\n\nThird measured result."
    assert source["pdf_page_starts"] == [1, 3, 5]
    assert source["document_sha256"] == sha256(uploaded).hexdigest()
    assert "2" in source["extraction_note"]
    assert "No OCR" in source["extraction_note"]


@pytest.mark.parametrize("filename", ["../parent.pdf", "folder/test.pdf", "folder\\test.pdf", "test.txt", "test.pdf\x00", "C:sample.pdf"])
def test_invalid_names_are_rejected(filename):
    with pytest.raises(IngestionError, match="filename"):
        parse(b"%PDF-1.4\n", filename)


@pytest.mark.parametrize("data, message, status", [
    (b"plain text", "PDF", 422),
    (b"%PDF-1.4\n", "could not read", 422),
    (b"x" * (MAX_PDF_BYTES + 1), "1 MiB", 413),
], ids=["invalid-magic", "truncated", "oversize"])
def test_size_and_format_limits(data, message, status):
    with pytest.raises(IngestionError, match=message) as error:
        parse(data)
    assert error.value.status_code == status


@pytest.mark.parametrize("pages, encrypt, message", [
    ((None,), False, "text layer"),
    (("Private",), True, "Encrypted"),
    ((None,) * 21, False, "20 pages"),
    (("x" * 16001,), False, "16,000"),
], ids=["empty-text", "encrypted", "page-limit", "text-limit"])
def test_parser_declines_unsupported_text_or_global_limits(pages, encrypt, message):
    with pytest.raises(IngestionError, match=message):
        parse(sample_pdf(*pages, encrypt=encrypt))


def test_timeout_reports_no_partial_evidence():
    with patch("dissentra.ingestion.subprocess.run", side_effect=subprocess.TimeoutExpired("parser", 8)):
        with pytest.raises(IngestionError, match="time limit") as error:
            parse(sample_pdf("fixture"))
    assert error.value.status_code == 422


def test_subprocess_does_not_inherit_provider_environment(monkeypatch):
    monkeypatch.setenv("ADAPTION_1_API_KEY", "INERT_TEST_SENTINEL")
    with patch("dissentra.ingestion.subprocess.run", wraps=subprocess.run) as launched:
        parse(sample_pdf("fixture"))
    assert "ADAPTION_1_API_KEY" not in launched.call_args.kwargs["env"]


def test_busy_parser_denies_admission_before_spawning():
    assert PDF_WORKERS.acquire(blocking=False)
    assert PDF_WORKERS.acquire(blocking=False)
    try:
        with patch("dissentra.ingestion.subprocess.run") as launch:
            with pytest.raises(IngestionError, match="busy") as error:
                parse(sample_pdf("fixture"))
        assert error.value.status_code == 429
        launch.assert_not_called()
    finally:
        PDF_WORKERS.release()
        PDF_WORKERS.release()


URL = "https://www.rfc-editor.org/rfc/rfc2119.txt"


def fetch(url, *, consent=True, reply=None):
    requests = []

    async def transport(request):
        requests.append(request)
        assert reply is not None, "Must reject target before egress"
        return reply

    return asyncio.run(fetch_vetted_source(url, consent=consent, transport=httpx.MockTransport(transport))), requests


@pytest.mark.parametrize("url,consent", [
    (URL, False),
    ("https://example.org/rfc/rfc2119.txt", True),
    (URL + "?edition=2", True),
    ("http://www.rfc-editor.org/rfc/rfc2119.txt", True),
])
def test_remote_source_requires_consent_and_exact_vetted_target(url, consent):
    with pytest.raises(IngestionError):
        fetch(url, consent=consent)


def test_redirect_is_reported_with_no_followup():
    reply = httpx.Response(302, headers={"location": "https://example.org/other"})
    result, requests = fetch(URL, reply=reply)
    assert len(requests) == 1
    assert result["access"] == "unavailable"
    assert result["text"] == ""


def test_vetted_plain_text_has_exact_body_line_and_no_client_credentials():
    content = b"Line one.\r\nLine two.\r\n"
    result, requests = fetch(URL, reply=httpx.Response(200, headers={"content-type": "text/plain"}, content=content))
    assert result["text"] == content.decode("ascii")
    assert result["identifier"] == URL
    assert result["access"] == "full"
    assert "authorization" not in requests[0].headers
    assert "cookie" not in requests[0].headers


@pytest.mark.parametrize("headers, content", [
    ({"content-type": "text/html"}, b"unrecognized"),
    ({"content-type": "text/plain", "content-encoding": "identity"}, b"x" * 16001),
], ids=["media-type", "text-limit"])
def test_vetted_get_reports_unavailable_for_unsupported_data(headers, content):
    result, _ = fetch(URL, reply=httpx.Response(200, headers=headers, content=content))
    assert result["access"] == "unavailable"
    assert result["text"] == ""


def test_upload_api_retains_document_digest_and_page_passages_in_a_run(tmp_path):
    from hashlib import sha256

    from dissentra.api import create_app
    from test_runner import FakeBlackboard, FakeProviders

    document = sample_pdf("First observed result.", None, "Third observed result.")
    fake_providers = FakeProviders()
    app = create_app(tmp_path, providers=fake_providers, blackboard=FakeBlackboard())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.post("/v1/sources/pdf", json={
            "filename": "lab.pdf", "data_base64": b64encode(document).decode("ascii")
        })
        assert response.status_code == 200
        source = response.json()
        result = client.post("/v1/runs", json={
            "title": "PDF evidence fixture", "objective": "Inspect immutable source page locators.",
            "mode": "single", "seats": ["nim_1"], "sources": [source], "consent": False,
        })
        assert result.status_code == 202
        stored = client.get(f"/v1/runs/{result.json()['id']}").json()["sources"][0]
        assert stored["document_sha256"] == sha256(document).hexdigest()
        assert [(item["locator"], item["excerpt"]) for item in stored["passages"]] == [
            ("P1:L1", "First observed result."), ("P3:L1", "Third observed result."),
        ]
    assert fake_providers.requests == []


def test_discovery_disabled_exposes_no_choices_and_calls_no_retriever(tmp_path, monkeypatch):
    from dissentra.api import create_app
    from test_runner import FakeBlackboard, FakeProviders

    monkeypatch.setenv("MODELVERSE_DISCOVERY", "false")
    app = create_app(tmp_path, providers=FakeProviders(), blackboard=FakeBlackboard())
    with patch("dissentra.api.fetch_vetted_source") as fetch_mock:
        with TestClient(app, base_url="http://127.0.0.1") as client:
            assert client.get("/v1/sources/web").json() == {"enabled": False, "sources": []}
            assert client.post("/v1/sources/web", json={"url": URL, "consent": True}).status_code == 503
        fetch_mock.assert_not_called()


@pytest.mark.skipif(os.environ.get("MODELVERSE_LIVE_MCP") != "1", reason="requires installed real Irys MCP")
def test_pdf_page_reference_is_grounded_by_real_mcp(tmp_path):
    from dissentra.blackboard import Blackboard
    from dissentra.quorum import audit, build_sources

    async def verify():
        imported = await parse_pdf_upload(sample_pdf("Cover page.", "Bram sustained throughput: 212 jobs/hour."), "lab.pdf")
        imported["kind"] = "primary"
        sources = build_sources([imported])
        claim = {"id":"C1", "statement":"Bram sustained 212 jobs/hour.",
                 "candidate":"Bram", "material":True, "links":[]}
        judgment = {"claim_id":"C1", "source":"S1", "locator":"P2:L1",
                    "quote":"Bram sustained throughput: 212 jobs/hour.", "semantic":"supported"}
        verification = audit(sources, ["Bram"], [], [claim], [judgment])
        run = {"id":"modelverse-pdf-grounding-fixture", "mode":"verified",
               "objective":"Verify an exact second-page passage.",
               "sources":sources, "brief":{"constraints":[]}, "artifacts":{"verification":verification},
               "decision":{"verdict":"supported", "selected":"Bram", "version":1}}
        board = Blackboard(tmp_path)
        receipt = await board.sync(run)
        packet = await Blackboard(tmp_path).snapshot(run["id"])
        record = next(item for item in packet["snapshot"]["records"] if "S1:P2:L1" in item["evidence_refs"])
        assert json.loads(record["content"])["locator"] == "P2:L1"
        assert record["provenance"]["verification_status"] == "verified"
        assert record["provenance"]["quote"] == judgment["quote"]
        assert receipt["packet_id"] == packet["packet_id"]
        assert receipt["grounding"]["record_counts"]["verified"] == 2

    asyncio.run(verify())
