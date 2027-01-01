# ModelVerse engineering handoff

The release branch descends directly from the published Dissentra commit `e41003fb58e3e642accf67b654c92362af82ceef`. GitHub renamed the same repository to [PrathamKapoor/ModelVerse](https://github.com/PrathamKapoor/ModelVerse). An authenticated read verified that repository ID 1520151808 and the base `main` SHA stayed the same. Old and new Git URLs resolved to the same branch during verification. Local backup branches, tags, and unrelated projects were preserved.

## Reproduce

- Use the [README](README.md) to install locked dependencies and the pinned Irys bundle, then run `python -m modelverse`. `python -m dissentra` is the compatibility alias.
- Use **Explore recorded case** for the read-only archive. Use the procurement fixture and authorized credentials to run a live decision.
- Shut down the serving process before an offline backup. `python -m modelverse.state backup SOURCE DESTINATION` verifies a new snapshot. Restore to a new directory with `python -m modelverse.state restore BACKUP NEW_STATE`, then select it with `MODELVERSE_DATA_DIR`. Roll back by selecting the prior directory and prior source revision.
- The existing `.dissentra/data` default and `DISSENTRA_DATA_DIR` work without a move. Irys keys and record IDs keep their historical namespace for idempotency.
- Use [the container profile](submission/LOCAL-CONTAINER.md) only on loopback. Confirm exact hosted and CI results separately.

## Evidence and next actions

- [Worker and usage record](evidence/modelverse-live/worker-usage.json) separates actual calls, model proposals, cost units and test execution. Provider balances were not reported. The private campaign checkpoint holds original packets and attempts.
- [Verification ledger](TEST-RESULTS.json), [traceability](engineering/MODELVERSE-TRACEABILITY.md) and [release gates](RELEASE.md) map actual results to source and evidence.
- The participant dashboard remains the authority for cutoff, reuse, licensing, and required fields. Submit only when these conditions are verified. [Submission kit](submission/README.md)
- A later full hosting campaign needs tenant isolation, secure session handling, documented cost accounting, production persistence, limits against abusive clients, and independently verified remote recovery. Until then use local live mode and static replay.

## ModelVerse 1.0 RC2 Continuation

- Branch `modelverse-rc2` descends directly from qualified RC1 commit `0c98401a150a8af683a9b1207106ac7fd3cf9d9f` (`v1-rc1` preserved intact).
- All 14 backend/replay guardrails in `tests/test_rc2_guardrails.py` are implemented and passing alongside the 78 RC1 tests (`92 passed, 1 skipped`).
- Worker dispatch ledger (`engineering/rc2-worker-ledger.json`) records all six configured development slots (`nim_1`–`nim_4`, `adaption_1`, `adaption_2`) using strictly numbered keys (no shared `ADAPTION_API_KEY`).
- Showcase artifacts: `blender/` (4.5.18 LTS procedural source + `modelverse_factory.blend`), `web-rc2/` (React 19 + TS + self-hosted OFL fonts + native `esbuild`), `docs/` (GitHub Pages output), `submission/replay/` (offline single-file JS/CSS + relative media).
- Rollback: check out `v1-rc1` (`0c98401a150a8af683a9b1207106ac7fd3cf9d9f`) or restore `.dissentra/backup-*` into a fresh `MODELVERSE_DATA_DIR`. G7 public multi-user live inference remains HOLD.
