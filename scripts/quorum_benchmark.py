"""Score synthetic Quorum cases against explicit preset expectations offline."""

import argparse
from collections import Counter
from itertools import combinations
import hashlib
import json
from pathlib import Path
import time

from dissentra import quorum


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "fixtures" / "modelverse-quorum-inputs-v1.json"
LABELS = ROOT / "fixtures" / "modelverse-quorum-labels-v1.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def judge(case):
    verification = quorum.audit(quorum.build_sources(case["sources"]), case["candidates"],
                                case["constraints"], case["claims"], case["assessments"])
    decision = quorum.decide(verification, [{"position": position} for position in case["positions"]], {}, 1)
    origins = verification["origins"]
    known_pairs = [
        [a["source"], b["source"]] for a, b in combinations(origins, 2)
        if a["status"] == b["status"] == "known" and a["group"] == b["group"]
    ]
    return {
        "selected": decision["selected"], "verdict": decision["verdict"],
        "dissent_count": len(decision["dissent"]),
        "eligible": verification["eligible"], "excluded": verification["excluded"],
        "provisional": verification["provisional"],
        "claims": {claim["id"]: claim["status"] for claim in verification["claims"]},
        "quote_integrity": {f"{claim['id']}|{link['source']}|{link['locator']}": link["integrity"]
                            for claim in verification["claims"] for link in claim["links"]},
        "known_same_origin_pairs": known_pairs,
        "origin_status": {origin["source"]: origin["status"] for origin in origins},
        "shared_sources": [origin["source"] for origin in origins if origin["shared"]],
        "constraint_checks": {f"{check['candidate']}|{check['metric']}": check["status"]
                              for check in verification["constraints"]},
        "measurement_disputes": [f"{row['candidate']}|{row['metric']}"
                                 for row in verification["measurement_disputes"]],
        "hard_constraint_violation": decision["selected"] in verification["excluded"],
        "independent_feasible_selected": (
            decision["selected"] is not None
            and decision["selected"] not in verification["excluded"]
            and decision["selected"] in verification["eligible"]
        ),
    }


def pairs(rows):
    return {tuple(pair) for pair in rows}


def evaluate():
    dataset = json.loads(INPUTS.read_text(encoding="utf-8"))
    label_file = json.loads(LABELS.read_text(encoding="utf-8"))
    labels = label_file["labels"]
    case_ids = [case["id"] for case in dataset["cases"]]
    if not dataset["synthetic"] or dataset["dataset"] != label_file["dataset"]:
        raise ValueError("Input and label dataset versions are incompatible.")
    if len(case_ids) != len(set(case_ids)) or set(case_ids) != labels.keys():
        raise ValueError("Each fixture must have one independently specified label.")
    by_partition = {}
    fields = Counter()
    fields_passed = Counter()
    group_counts = Counter()
    results = []
    for case in dataset["cases"]:
        started = time.perf_counter()
        result = judge(case)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        expected = labels[case["id"]]
        if not expected or expected.keys() - result.keys():
            raise ValueError(f"Invalid label fields for {case['id']}.")
        comparisons = {key: result[key] == value for key, value in expected.items()}
        passed = all(comparisons.values()) and not result["hard_constraint_violation"]
        partition = by_partition.setdefault(case["partition"], {"passed": 0, "total": 0})
        partition["passed"] += passed
        partition["total"] += 1
        for key, matches in comparisons.items():
            fields[key] += 1
            fields_passed[key] += matches
        if "known_same_origin_pairs" in expected:
            observed, true = pairs(result["known_same_origin_pairs"]), pairs(expected["known_same_origin_pairs"])
            group_counts["true_positive"] += len(observed & true)
            group_counts["false_positive"] += len(observed - true)
            group_counts["false_negative"] += len(true - observed)
        results.append({"id": case["id"], "title": case["title"], "partition": case["partition"],
                        "passed": passed, "elapsed_ms": elapsed_ms, "expected": expected,
                        "observations": {key: result[key] for key in (*expected, "hard_constraint_violation")}})
    tp, fp, fn = (group_counts[key] for key in ("true_positive", "false_positive", "false_negative"))
    return {
        "dataset": dataset["dataset"], "scope": "Offline deterministic Quorum only. Supplied semantic judgments are fixture inputs.",
        "reported_limits": [
            "No model calls, cost measurements, statistical claims, or production accuracy inferences.",
            "Codex assigned expectations from the written requirements before scoring. Independent human review is pending.",
            "The separate historical four-mode benchmark contains live model recordings.",
        ],
        "input_sha256": digest(INPUTS), "label_sha256": digest(LABELS),
        "engine_sha256": digest(Path(quorum.__file__)),
        "passed": sum(row["passed"] for row in results), "total": len(results), "partitions": by_partition,
        "field_checks": {key: {"passed": fields_passed[key], "total": count} for key, count in sorted(fields.items())},
        "known_origin_pair_precision": {"correct": tp, "denominator": tp + fp},
        "known_origin_pair_recall": {"correct": tp, "denominator": tp + fn},
        "hard_constraint_violations": sum(row["observations"]["hard_constraint_violation"] for row in results),
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write case-level evaluation JSON to this path.")
    options = parser.parse_args()
    report = evaluate()
    if options.output:
        options.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{report['passed']}/{report['total']} deterministic synthetic Quorum cases passed.")
    for row in report["results"]:
        if not row["passed"]:
            print(f"{row['id']} failed: expected={row['expected']!r}; observed={row['observations']!r}")
    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
