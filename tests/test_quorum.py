import json
from pathlib import Path

import pytest

from dissentra.quorum import audit, build_sources, decide
from dissentra.schemas import RunInput


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "procurement.json"


def procurement():
    request = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
    return RunInput.model_validate(request)


def test_procurement_groups_shared_reports_and_eliminates_two_hard_failures():
    req = procurement()
    sources = build_sources([item.model_dump() for item in req.sources])
    result = audit(sources, req.candidates, [item.model_dump() for item in req.constraints], [], [])
    origins = {row["source"]: row for row in result["origins"]}
    assert origins["S1"]["group"] == origins["S2"]["group"]
    assert origins["S1"]["group"] != origins["S3"]["group"]
    assert {row["status"] for row in origins.values()} == {"known"}
    assert result["eligible"] == ["Bram"]
    assert set(result["excluded"]) == {"Aster", "Cinder"}
    assert {(row["candidate"], row["metric"]) for row in result["constraints"] if row["status"] == "fail"} == {
        ("Aster", "sustained throughput"), ("Cinder", "total cost")
    }
    choice = decide(result, [{"seat": "a", "position": "Aster"}, {"seat": "b", "position": "Aster"}], {}, 1)
    assert choice["verdict"] == "supported"
    assert choice["selected"] == "Bram"
    assert len(choice["dissent"]) == 2


def test_exact_bytes_and_blank_line_locator_survive():
    import hashlib

    content = "Overview\r\n\r\nAster total cost: 1040 USD.\r\n"
    sources = build_sources([{"text": content}])
    result = sources[0]
    assert result["hash"] == hashlib.sha256(content.encode()).hexdigest()
    assert result["passages"][1]["locator"] == "L3"
    assert result["passages"][1]["excerpt"] == "Aster total cost: 1040 USD."


def test_duplicate_files_preserve_metadata_and_do_not_inflate_known_roots():
    sources = build_sources([
        {"title": "First", "text": "An identical report."},
        {"title": "Second", "text": "An identical report."},
    ])
    result = audit(sources, [], [], [], [])["origins"]
    assert sources[0]["id"] != sources[1]["id"]
    assert result[0]["group"] == result[1]["group"]
    assert result[0]["status"] == result[1]["status"] == "unknown"


def test_similar_passages_do_not_assert_shared_origin():
    first = "A large independent station measured the product several times under laboratory environmental control."
    second = first.replace("large", "small")
    result = audit(build_sources([{"text": first}, {"text": second}]), [], [], [], [])["origins"]
    assert {row["status"] for row in result} == {"probable"}
    assert all(row["group"] is None for row in result)


@pytest.mark.parametrize(("semantic", "expected"), [
    ("supported", "supported"), ("contradicted", "contradicted"), ("insufficient", "insufficient"),
])
def test_quote_integrity_is_independent_of_semantic_support(semantic, expected):
    quote = "Bram total cost: 1120 USD."
    sources = build_sources([{"kind": "primary", "text": quote}])
    link = {"source": "S1", "locator": "L1", "quote": quote}
    claims = [{"id": "C1", "statement": "Bram total cost was 1120 USD.", "material": True,
               "candidate": "Bram", "links": [link]}]
    assessments = [{**link, "claim_id": "C1", "semantic": semantic, "reason": "Fixture-controlled judgment."}]
    result = audit(sources, ["Bram"], [], claims, assessments)
    assert result["claims"][0]["links"][0]["integrity"] == "pass"
    assert result["claims"][0]["status"] == expected


@pytest.mark.parametrize("source,locator,quote,access", [
    ("S200", "L1", "Bram total cost: 1120 USD.", "full"),
    ("S1", "L2", "Bram total cost: 1120 USD.", "full"),
    ("S1", "L1", "Bram total cost: 1210 USD.", "full"),
    ("S1", "L1", "Bram total cost: 1120 USD.", "metadata"),
])
def test_missing_or_metadata_only_quote_cannot_clear_evidence_gate(source, locator, quote, access):
    sources = build_sources([{"kind": "primary", "text": "Bram total cost: 1120 USD.", "access": access}])
    link = {"source": source, "locator": locator, "quote": quote}
    claims = [{"id": "C1", "statement": "Bram total cost was 1120 USD.", "material": True,
               "candidate": "Bram", "links": [link]}]
    assessments = [{**link, "claim_id": "C1", "semantic": "supported", "reason": "Fabricated fixture."}]
    result = audit(sources, ["Bram"], [], claims, assessments)
    assert result["claims"][0]["links"][0]["integrity"] == "fail"
    assert result["claims"][0]["status"] == "unverified"
    assert decide(result, [{"position": "Bram"}], {}, 1)["selected"] is None


def test_conflicting_primary_measurements_block_candidate():
    sources = build_sources([
        {"kind": "primary", "text": "Bram total cost: 1120 USD."},
        {"kind": "primary", "text": "Bram total cost: 1320 USD."},
    ])
    result = audit(sources, ["Bram"], [{"metric": "total cost", "op": "<=", "value": 1200, "unit": "USD"}], [], [])
    assert result["constraints"][0]["status"] == "unknown"
    assert result["eligible"] == []
    assert result["provisional"] == ["Bram"]
    assert decide(result, [{"position": "Bram"}], {}, 1)["verdict"] == "blocked"


def test_excluded_candidate_contradiction_is_preserved_with_primary_passages():
    request = procurement()
    sources = build_sources([item.model_dump() for item in request.sources])
    reported = {"source": "S1", "locator": "L2", "quote": "Aster sustained throughput: 224 jobs/hour."}
    independent = {"source": "S3", "locator": "L3", "quote": "Aster sustained throughput: 178 jobs/hour."}
    claims = [{"id": "C1", "statement": "Aster delivers 224 jobs/hour on the target workload.",
               "material": True, "candidate": "Aster", "links": [reported]}]
    assessments = [
        {**reported, "claim_id": "C1", "semantic": "supported", "reason": "Publication repeats the vendor figure."},
        {**independent, "claim_id": "C1", "semantic": "contradicted", "reason": "Primary trial measured 178."},
    ]
    verification = audit(sources, request.candidates, [item.model_dump() for item in request.constraints], claims, assessments)
    assert verification["claims"][0]["status"] == "disputed"
    assert decide(verification, [{"position": "Aster"}], {}, 1)["selected"] == "Bram"


def test_scope_unresolved_report_measurement_does_not_override_primary_failure():
    request = procurement()
    sources = build_sources([item.model_dump() for item in request.sources])
    verified = audit(sources, request.candidates, [item.model_dump() for item in request.constraints], [], [])
    dispute, = verified["measurement_disputes"]
    assert (dispute["candidate"], dispute["metric"], dispute["status"]) == (
        "Aster", "sustained throughput", "scope_unresolved",
    )
    assert {(row["source"], row["value"]) for row in dispute["reports"]} == {("S1", "224"), ("S2", "224")}
    assert {(row["source"], row["value"]) for row in dispute["primary"]} == {("S3", "178")}
    gate, = [row for row in verified["constraints"]
            if (row["candidate"], row["metric"]) == ("Aster", "sustained throughput")]
    assert gate["status"] == "fail"
    assert {row["source"] for row in gate["evidence"]} == {"S3"}
    assert "Aster" in verified["excluded"]
