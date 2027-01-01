# Release handoff

This repository contains the standalone project and its release evidence. Local databases, credentials and dependency installations are ignored.

## Responsibilities and evidence

- The native Codex coordinator implemented contracts, lifecycle, security boundaries, integration, and release review.
- NVIDIA `nim_2` drafted the provider adapter. NVIDIA `nim_3` drafted the controlled procurement dossier and initial Quorum implementation. The coordinator reviewed and corrected protocol shapes, typed model output, provenance and gate logic. Exact worker receipts and packets are under `engineering/`.
- Independent delegated workstreams implemented and tested the browser workspace, Blackboard MCP boundary and release verification. Structured handoffs are under `engineering/handoffs/`.
- Development used external workers for bounded source proposals from assigned task packets. Those model API calls had no filesystem access. Their candidate output was reviewed and integrated locally.
- The external provider routing, exact configured/effective model IDs and one repeated model family in the comparison are documented in RESOURCE-STATUS.md.
- [Qualification](RELEASE.md) and [machine-readable evidence](TEST-RESULTS.json) give the gate decisions. [Benchmark](evidence/benchmark.json) gives exact comparison data.

## Resume

Run the setup in README.md. The contract is in engineering/contracts.md. App behavior lives in dissentra/runner.py and dissentra/quorum.py. Blackboard snapshot and challenge reconciliation live in dissentra/blackboard.py. Test the exact route or checkpoint before changing it.

For a blocked run, inspect the timeline and phase artifact first. Invalid provider output shows validation locations and types. Resume keeps valid checkpoints. A budget amendment is explicit and bounded. An Irys-only retry reuses the prior dossier and outbox event identity.

G0 and G6 depend on the participant portal's exact submission cutoff, deliverables and publication terms. Keep the public push, hosted deployment and portal submission pending owner authorization. The release pack is local.

## Focused continuation

1. Confirm eligibility, required artifacts and the clock shown by the participant portal.
2. If desired, add separately labelled held-out live cases and independent human semantic grading before making performance claims.
3. Recheck pinned upstream dependency findings and rerun the live recovery ladder when updating Blackboard.
4. Add fine-grained constraints and richer retrieval formats as independent increments. The current exact numeric format makes the provided demo reproducible.
