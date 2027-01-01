"""Validated API inputs and immutable run parameters."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator, model_validator


Slot = str
Mode = Literal["single", "vote", "council", "verified", "deep", "adaptive"]
VERIFIED_MODES = {"verified", "deep"}

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StructuredRow(Input):
    """Typed, backward-compatible structured evidence row (RC4 real-document workflow)."""
    row_id: str = Field(min_length=1, max_length=64)
    candidate: str = Field(min_length=1, max_length=120)
    metric: str = Field(min_length=1, max_length=100)
    raw_value: str = Field(min_length=1, max_length=80)
    raw_unit: str = Field(default="", max_length=40)
    currency: str = Field(default="", max_length=12)
    tax_basis: Literal["inclusive", "exclusive", "unknown", "not_applicable"] = "unknown"
    period: Literal["one_time", "monthly", "annual", "hourly", "unknown", "not_applicable"] = "unknown"
    quantity_basis: str = Field(default="unknown", max_length=64)
    test_scope: Literal["sustained", "peak", "nominal", "unspecified"] = "unspecified"
    test_conditions: str = Field(default="", max_length=240)
    source_id: str = Field(min_length=1, max_length=32)
    locator: str = Field(default="", max_length=64)
    quote: str = Field(default="", max_length=1000)
    bbox: list[float] | None = Field(default=None, max_length=4)
    extraction_method: Literal["text", "table", "ocr", "manual"] = "manual"
    confidence: FiniteFloat | None = Field(default=None, ge=0.0, le=1.0)
    confirmed: bool = False
    original_value: str = Field(default="", max_length=80)
    correction_reason: str = Field(default="", max_length=400)
    corrected_by: str = Field(default="", max_length=80)
    corrected_at: str = Field(default="", max_length=45)


class Source(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    title: str = Field(min_length=1, max_length=180)
    text: str = Field(default="", max_length=16000)
    kind: Literal["primary", "report", "other"] = "other"
    identifier: str = Field(default="", max_length=500)
    origin: str = Field(default="", max_length=180)
    origin_basis: str = Field(default="", max_length=500)
    access: Literal["full", "metadata", "unavailable"] = "full"
    publisher: str = Field(default="", max_length=180)
    publication_year: str = Field(default="", max_length=10)
    retrieval_query: str = Field(default="", max_length=180)
    retrieved_at: str = Field(default="", max_length=45)
    document_sha256: str = Field(default="", pattern=r"^(?:[0-9a-f]{64})?$")
    pdf_page_starts: list[int] = Field(default_factory=list, max_length=20)
    pdf_tables: list[dict] = Field(default_factory=list, max_length=20)
    extraction_note: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def validate_access(self):
        if self.access == "full" and not self.text.strip():
            raise ValueError("A full-text source requires text.")
        starts = self.pdf_page_starts
        if starts and (starts[0] != 1 or starts != sorted(set(starts)) or starts[-1] > len(self.text.splitlines())):
            raise ValueError("PDF page starts must match the extracted text.")
        return self


class Constraint(Input):
    metric: str = Field(min_length=1, max_length=100)
    op: Literal["<=", ">=", "=="]
    value: FiniteFloat
    unit: str = Field(max_length=40)


class RunInput(Input):
    title: str = Field(min_length=1, max_length=160)
    objective: str = Field(min_length=12, max_length=3500)
    domain: str = Field(default="", max_length=150)
    target_users: str = Field(default="", max_length=500)
    desired_output: str = Field(default="", max_length=500)
    constraints: list[Constraint] = Field(default_factory=list, max_length=8)
    sources: list[Source] = Field(default_factory=list, max_length=12)
    structured_evidence: list[StructuredRow] = Field(default_factory=list, max_length=64)
    candidates: list[str] = Field(default_factory=list, max_length=8)
    rubric: list[str] = Field(default_factory=list, max_length=10)
    mode: Mode = "verified"
    custody_policy: Literal["auto", "required", "offline_advisory"] = "auto"
    seats: list[Slot] = Field(min_length=1, max_length=6)
    consent: bool = False
    max_calls: int = Field(default=13, ge=1, le=32)
    max_seconds: int = Field(default=240, ge=15, le=1200)
    max_tokens: int = Field(default=1536, ge=128, le=4096)
    max_total_tokens: int = Field(default=250000, ge=5000, le=500000)
    spend_cap_credits: Decimal = Field(default=Decimal(0), ge=0, le=10, max_digits=8, decimal_places=6)
    allow_unknown_cost: bool = False
    synthetic: bool = False

    @field_validator("seats", "candidates", "rubric")
    @classmethod
    def bounded_labels(cls, entries):
        cleaned = [entry.strip() for entry in entries]
        if any(not entry or len(entry) > 120 for entry in cleaned):
            raise ValueError("Entries must contain 1 to 120 characters.")
        return cleaned

    @model_validator(mode="after")
    def validate_scope(self):
        if sum(len(source.text.encode()) for source in self.sources) > 52000:
            raise ValueError("Corpus is limited to 52,000 UTF-8 bytes per run.")
        if self.mode in {"council", "vote", "verified", "deep"} and len(self.seats) < 3:
            raise ValueError("Council and vote modes require at least three seats.")
        if self.mode == "single" and len(self.seats) != 1:
            raise ValueError("Single mode takes one seat.")
        if len(set(candidate.casefold() for candidate in self.candidates)) != len(self.candidates):
            raise ValueError("Candidate names must be unique.")
        if self.allow_unknown_cost and not self.spend_cap_credits:
            raise ValueError("Metered routes require a positive credit cap.")
        return self


class ReviewInput(Input):
    version: int = Field(ge=1)
    decision: Literal["approve", "reject", "revise"]
    reason: str = Field(default="", max_length=1500)


class ResumeInput(Input):
    max_calls: int | None = Field(default=None, ge=1, le=32)
    extend_seconds: int = Field(default=0, ge=0, le=600)
    retry_uncertain: bool = False


class RevisionInput(Input):
    version: int = Field(ge=1)
    objective: str | None = Field(default=None, min_length=12, max_length=3500)
    additional_sources: list[Source] = Field(default_factory=list, max_length=12)
    constraints: list[Constraint] | None = Field(default=None, max_length=8)
    consent: bool = False


class ConnectionInput(Input):
    consent: bool = False
    allow_unknown_cost: bool = False


class SearchInput(Input):
    query: str = Field(min_length=3, max_length=180)
    consent: bool = False


class PdfInput(Input):
    filename: str = Field(min_length=5, max_length=160)
    data_base64: str = Field(min_length=8, max_length=1398104)


class WebInput(Input):
    url: str = Field(min_length=1, max_length=500)
    consent: bool = False
