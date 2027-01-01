"""Durable phase runner with isolated model dispatch and auditable call reservations."""
import asyncio
from collections import Counter
from decimal import Decimal
import random
from uuid import uuid4

from .intelligence import instruction_for, parse_output
from .providers import ProviderError
from .quorum import audit, decide
from .schemas import VERIFIED_MODES
from .store import canonical, digest, event, now, timestamp
from .usage import UsageLedger


ACTIVE = {"queued", "running", "waiting"}
ROLES = ("Architect", "Skeptic", "Feasibility analyst", "Scientific reviewer", "User impact analyst", "Risk analyst")


def model_family(model_id: str | None) -> str:
    """E08/E-R5-09: Map exact model IDs to canonical families so duplicate seats never masquerade as independent."""
    raw = (model_id or "").lower().split("/")[-1].strip()
    if not raw:
        return "unknown"
    if "nemotron-3.5-super" in raw:
        return "nemotron-3.5-super"
    if "nemotron-3-ultra" in raw:
        return "nemotron-3-ultra"
    if "inkling" in raw:
        return "inkling"
    if "glm-5" in raw or raw.startswith("glm"):
        return "glm"
    if "deepseek" in raw:
        return "deepseek"
    if raw.startswith("fixture-"):
        return raw
    return raw.split("-")[0]


def independence_summary(openings: list[dict]) -> dict:
    """E08: Report actual seat count vs distinct effective models and model families."""
    seats = []
    for row in openings:
        model = row.get("model") or row.get("requested_model")
        seats.append({
            "seat": row.get("seat"),
            "slot": row.get("slot"),
            "provider": row.get("provider"),
            "model": model,
            "family": model_family(model),
        })
    distinct_models = sorted({s["model"] for s in seats if s["model"]})
    distinct_families = sorted({s["family"] for s in seats if s["family"] and s["family"] != "unknown"})
    return {
        "seat_count": len(seats),
        "distinct_model_count": len(distinct_models),
        "distinct_models": distinct_models,
        "distinct_family_count": len(distinct_families),
        "distinct_families": distinct_families,
        "shared_family_warning": len(distinct_families) < len(seats),
        "seats": seats,
    }


class Pause(Exception):
    def __init__(self, code, message, status="blocked"):
        self.code, self.message, self.status = code, message, status


def public_corpus(sources):
    return [{key: source.get(key) for key in ("id", "title", "access", "kind", "identifier", "origin",
             "origin_basis", "publisher", "publication_year", "passages")} for source in sources]


