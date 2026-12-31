import argparse
import pytest

from scripts.benchmark import score, validated_url


def test_benchmark_separates_missing_outcome_from_incorrect_recommendation():
    minimal = {"id": "unit-case", "mode": "vote", "status": "partial", "artifacts": {}, "invocations": []}
    missing = score(minimal, None, "fixture")
    assert missing["correctness"] == {"count": 0, "total": 0}
    assert missing["source_origin_pairs"] is None
    assert missing["input_tokens"] is None
    assert missing["cost_credits"] is None
    wrong = score({**minimal, "status": "awaiting_review",
                   "decision": {"selected": "Aster", "verdict": "qualified"},
                   "artifacts": {"openings": [{"position": "Aster"} for _ in range(3)]}},
                  1.0, "fixture")
    assert wrong["correctness"] == {"count": 0, "total": 1}
    assert wrong["constraint_compliance"] == {"count": 0, "total": 1}
    assert wrong["incorrect_unanimous_openings"] == {"count": 1, "total": 1}


def test_benchmark_does_not_treat_one_model_as_unanimous():
    result = score({"id": "unit-case", "mode": "single", "status": "awaiting_review",
                    "decision": {"selected": "Bram", "verdict": "qualified"},
                    "artifacts": {"openings": [{"position": "Bram"}]}}, 1, "fixture")
    assert result["correctness"] == {"count": 1, "total": 1}
    assert result["incorrect_unanimous_openings"] == {"count": 0, "total": 0}


def test_benchmark_only_accepts_loopback_urls():
    assert validated_url("http://127.0.0.1:8765/") == "http://127.0.0.1:8765"
    with pytest.raises(argparse.ArgumentTypeError):
        validated_url("https://outside.invalid/")


def test_benchmark_flags_freeform_position_without_inventing_an_opposing_vote():
    result = score({"id": "unit-case", "mode": "vote", "status": "awaiting_review",
                    "decision": {"selected": "Bram", "verdict": "qualified"},
                    "artifacts": {"openings": [
                        {"position": "Bram"}, {"position": "Bram"},
                        {"position": "Bram if the lab workload represents production."}
                    ]}}, 1, "fixture")
    assert result["opening_votes"] == {"Bram": 2}
    assert result["unresolved_positions"] == ["Bram if the lab workload represents production."]
    assert result["incorrect_unanimous_openings"] == {"count": 0, "total": 0}
