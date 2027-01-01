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
