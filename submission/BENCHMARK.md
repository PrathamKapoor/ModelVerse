# Evaluation summary

## Recorded four-mode comparison

The predecessor ran Single, Vote, Council, and Verified Council on one labelled synthetic procurement case. All four recommended Bram. Verified Council exposed hard-limit exclusions, source lineage, and Blackboard continuity. This case shows auditability differences and cannot establish an accuracy advantage. Actual call counts, compute differences and any usage unknowns remain in the [historical comparison](../evidence/benchmark.json).

## Current deterministic Quorum extension

| Measure | Observed |
| --- | --- |
| Labelled case outcomes | 23/23 |
| Development partition | 13/13 |
| Held-out partition | 10/10 |
| Selected candidate checks | 13/13 |
| Quote integrity checks | 8/8 |
| Claim classification checks | 10/10 |
| Known-origin pair precision | 3/3 |
| Known-origin pair recall | 3/3 |
| Hard-constraint violations | 0 across 23 cases |

These are synthetic code checks. The held-out outcomes were fixed before scoring and were not used to tune the implementation. Codex authored the explicit expected values from the documented requirements. Independent human review is pending. Semantic judgments are provided as controlled inputs. The runner records no model calls or costs, and results do not estimate model interpretation accuracy. [Input cases](../fixtures/modelverse-quorum-inputs-v1.json) · [Expected labels](../fixtures/modelverse-quorum-labels-v1.json) · [Digest-bearing results](../evidence/modelverse-quorum-benchmark.json)

To reproduce locally:

    python -m scripts.quorum_benchmark --output .dissentra/quorum-results.json

The earlier B01–B10 cases remain traceable to their own paths. Recovery, injected sources, and missing seats also require the separate lifecycle and integration tests. [Traceability](../engineering/MODELVERSE-TRACEABILITY.md)
