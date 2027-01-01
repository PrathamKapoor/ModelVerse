"""Bounded evidence ingress for local PDF uploads and vetted public standards."""
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from threading import BoundedSemaphore
from datetime import datetime, timezone


MAX_PDF_BYTES = 1_048_576
MAX_PDF_PAGES = 20
MAX_SOURCE_CHARS = 16_000
MAX_SOURCE_BYTES = 48_000
PDF_TIMEOUT = 8
MAX_PARSER_OUTPUT = MAX_SOURCE_BYTES * 2
MAX_WEB_SECONDS = 12
VETTED_SOURCES = {
    "https://www.rfc-editor.org/rfc/rfc2119.txt": "RFC 2119: Requirement level keywords",
    "https://www.rfc-editor.org/rfc/rfc2606.txt": "RFC 2606: Reserved example domains",
}

ERRORS = {
    "unreadable": ("The parser could not read the PDF text layer.", 422),
    "too_large": ("Extracted text exceeds 16,000 characters or the byte limit. Upload a smaller excerpt.", 422),
    "too_many_pages": ("PDF is limited to 20 pages.", 422),
    "encrypted": ("Encrypted PDFs are unsupported.", 422),
    "empty": ("The PDF has no extractable text layer. No OCR is performed.", 422),
    "dependency": ("The PDF parser dependency is unavailable.", 503),
    "timeout": ("PDF extraction exceeded the local time limit.", 422),
}
SAFE_ENV = frozenset({"SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "TMP", "TEMP", "TMPDIR"})
PDF_WORKERS = BoundedSemaphore(2)


class IngestionError(Exception):
    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def pdf_error(code):
    return IngestionError(*ERRORS.get(code, ERRORS["unreadable"]))


def _read_pdf(data):
    try:
        from pypdf import PdfReader, apply_configuration
    except ImportError:
        return {"error": "dependency"}

    with apply_configuration(
        maximum_declared_stream_length=2_000_000,
        array_based_stream_maximum_output_length=2_000_000,
        zlib_maximum_output_length=2_000_000,
        zlib_maximum_recovery_input_length=32_768,
        lzw_maximum_output_length=2_000_000,
        ascii85_maximum_output_length=2_000_000,
        run_length_maximum_output_length=2_000_000,
        brotli_maximum_output_length=2_000_000,
        stream_decoding_work_maximum_length=6_000_000,
        stream_parsing_work_maximum_count=60_000,
        array_maximum_element_count=10_000,
        dictionary_maximum_element_count=10_000,
        page_tree_maximum_entries=400,
        page_tree_maximum_page_entries=4_000,
        xform_maximum_invocations_per_extraction=40,
        jbig2dec_binary=None,
    ):
        reader = PdfReader(io.BytesIO(data), strict=True, xref_stream_maximum_entries=12_000,
                           xref_rebuild_maximum_entries=12_000)
        if reader.is_encrypted:
            return {"error": "encrypted"}
        if len(reader.pages) > MAX_PDF_PAGES:
            return {"error": "too_many_pages"}
        lines = []
        starts = []
        empty_pages = []
        total_chars = 0
        for number, page in enumerate(reader.pages, 1):
            if starts:
                lines.append("")
                total_chars += 1
            starts.append(len(lines) + 1)
            extraction = page.extract_text() or ""
            page_lines = extraction.splitlines() or [""]
            total_chars += sum(len(line) + 1 for line in page_lines)
            if total_chars > MAX_SOURCE_CHARS + 1:
                return {"error": "too_large"}
            if not extraction.strip():
                empty_pages.append(number)
            lines.extend(page_lines)
        if not any(line.strip() for line in lines):
            return {"error": "empty"}
        text = "\n".join(lines)
        if lines[-1] == "":
            text += "\n"
        if len(text) > MAX_SOURCE_CHARS or len(text.encode("utf-8")) > MAX_SOURCE_BYTES:
            return {"error": "too_large"}
        tables = _extract_tables_pdfplumber(data)
        return {"text": text, "page_starts": starts, "empty_pages": empty_pages, "tables": tables}


def _extract_tables_pdfplumber(data: bytes) -> list[dict]:
    """Bounded table & bbox extraction via pdfplumber; returns [] safely if unavailable."""
    try:
        import pdfplumber
    except ImportError:
        return []
    extracted: list[dict] = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for p_idx, page in enumerate(pdf.pages[:MAX_PDF_PAGES], start=1):
                pw, ph = round(float(page.width), 2), round(float(page.height), 2)
                found = page.find_tables()
                for t_idx, tbl in enumerate(found[:5]):
                    if len(extracted) >= 20:
                        return extracted
                    raw_rows = tbl.extract() or []
                    rows = []
                    for r_idx, row in enumerate(raw_rows[:60]):
                        cells = [("" if c is None else " ".join(str(c).split()))[:200] for c in (row or [])[:16]]
                        if any(cells):
                            rows.append({"row_index": r_idx, "cells": cells})
                    if rows:
                        bbox = [round(float(v), 2) for v in tbl.bbox] if tbl.bbox else None
                        extracted.append({
                            "page": p_idx, "table_index": t_idx,
                            "page_width": pw, "page_height": ph,
                            "bbox": bbox, "extraction_method": "table",
                            "rows": rows,
                        })
    except Exception:
        return []
    return extracted


def _worker():
    """Process controlled stdin and emit only a bounded, machine-checked result."""
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    data = sys.stdin.buffer.read(MAX_PDF_BYTES + 1)
    try:
        result = _read_pdf(data) if len(data) <= MAX_PDF_BYTES else {"error": "too_large"}
        encoded = json.dumps(result, ensure_ascii=False).encode("utf-8")
    except Exception:
        encoded = b'{"error":"unreadable"}'
    sys.stdout.buffer.write(encoded if len(encoded) <= MAX_PARSER_OUTPUT else b'{"error":"too_large"}')


def _run_parser(data):
    if not PDF_WORKERS.acquire(blocking=False):
        raise IngestionError("PDF extraction is busy. Retry after the active parser finishes.", 429)
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve())],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={key: value for key, value in os.environ.items() if key.upper() in SAFE_ENV},
            timeout=PDF_TIMEOUT, check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except subprocess.TimeoutExpired:
        raise pdf_error("timeout") from None
    except OSError:
        raise pdf_error("dependency") from None
    finally:
        PDF_WORKERS.release()
    if result.returncode or len(result.stdout) > MAX_PARSER_OUTPUT:
        raise pdf_error("unreadable")
    try:
        payload = json.loads(result.stdout)
        if "error" in payload:
            raise pdf_error(payload["error"])
        text = payload["text"]
        starts = payload["page_starts"]
        empty = payload["empty_pages"]
        tables = payload.get("tables") or []
        if (
            not isinstance(text, str) or not text.strip() or len(text) > MAX_SOURCE_CHARS
            or not isinstance(starts, list) or not 1 <= len(starts) <= MAX_PDF_PAGES
            or starts[0] != 1 or any(type(pos) is not int for pos in starts)
            or starts != sorted(set(starts)) or starts[-1] > len(text.splitlines())
            or not isinstance(empty, list)
            or any(type(pos) is not int or not 1 <= pos <= len(starts) for pos in empty)
            or not isinstance(tables, list) or len(tables) > 20
        ):
            raise pdf_error("unreadable")
    except (ValueError, TypeError, KeyError):
        raise pdf_error("unreadable") from None
    return text, starts, empty, tables


