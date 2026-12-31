# G-01 verification and benchmark packet

task_id: G-01
department: Verification and security
objective: Independently exercise requirements and compare four live decision modes using a labelled procurement case.
reason_for_task: Distinguish deterministic gate behavior and isolated workflow from product-level live evidence.
priority: P0
assigned_worker: release_tests
dependencies: Runner and API contracts, synthetic corpus, NVIDIA developer routes and pinned Irys MCP.
authoritative_documents: 01, 02 and 05 in the adjacent folder
relevant_sections: 05 sections 2 through 5, 02 lifecycle, original evidence custody and role isolation
owned_files: tests, scripts/benchmark.py, this packet, engineering/handoffs/verification.md
read_only_files: dissentra and fixtures
required_interfaces: public run API, Quorum audit, Runner
deliverables: pytest checks, four-mode benchmark runner and independent handoff
acceptance_criteria: frozen ground truth, independent fake-provider request inspection, live receipt denominators, reproducible run and recovery tests
verification_commands: python -m pytest -q tests; python scripts/benchmark.py --live-consent --url http://127.0.0.1:8765
security_constraints: loopback only, synthetic dossier, NVIDIA developer connections, no metered calls or secret disclosure
time_budget: first deterministic pass and benchmark harness within ten minutes
inference_budget: no inference in pytest; one initial run per comparison strategy
stop_conditions: tests complete or findings reproduced; live blocked outcome recorded explicitly
handoff_requirements: commands, denominators, exact findings, candidate and limitations