class Runner:
    def __init__(self, store, providers, blackboard):
        self.store = store
        self.providers = providers
        self.blackboard = blackboard
        self.tasks = {}
        self.active = {}
        self.worker = asyncio.Lock()
        self.capacity = asyncio.Semaphore(2)
        self.usage = UsageLedger(store, getattr(providers, "settings", {}))

    def start(self, run):
        key = run["id"]
        if key in self.tasks:
            return
        self.active[key] = run
        task = asyncio.create_task(self.execute(run), name="run:" + key)
        self.tasks[key] = task
        task.add_done_callback(lambda _: (self.tasks.pop(key, None), self.active.pop(key, None)))

    def restore(self):
        for run in self.store.all(10000):
            if run["status"] not in ACTIVE:
                continue
            if run["status"] == "queued":
                self.start(run)
                continue
            for invocation in run["invocations"]:
                if invocation["status"] == "pending":
                    invocation["status"] = "unknown"
                    invocation["ended_at"] = now()
                    if invocation.get("reservation_id"):
                        self.usage.settle(invocation["reservation_id"], None)
            run["status"] = "partial"
            interrupted_sync = run["phase"] in {"irys", "decision"} and run["decision"] and run["irys"]["status"] == "pending"
            run["error"] = ({"code": "irys_pending", "message": "Blackboard acknowledgement interrupted. Resume reconciles the saved dossier."}
                            if interrupted_sync else
                            {"code": "interrupted", "message": "Run interrupted. Resume uses completed checkpoints. Pending provider usage may be unknown."})
            event(run, run["phase"], run["error"]["message"])
            self.store.save(run)

    async def shutdown(self):
        for task in list(self.tasks.values()):
            task.cancel()
        await asyncio.gather(*list(self.tasks.values()), return_exceptions=True)

    async def cancel(self, run):
        key = run["id"]
        run = self.active.get(key, run)
        if run["status"] not in ACTIVE:
            return run
        run["cancel_requested"] = True
        run["status"] = "cancelled"
        for invocation in run["invocations"]:
            if invocation["status"] == "pending":
                invocation["status"] = "unknown"
                invocation["ended_at"] = now()
        event(run, run["phase"], "Cancelled. An in-flight request may still count toward provider usage.")
        self.store.save(run)
        if key in self.tasks:
            task = self.tasks[key]
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return run

    def phase(self, run, phase, message):
        if run.get("cancel_requested") or run["status"] == "cancelled":
            raise asyncio.CancelledError
        if run["phase"] != phase or run["status"] == "queued":
            run["phase"] = phase
            event(run, phase, message)
        run["status"] = "running"
        self.store.save(run)

    def artifact(self, run, name, data):
        if run.get("cancel_requested") or run["status"] == "cancelled":
            raise asyncio.CancelledError
        if name in run["artifacts"]:
            return
        run["artifacts"][name] = data
        run["artifact_digests"][name] = digest(data)
        event(run, run["phase"], f"Saved {name} checkpoint.")
        self.store.save(run)

    async def call(self, run, key, stage, slot, payload):
        if key in run["checkpoints"]:
            return run["checkpoints"][key]
        instruction = instruction_for(stage)
        for retry in range(2):
            try:
                result = await self.dispatch(run, key, slot, stage, instruction, payload)
                if result is not None:
                    return result
                instruction += "\nThe previous response did not validate. Keep prose brief (one sentence per string) and use only the exact JSON types required."
            except ProviderError as error:
                # F03: inspect ONLY attempts belonging to THIS key + durable ledger (never a free sibling!)
                own = [item for item in run["invocations"] if item.get("key") == key]
                latest = own[-1] if own else {}
                route = self.providers.routes.get(slot) if hasattr(self.providers, "routes") else None
                is_metered = bool(latest.get("reservation_id")) or (route is not None and getattr(route, "cost_status", "free") != "free")
                if is_metered and (latest.get("status") in {"pending", "unknown", "failed"} or self.usage.has_unknown_for_attempt(run["id"], key)):
                    return None
                if error.code not in {"rate_limit", "provider_unavailable"} or retry:
                    return None
                delay = max(2, error.retry_after or 0)
                if delay > 15 or timestamp() + delay >= run["deadline"]:
                    return None
                await asyncio.sleep(delay)
        return None

    async def dispatch(self, run, key, slot, stage, instruction, payload):
        async with self.capacity:
            request = run["request"]
            remaining = run["deadline"] - timestamp()
            if remaining <= 0 or len(run["invocations"]) >= request["max_calls"]:
                event(run, stage, "Dispatch withheld by the recorded attempt or elapsed-time cap.")
                self.store.save(run)
                raise ProviderError("budget_exhausted", "The call or elapsed-time cap is exhausted.")
            try:
                route = self.providers.admit(slot, request["allow_unknown_cost"])
            except ProviderError as error:
                event(run, stage, f"{slot}: {error}")
                self.store.save(run)
                raise
            estimated_input = len(instruction.encode()) + len(canonical(payload).encode()) + 512
            max_output = request["max_tokens"]
            tokens_reserved = estimated_input + max_output
            charged_tokens = sum(item["charged_tokens"] for item in run["invocations"])
            cost = self.providers.estimated_cost(route, estimated_input, max_output)
            used = sum(Decimal(item["charged_credits"]) for item in run["invocations"])
            if charged_tokens + tokens_reserved > request["max_total_tokens"] or used + cost > Decimal(request["spend_cap_credits"]):
                event(run, stage, "Dispatch withheld because the remaining token or credit cap is too low.")
                self.store.save(run)
                raise ProviderError("budget_exhausted", "Token or credit cap exhausted.")
            attempt = {"key": key, "stage": stage, "slot": slot, "status": "pending", "started_at": now(),
                       "requested_model": route.model, "provider": route.provider, "skill_version": "1.0.0",
                       "context_digest": digest({"instruction": instruction, "payload": payload}),
                       "charged_tokens": tokens_reserved, "charged_credits": str(cost)}
            reservation = None
            account = getattr(route, "account_ref", None)
            if account and cost:
                if self.usage.has_unknown_for_attempt(run["id"], key):
                    event(run, stage, f"{key}: withheld because a prior metered attempt is unresolved.")
                    self.store.save(run)
                    raise ProviderError("budget_exhausted", "Prior metered attempt for this key is unresolved.")
                reservation = uuid4().hex
                try:
                    self.usage.reserve(reservation, account, cost, run_id=run["id"], attempt_key=key)
                except ProviderError as error:
                    event(run, stage, str(error))
                    self.store.save(run)
                    raise
                attempt["account_ref"] = account
                attempt["reservation_id"] = reservation
            run["invocations"].append(attempt)
            event(run, stage, f"Dispatched {key} to {slot}.")
            self.store.save(run)
            if reservation:
                self.usage.mark_dispatched(reservation)
            try:
                timeout = min(75, remaining)
                async with asyncio.timeout(timeout):
                    result = await self.providers.invoke(slot, instruction, payload, max_output, timeout,
                                                         allow_unknown_cost=request["allow_unknown_cost"])
            except TimeoutError:
                if reservation:
                    self.usage.settle(reservation, None)
                error = ProviderError("timeout", "Provider did not return within the allotted time.")
                attempt.update(status="unknown", error=error.to_dict(), ended_at=now())
                self.store.save(run)
                raise error from None
            except ProviderError as error:
                if reservation:
                    self.usage.settle(reservation, None)
                ambiguous = error.code in {"timeout", "network_error"} or (reservation and error.code in {
                    "provider_unavailable", "invalid_response", "secret_in_output"})
                attempt.update(status="unknown" if ambiguous else "failed",
                               error=error.to_dict(), ended_at=now())
                event(run, stage, f"{key}: {error}")
                self.store.save(run)
                raise
            except asyncio.CancelledError:
                if reservation:
                    self.usage.settle(reservation, None)
                if attempt["status"] == "pending":
                    attempt.update(status="unknown", ended_at=now())
                raise
            if run.get("cancel_requested") or run["status"] == "cancelled":
                if reservation:
                    self.usage.settle(reservation, None)
                if attempt["status"] == "pending":
                    attempt.update(status="unknown", ended_at=now())
                raise asyncio.CancelledError
            output = result.pop("output_text")
            incomplete = result.get("finish") in {
                "length", "incomplete", "failed", "content_filter", "cancelled", "in_progress"}
            body, validation = (None, [{"type": "provider_incomplete"}]) if incomplete else parse_output(stage, output)
            attempt.update(result)
            usage = result["usage"]
            if all(type(value) is int for value in usage.values()):
                attempt["charged_tokens"] = sum(usage.values())
            if result.get("cost_credits") is not None and not reservation:
                attempt["charged_credits"] = result["cost_credits"]
            if reservation:
                # The provider reports dollars. The local authorization is in credits.
                self.usage.settle(reservation, None)
            attempt.update(status="succeeded" if body else "invalid_output", ended_at=now())
            if validation:
                attempt["validation"] = validation
            if attempt["status"] == "succeeded" and body:
                run["checkpoints"][key] = body
            if reservation and attempt["status"] == "succeeded":
                self.usage.settle(reservation, None, response_digest=digest(body))
            event(run, stage, f"{key}: {'validated output' if body else 'invalid structured output'}.")
            self.store.save(run)
            return body

    async def execute(self, run):
        try:
            async with self.worker:
                await self.pipeline(run)
        except asyncio.CancelledError:
            raise
        except Pause as exc:
            run.update(status=exc.status, error={"code": exc.code, "message": exc.message})
            event(run, run["phase"], exc.message)
            self.store.save(run)
        except Exception as exc:
            run.update(status="failed", error={"code": "internal_error", "message": type(exc).__name__})
            event(run, run["phase"], "Unexpected run failure. Saved checkpoints remain available.")
            self.store.save(run)

    async def pipeline(self, run):
        spec = run["request"]
        mode = run["mode"]
        sources = public_corpus(run["sources"])
        artifacts = run["artifacts"]
        # G4 / E04 / E-R5-01 / E-R5-02 / E-R5-11: Complete deterministic-first adaptive routing state machine!
        custody_policy = run.get("custody_policy") or (
            "offline_advisory" if spec.get("custody_policy") == "offline_advisory" and mode == "adaptive"
            else "required" if mode in (*VERIFIED_MODES, "adaptive")
            else "not_required"
        )
        run["custody_policy"] = custody_policy
        if mode == "adaptive":
            candidates = list(dict.fromkeys(spec.get("candidates") or []))
            structured_rows = spec.get("structured_evidence") or []
            det_ver = audit(run["sources"], candidates, spec["constraints"], [], [], structured_evidence=structured_rows)
            unresolved_constraints = [c for c in det_ver["constraints"] if c["status"] == "unknown"]
            disputes = det_ver.get("measurement_disputes") or []
            incompat = det_ver.get("comparability_issues") or []
            struct_conflicts = det_ver.get("structured_conflicts") or []
            det_sufficient = (
                bool(spec["constraints"])
                and not unresolved_constraints
                and not disputes
                and not incompat
                and not struct_conflicts
            )
            steps = [
                "validate_evidence",
                "deterministic_quorum_attempt",
                "identify_material_ambiguity",
            ]
            trace = {
                "mode": "adaptive",
                "requested_mode": "adaptive",
                "effective_mode": "adaptive_deterministic",
                "custody_policy": custody_policy,
                "steps": steps,
                "route_reason_code": (
                    "deterministic_sufficient" if det_sufficient
                    else "deterministic_no_consent" if not spec["consent"]
                    else "escalated_unresolved_evidence"
                ),
                "escalated": False,
                "llm_calls_used": 0,
                "model_calls_avoided_estimate": 13 if det_sufficient else 0,
                "deterministic_eligible": det_ver["eligible"],
                "deterministic_excluded": det_ver["excluded"],
                "deterministic_provisional": det_ver["provisional"],
                "unresolved_constraint_count": len(unresolved_constraints),
                "measurement_dispute_count": len(disputes),
                "comparability_issue_count": len(incompat),
                "structured_conflict_count": len(struct_conflicts),
            }
            # E-R5-11: Pre-dispatch policy gate before escalating (require >=3 seats, consent, sources, budget!)
            min_calls_needed = 1 + 3 * len(spec["seats"])
            insufficient_reason = None
            if not det_sufficient and spec["consent"]:
                if len(spec["seats"]) < 3:
                    insufficient_reason = "adaptive_insufficient_seats"
                elif not run["sources"]:
                    insufficient_reason = "corpus_required"
                elif run["deadline"] <= timestamp() or spec["max_calls"] < min_calls_needed:
                    insufficient_reason = "adaptive_insufficient_budget"

            if det_sufficient or not spec["consent"] or insufficient_reason:
                if insufficient_reason:
                    trace["route_reason_code"] = insufficient_reason
                    trace["effective_mode"] = "adaptive_deterministic_blocked"
                    steps.extend(["pre_dispatch_policy_blocked", "skip_inference_record_receipt", "apply_hard_constraints"])
                else:
                    steps.extend(["skip_inference_record_receipt", "apply_hard_constraints", "require_human_review_if_eligible"])
                run["effective_mode"] = trace["effective_mode"]
                self.phase(run, "verify", "Evaluating deterministic Quorum constraints with zero model calls.")
                det_ver["reviewer"] = {"resource": "deterministic_quorum", "method": "exact Decimal SI, comparability & origin audit (0 LLM calls)"}
                if "verification" not in artifacts:
                    self.artifact(run, "verification", det_ver)
                if "routing_trace" not in artifacts:
                    self.artifact(run, "routing_trace", trace)
                favored = det_ver["eligible"]
                revisions = (
                    [{"position": favored[0], "reason": "Unique candidate passing all hard constraints."}]
                    if (len(favored) == 1 and not insufficient_reason)
                    else []
                )
                if run["decision"] is None:
                    decision = decide(det_ver, revisions, {"issues": [], "experiments": []}, run["version"])
                    if insufficient_reason:
                        decision["verdict"] = "blocked"
                        decision["selected"] = None
                        decision["recommendation"] = f"Abstain: escalation blocked by pre-dispatch policy ({insufficient_reason})."
                    decision["routing_trace"] = trace
                    decision["digest"] = digest(decision)
                    run["decision"] = decision
                    run["verdict"] = decision["verdict"]
                    self.artifact(run, "decision", decision)
                # E-R5-02: Zero LLM calls != zero Irys operations! Sync to Blackboard whenever custody_policy == 'required'.
                if custody_policy == "required" and (run.get("irys") or {}).get("status") != "synced":
                    await self._sync_and_reconcile_irys(run, required_label="adaptive_deterministic")
                if run["review"]:
                    run.update(status="completed", phase="decision", error=None, persistence_only=False)
                elif run["decision"]["verdict"] == "blocked":
                    run.update(status="blocked", phase="decision")
                else:
                    run.update(status="awaiting_review", phase="decision")
                event(run, "decision", f"Adaptive route completed with 0 LLM calls ({trace['route_reason_code']}).")
                self.store.save(run)
                return
            trace["escalated"] = True
            trace["effective_mode"] = "verified"
            steps.extend(["inference_permitted_and_useful", "dispatch_verified_workload"])
            run["effective_mode"] = "verified"
            if "routing_trace" not in artifacts:
                self.artifact(run, "routing_trace", trace)
            event(run, "research", f"Adaptive escalation triggered: {len(unresolved_constraints)} unknown constraints, {len(disputes)} disputes, {len(incompat)} comparability issues.")
            mode = "verified"
        else:
            run["effective_mode"] = mode

        if not spec["consent"]:
            raise Pause("consent_required", "Remote inference consent is required before sending the corpus.")
        if mode in VERIFIED_MODES and not run["sources"]:
            raise Pause("corpus_required", "Add sources before running evidence verification.")
        if mode == "vote" and not spec["candidates"]:
            raise Pause("candidates_required", "Supply finite candidates before running a majority vote.")
        # F07: Persistence-only recovery (e.g. pending Blackboard approval sync) must NOT require provider credentials!
        persistence_only = (
            bool(run.get("persistence_only"))
            or bool(run.get("error") and run["error"].get("code") == "irys_pending")
            or (run.get("decision") is not None and (mode not in VERIFIED_MODES or "verification" in artifacts))
        )
        if not persistence_only:
            try:
                for slot in spec["seats"]:
                    self.providers.admit(slot, spec["allow_unknown_cost"])
            except ProviderError as exc:
                raise Pause(exc.code, str(exc)) from None

        self.phase(run, "research", "Framing the investigation and indexing supplied sources.")
        brief = run["brief"]
        if mode in VERIFIED_MODES and "research" not in artifacts:
            research = await self.call(run, "research", "research", spec["seats"][0], {"brief": brief, "corpus": sources})
            if research is None:
                raise Pause("research_unavailable", "Problem framing did not produce a valid result.", "partial")
            queries = list(dict.fromkeys(source["retrieval_query"] for source in run["sources"]
                                        if source.get("retrieval_query")))
            research.update(coverage="Supplied corpus and selected bibliographic results" if queries else "Supplied corpus only",
                            search_queries=queries, sources=[source["id"] for source in sources],
                            weights={"novelty evidence":25,"problem fit":25,"feasibility":20,"validation":20,"impact":10})
            self.artifact(run, "research", research)
        research = artifacts.get("research", {})
        if research.get("clarification") and not spec["constraints"] and not spec["candidates"]:
            raise Pause("material_ambiguity", research["clarification"])
        candidates = list(dict.fromkeys(spec["candidates"] or research.get("candidates", [])))
        shared = {"brief": brief, "corpus": sources, "permitted_candidates": candidates}
        seats = [(f"seat-{index + 1}", role, slot) for index, (role, slot) in enumerate(zip(ROLES, spec["seats"]))]
        self.phase(run, "openings", "Collecting independent opening positions.")
        if "openings" not in artifacts:
            outputs = await asyncio.gather(*(self.call(run, seat + "-opening", "opening", slot, {**shared, "role": role})
                                             for seat, role, slot in seats))
            if not all(outputs):
                raise Pause("opening_threshold", "Independent opening threshold was not met. Successful openings are saved.", "partial")
            openings = []
            for (seat, role, slot), opening in zip(seats, outputs):
                attempt = next(row for row in reversed(run["invocations"]) if row["key"] == seat + "-opening")
                openings.append({**opening, "seat": seat, "role": role, "slot": slot, "model": attempt.get("effective_model"),
                                 "provider": attempt.get("effective_provider"), "context_digest": attempt["context_digest"]})
            self.artifact(run, "openings", openings)
            self.artifact(run, "independence", independence_summary(openings))
        openings = artifacts["openings"]
        if not candidates:
            candidates = list(dict.fromkeys(row["position"] for row in openings if row["position"]))
        positions = openings
        if mode in {"council", *VERIFIED_MODES}:
            self.phase(run, "review", "Reviewing anonymized peer arguments.")
            shuffle = random.Random(run["id"])
            shuffled = list(openings)
            shuffle.shuffle(shuffled)
            anonymous = [{"alias": f"Position {index + 1}", **{field: row[field] for field in
                          ("position", "reason", "assumptions", "claims")}} for index, row in enumerate(shuffled)]
            mapping = {row["seat"]: anonymous[index]["alias"] for index, row in enumerate(shuffled)}
            if "reviews" not in artifacts:
                result = await asyncio.gather(*(self.call(run, seat + "-review", "review", slot, {**shared,
                    "own_argument": next(row for row in anonymous if row["alias"] == mapping[seat]),
                    "peer_arguments": [row for row in anonymous if row["alias"] != mapping[seat]]})
                                                for seat, _, slot in seats))
                if not all(result):
                    raise Pause("review_incomplete", "One or more peer reviews are incomplete.", "partial")
                self.artifact(run, "reviews", [{**row, "seat": seat} for row, (seat, _, _) in zip(result, seats)])
                self.artifact(run, "review_aliases", mapping)
            self.phase(run, "revision", "Recording revisions and retained dissent.")
            if "revisions" not in artifacts:
                result = await asyncio.gather(*(self.call(run, seat + "-revision", "revision", slot, {**shared,
                    "own_argument": next(row for row in anonymous if row["alias"] == mapping[seat]),
                    "anonymous_reviews": [{k: v for k, v in row.items() if k != "seat"} for row in artifacts["reviews"]]})
                                                for seat, _, slot in seats))
                if not all(result):
                    raise Pause("revision_incomplete", "One or more revisions are incomplete.", "partial")
                revs = []
                for row, (seat, _, slot) in zip(result, seats):
                    att = next((r for r in reversed(run["invocations"]) if r["key"] == seat + "-revision" and r.get("status") == "succeeded"), {})
                    eff_model = att.get("effective_model")
                    revs.append({
                        **row,
                        "seat": seat,
                        "slot": slot,
                        "model": eff_model,
                        "provider": att.get("effective_provider"),
                        "family": model_family(eff_model),
                    })
                self.artifact(run, "revisions", revs)
            positions = artifacts["revisions"]

        if mode in VERIFIED_MODES and "verification" not in artifacts:
            self.phase(run, "verify", "Checking claim meaning, evidence origins and hard constraints.")
            claims = []
            seen = set()
            for opening in openings:
                for claim in opening["claims"]:
                    key = (claim["statement"].casefold(), claim["candidate"])
                    if key in seen:
                        continue
                    seen.add(key)
                    claims.append({**claim, "id": f"C{len(claims)+1}", "seat": opening["seat"],
                                   "model": opening["model"], "provider": opening["provider"]})
            verifier = spec["seats"][-1]
            assessments = []
            for index in range(0, len(claims), 5):
                result = await self.call(run, f"semantic-{index//5+1}", "verify", verifier,
                    {"claims": claims[index:index+5], "corpus": sources, "brief": brief})
                if result is None:
                    raise Pause("verification_incomplete", "Semantic verification did not complete.", "partial")
                assessments.extend(result["assessments"])
            verified = audit(run["sources"], candidates, spec["constraints"], claims, assessments, structured_evidence=spec.get("structured_evidence") or [])
            if mode == "deep":
                unresolved = [claim for claim in verified["claims"] if claim["material"] and claim["status"] != "supported"][:5]
                second = spec["seats"][0]
                if unresolved:
                    extra = await self.call(run, "semantic-deep", "verify", second, {
                        "claims": unresolved, "corpus": sources, "brief": brief,
                        "task": "Independently review unresolved claims. Use exact evidence and scope."
                    })
                    if extra:
                        # N01: Preserve immutable structured_evidence snapshot across deep mode second pass!
                        verified = audit(
                            run["sources"], candidates, spec["constraints"], claims,
                            [*assessments, *extra["assessments"]],
                            structured_evidence=spec.get("structured_evidence") or [],
                        )
                    verified["second_pass"] = {"resource": second, "status": "completed" if extra else "unavailable",
                                               "claims": [claim["id"] for claim in unresolved]}
                else:
                    verified["second_pass"] = {"status": "no_material_unresolved_claims"}
            verified["reviewer"] = {"resource": verifier, "method": "isolated model-assisted classification plus exact quote checks"}
            self.artifact(run, "verification", verified)

        if run["decision"] is None:
            self.phase(run, "synthesize", "Assembling the advisory decision dossier.")
            if mode in VERIFIED_MODES:
                decision = decide(artifacts["verification"], positions, research, run["version"], independence=artifacts.get("independence"))
                decision["peer_objections"] = artifacts["reviews"]
            else:
                counts = Counter(row["position"] for row in positions if row["position"] and row["position"] in candidates)
                selected, votes = counts.most_common(1)[0] if counts else (None, 0)
                if votes <= len(positions) / 2:
                    selected = None
                decision = {"verdict":"qualified" if selected else "blocked","selected":selected,
                            "recommendation": f"{selected} leads this baseline." if selected else "Baseline abstained.",
                            "alternatives": candidates, "dissent": [row for row in positions if row["position"] != selected],
                            "uncertainties": ["Baseline output has no Quorum evidence gate."],
                            "experiments": [], "version": run["version"], "approval_required": True}
            if "routing_trace" in artifacts:
                decision["routing_trace"] = {**artifacts["routing_trace"], "llm_calls_used": len(run["invocations"])}
            decision["digest"] = digest(decision)
            run["decision"] = decision
            run["verdict"] = decision["verdict"]
            self.artifact(run, "decision", decision)

        if (custody_policy == "required" or mode in VERIFIED_MODES) and run["irys"]["status"] != "synced":
            await self._sync_and_reconcile_irys(run, required_label=mode)
        if run["review"]:
            run.update(status="completed", phase="decision", error=None, persistence_only=False)
        elif run["decision"]["verdict"] == "blocked":
            run.update(status="blocked", phase="decision")
        else:
            run.update(status="awaiting_review", phase="decision")
        event(run, "decision", "Advisory dossier ready for human review.")
        self.store.save(run)

    async def _sync_and_reconcile_irys(self, run, required_label: str):
        """E-R5-01/E-R5-02/E-R5-10: Shared durable Blackboard sync + atomic outbox reconciliation."""
        self.phase(run, "irys", "Synchronizing the evidence dossier to Blackboard.")
        pending_ops = [op for op in self.store.list_outbox(run_id=run["id"], state="pending")]
        outbox_key = run["irys"].get("outbox_key") or digest({"run": run["id"], "dossier": run["decision"]["digest"]})
        run["irys"] = {"status": "pending", "outbox_key": outbox_key}
        self.store.save(run)
        try:
            async with asyncio.timeout(min(90, max(1, run["deadline"] - timestamp()))):
                receipt = await self.blackboard.sync(run)
                if run["parent_id"] and receipt.get("status") == "synced":
                    parent = self.store.get(run["parent_id"])
                    if parent:
                        receipt["parent_reconciliation"] = await self.blackboard.reconcile_revision(
                            parent, {**run, "irys": receipt})
                run["irys"] = receipt
        except Exception as error:
            err_code = getattr(error, "code", type(error).__name__)
            run["irys"].update(status="pending", error=err_code)
            for op in pending_ops:
                self.store.update_outbox(op["op_id"], "pending", err_code)
            self.store.save(run)
            raise Pause("irys_pending", "Dossier is saved locally. Blackboard acknowledgement is pending.", "partial") from None
        if run["irys"].get("status") != "synced":
            raise Pause("irys_pending", "Blackboard did not acknowledge the dossier.", "partial")
        # N08: Atomically commit run state AND outbox 'synced' acknowledgement in ONE SQLite transaction!
        if pending_ops:
            run_copy = {**run}
            if run_copy.get("review"):
                run_copy.update(status="completed", phase="decision", error=None, persistence_only=False)
            elif (run_copy.get("decision") or {}).get("verdict") == "blocked":
                run_copy.update(status="blocked", phase="decision", error=None)
            else:
                run_copy.update(status="awaiting_review", phase="decision", error=None)
            _, gen = self.store.get_with_generation(run["id"])
            for op in pending_ops:
                gen = self.store.ack_outbox_and_save_if_generation(run_copy, gen, op["op_id"], "synced", None)
            run.update(run_copy)
        event(run, "irys", f"Blackboard revision {run['irys'].get('revision')} acknowledged.")
