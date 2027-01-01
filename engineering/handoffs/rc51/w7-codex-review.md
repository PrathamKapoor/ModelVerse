### W7 · RC5.1 handoff

**E-R5-09 — One vote per effective model family**

- Join each ballot by seat to its successful `seat-N-revision` invocation, or `seat-N-opening` when openings are final. Use the provider-returned `effective_model`, canonicalize known aliases, and map recognized families explicitly. Never infer identity from slot, requested model, or opening identity when a revision supplied the ballot. Missing or unrecognized identity gets zero weight. Use the same identity rules for independence reporting. `dissentra/runner.py:20–60,423–428,450–459`
- Share the tally between `decide()` and the baseline. Group by canonical family, collapsing identical effective models. A group contributes one vote only if every member names the same eligible candidate. Split groups abstain. Preserve raw ballots as dissent evidence. Duplicate A,A versus independent B yields 1–1 and abstains. Require a unique positive leader in Quorum and retain the baseline’s strict majority over known groups. Keep zero-call selection explicit for a unique constraint-qualified candidate. `dissentra/quorum.py:499–523,550–556` · `dissentra/runner.py:356–358,500–514`

**E-R5-11 — Gate escalation before research**

- Finish decisive deterministic cases locally. Escalate only with ≥3 seats, explicit consent, admitted routes, supplied evidence, and ambiguity that model analysis of that evidence could resolve and that could change the decision. Missing primary measurements, incompatible scopes, and hard failures require evidence or correction. Require positive time remaining, calls for outstanding checkpoints (fresh fixed minimum `1+3×seats`, plus known verifier batches), and token/credit headroom for initial dispatch. Recheck actual caps per attempt. Under-provisioning returns `blocked/adaptive_insufficient_seats`, zero attempts, and no selection. Persist the gate reason. `dissentra/schemas.py:89–118` · `dissentra/runner.py:183–226,311–403,415–479`
- Derive `llm_calls_used` from durable invocation rows on every exit, including partial failures. Count each dispatched retry, invalid output, timeout, or unknown outcome once. Admission denials and checkpoint hits add zero. Keep the immutable routing plan separate from the attempt total. `dissentra/runner.py:157–181,227–288,290–303,515–516`

**E-R5-13 — Live comparison**

- `python -m scripts.eval_rc51_challenge --live-consent --case-limit 6`. Freeze the existing six case inputs and oracle labels. Run local `deterministic_quorum` and submit the same inputs as `single`, `council`, and `adaptive` to the loopback API. Select configured direct NVIDIA `free` routes, cap spend at zero, and expose duplicate effective identities (`nim_1` and `nim_3` share a configured model). Poll to a bounded terminal checkpoint. Write 24 rows to `evidence/rc51-challenge-report.json` with case digest, outcome/error, run ID, effective identities, attempt count, latency, custody, and oracle metrics. Report unavailable arms separately from abstentions and disclose zero-call adaptive outcomes. `scripts/eval_rc5_challenge.py:24–133,163–181` · `models.toml:3–6` · `dissentra/api.py:349–351,380–389` · `dissentra/providers.py:106–129`

**Cross-review**

- **01/02:** Gate escalated adaptive custody too. Require the receipt-bound decision record ID on the expected board, active status, and parsed `content.digest` matching both recomputed content and local digest. Archived `r59` confirms nested digest and reopened status. `dissentra/api.py:484–505` · `dissentra/blackboard.py:451–460,486–506` · `evidence/modelverse-live/approved-irys.json:1`
- **07/10:** Initial sync and review recovery must share atomic acknowledgement. Under `BEGIN IMMEDIATE`, CAS run generation/dossier digest and matching pending operation ID/payload digest, then commit both updates or roll back. Resume reconciles that operation before inference routing. `dissentra/store.py:76–85,182–230` · `dissentra/api.py:455–465,519–542` · `dissentra/runner.py:522–549`
- **05/12:** Bind frozen inputs, exact passages, and every artifact/digest pair. GET manifest and approval share validation. Classify from terminal status, validated decision, routing, and custody before mode. `dissentra/api.py:43–172,414–419`

Read-only review. No files changed. Live NVIDIA and browser checks were not run.