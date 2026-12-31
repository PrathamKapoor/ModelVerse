import json

from dissentra.intelligence import load_output


def test_long_opening_explanation_is_valid_but_candidate_still_short():
    opening = {"position":"Bram", "reason":"Evidence weighs against copied reports. " * 23,
               "alternatives":["The other candidate uses a potentially faster route but misses the approved cost bound. " * 2]}
    assert load_output("opening", json.dumps(opening))["position"] == "Bram"
    opening["position"] = "Bram " * 200
    invalid_position = load_output("opening", json.dumps(opening))
    assert invalid_position["position"] is None
    assert invalid_position["unresolved_position"] == opening["position"]


def test_research_accepts_list_of_experiment_failure_modes():
    experiment = {key: "Controlled fixture" for key in ("dataset", "ground_truth", "baseline",
                  "metric", "holdout", "budget", "pass_criterion")}
    experiment["failure_modes"] = ["Calibration drift", "Workload mismatch"]
    research = {"summary":"Scope and context. " * 50,"experiments":[experiment]}
    result = load_output("research", json.dumps(research))
    assert result["experiments"][0]["failure_modes"] == "Calibration drift | Workload mismatch"