async def parse_pdf_upload(data: bytes, filename: str) -> dict:
    if not re.fullmatch(r"[^<>:\"/\\|?*\x00-\x1f]{1,156}\.pdf", filename, re.IGNORECASE):
        raise IngestionError("Use a plain PDF filename without a path.")
    title = filename[:-4].strip()
    if not title or title in {".", ".."}:
        raise IngestionError("Use a readable PDF filename.")
    if len(data) > MAX_PDF_BYTES:
        raise IngestionError("PDF files may be at most 1 MiB.", 413)
    if not re.match(rb"%PDF-[12]\.\d", data):
        raise IngestionError("The upload must contain a PDF file.")
    text, starts, empty, tables = await asyncio.to_thread(_run_parser, data)
    table_note = f" Extracted {len(tables)} structured table(s) with bounding boxes." if tables else ""
    note = f"Text layer extracted from {len(starts)} PDF pages.{table_note} No OCR or visual verification."
    if empty:
        note += " No extractable text on pages " + ", ".join(str(page) for page in empty) + "."
    sha256 = hashlib.sha256(data).hexdigest()
    return {
        "title": title, "text": text, "access": "full", "kind": "other",
        "identifier": f"urn:sha256:{sha256}", "document_sha256": sha256,
        "pdf_page_starts": starts, "pdf_tables": tables, "extraction_note": note,
    }


async def fetch_vetted_source(url: str, *, consent: bool, transport=None) -> dict:
    """Fetch only explicit HTTPS resources. Transport injection is for local tests."""
    import httpx

    if not consent:
        raise IngestionError("Explicit consent is required to retrieve a remote source.", 400)
    if url not in VETTED_SOURCES:
        raise IngestionError("Only the listed public standards URLs can be retrieved.", 400)
    source = {
        "title": VETTED_SOURCES[url],
        "identifier": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "publisher": "RFC Editor", "kind": "primary",
        "text": "", "access": "unavailable",
    }
    try:
        async with asyncio.timeout(MAX_WEB_SECONDS):
            async with httpx.AsyncClient(
                timeout=MAX_WEB_SECONDS, trust_env=False, follow_redirects=False, transport=transport,
            ) as client:
                async with client.stream("GET", url, headers={"Accept": "text/plain", "Accept-Encoding": "identity"}) as response:
                    if response.status_code != 200:
                        return {**source, "extraction_note": f"Vetted source returned HTTP {response.status_code}."}
                    media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    encoding = response.headers.get("content-encoding", "identity").strip().lower()
                    if media != "text/plain" or encoding != "identity":
                        return {**source, "extraction_note": "Vetted source did not return an uncompressed text document."}
                    raw = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        if len(raw) + len(chunk) > MAX_SOURCE_BYTES:
                            return {**source, "extraction_note": "Vetted source exceeds the byte limit."}
                        raw.extend(chunk)
        text = raw.decode("utf-8")
        if not text.strip() or len(text) > MAX_SOURCE_CHARS or "\x00" in text:
            return {**source, "extraction_note": "Vetted document contained no usable text within limits."}
    except (TimeoutError, httpx.RequestError, UnicodeDecodeError):
        return {**source, "extraction_note": "Vetted source could not be retrieved as UTF-8 text."}
    return {
        **source, "text": text, "access": "full",
        "document_sha256": hashlib.sha256(raw).hexdigest(),
        "extraction_note": "Exact UTF-8 text from the listed public source.",
    }


if __name__ == "__main__":
    _worker()
