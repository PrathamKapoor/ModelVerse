"""Local Irys Blackboard MCP custody for frozen evidence and analytical records."""

from collections import Counter
from contextlib import asynccontextmanager
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json
from operator import eq, ge, le
import os
import re
import shutil
import tempfile

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .quorum import measurement_rows, passages_of


BUNDLE_VERSION = "1.1.0"
BUNDLE_DIGEST = "8bd50c53a63f22141cd403a0c6647cd9e77aaa955c0eece237b72047a7ee3bbd"
BUNDLE = Path(__file__).resolve().parents[1] / ".dissentra" / "upstream" / f"blackboard-{BUNDLE_VERSION}.mjs"
REQUIRED_TOOLS = {"bb_open", "bb_record", "bb_links", "bb_check", "bb_packet", "bb_export"}
COUNCIL_STAGES = ("openings", "reviews", "revisions")
CONTESTED = {"contradicted", "disputed"}
COMPARATORS = {"<=": le, ">=": ge, "==": eq}
LIMIT = 10 * 1024 * 1024
MAX_TOOL_REQUEST = 256 * 1024
MAX_TOOL_COLLECTION = 128


class BlackboardError(RuntimeError):
    """Sanitized, machine-readable Irys failure safe for an application checkpoint."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def board_id(run_id: str) -> str:
    return f"dissentra-{_digest(run_id)[:32]}"


def _save_immutable(path: Path, content: bytes) -> None:
    if path.exists():
        if path.read_bytes() != content:
            raise BlackboardError("immutable_conflict")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as pending:
        pending.write(content)
        pending.flush()
        os.fsync(pending.fileno())
    try:
        os.replace(pending.name, path)
    finally:
        Path(pending.name).unlink(missing_ok=True)


def _provenance_filename(board: str, source: dict) -> str:
    # The external source identifier or title can never select a filesystem path.
    identity = _digest(_json([source["id"], source["text"]]))
    return f"{board}/{identity}.txt"


def _phase_records(artifacts: dict, stage: str) -> list[dict]:
    phase = artifacts.get(stage)
    if isinstance(phase, dict):
        # Allow role-keyed checkpoints as well as a final ordered array.
        return [{"seat": seat, "artifact": artifact} for seat, artifact in sorted(phase.items())]
    return phase or []


def _constraint_text(constraint) -> str:
    if isinstance(constraint, dict):
        return " ".join(str(constraint[key]) for key in ("metric", "op", "value", "unit") if constraint.get(key) is not None)
    return str(constraint)


def _constraint_ids(constraints: list, metric: str | None) -> list[str]:
    return [
        f"constraint_{index}"
        for index, constraint in enumerate(constraints, 1)
        if isinstance(constraint, dict) and metric and constraint.get("metric", "").casefold() == metric.casefold()
    ]


def _record_link(record_id: str, kind: str) -> dict:
    return {"target_id": record_id, "kind": kind}


def _constraint_key(rule: dict) -> tuple:
    return rule["metric"].casefold(), rule["unit"].casefold(), rule["op"], Decimal(str(rule["value"]))


def _constraint_result_key(result: dict) -> tuple:
    return result["metric"].casefold(), result["unit"].casefold(), result["op"], Decimal(str(result["limit"]))


def _revision_conflicts(parent: dict, current: dict, candidate: str) -> list[tuple[dict, list[dict]]]:
    old_hashes = {_digest(source["text"]) for source in parent["sources"]}
    new_sources = [source for source in current["sources"] if _digest(source["text"]) not in old_hashes]
    if not new_sources:
        return []
    current_rules = {_constraint_key(rule) for rule in current["brief"]["constraints"]}
    parent_results = parent["artifacts"]["verification"]["constraints"]
    passed = {
        _constraint_result_key(item)
        for item in parent_results if item["candidate"] == candidate and item["status"] == "pass"
    }
    result = []
    for rule in parent["brief"]["constraints"]:
        key = _constraint_key(rule)
        if key not in passed or key not in current_rules:
            continue
        limit = Decimal(str(rule["value"]))
        conflicts = [
            entry for entry in measurement_rows(new_sources, candidate, rule)
            if not COMPARATORS[rule["op"]](Decimal(entry["value"]), limit)
        ]
        if conflicts:
            result.append((rule, conflicts))
    return result


async def _record_measurement_disputes(record, disputes: list[dict], corpus: list[dict], sources: dict) -> list[str]:
    if not disputes:
        return []
    passages = passages_of(corpus)
    kinds = {source["id"]: source.get("kind") for source in corpus}
    result = []
    for index, dispute in enumerate(disputes, 1):
        key = f"measurement-discrepancy:{index}"
        anchors = [key, "measurement-scope"]
        identity = {field: dispute[field] for field in ("candidate", "metric")}
        comparisons = []
        for collection, source_kind in (("primary", "primary"), ("reports", "report")):
            grouped = {}
            for row in dispute[collection]:
                source_id, location, quote = row["source"], row["locator"], row["quote"]
                if kinds.get(source_id) != source_kind or not quote or passages.get((source_id, location)) != quote:
                    raise BlackboardError("measurement_discrepancy_evidence_invalid")
                grouped.setdefault(source_id, []).append(row)
            if not grouped:
                raise BlackboardError("measurement_discrepancy_evidence_missing")
            for source_id, rows in grouped.items():
                filename, source_record = sources[source_id]
                retained = rows[:MAX_TOOL_COLLECTION]
                evidence = await record(
                    f"{key}:{source_kind}:{source_id}", type="observation", anchors=anchors,
                    content=_json({
                        **identity, "source_kind": source_kind, "measurements": retained,
                        "additional_passages": len(rows) - len(retained),
                    }),
                    provenance={"source_id": filename, "quote": retained[0]["quote"], "verification_status": "verified"},
                    links=[_record_link(source_record, "excerpt_of")],
                    evidence_refs=[f"{source_id}:{row['locator']}" for row in retained],
                )
                comparisons.append(_record_link(evidence, f"compares_{source_kind}"))
        result.append(await record(
            key, type="challenge", anchors=anchors, links=comparisons,
            content=_json({**identity, "status": dispute["status"], "reason": dispute["reason"]}),
        ))
    return result


class Blackboard:
    """One stdio subprocess per logical operation. MCP performs the actual writes."""

    def __init__(self, data_dir: Path):
        self.root = Path(data_dir).resolve() / "irys"
        self.storage = self.root / "boards"
        self.corpus = self.root / "corpus"
        self._writer = anyio.Lock()

    @asynccontextmanager
    async def _session(self):
        node = shutil.which("node")
        if not node or not BUNDLE.is_file():
            raise BlackboardError("blackboard_install_required")
        if sha256(BUNDLE.read_bytes()).hexdigest() != BUNDLE_DIGEST:
            raise BlackboardError("blackboard_bundle_mismatch")
        self.corpus.mkdir(parents=True, exist_ok=True)
        params = StdioServerParameters(
            command=node,
            args=["--max-old-space-size=192", str(BUNDLE)],
            env={
                "BLACKBOARD_STORAGE_DIR": str(self.storage),
                "BLACKBOARD_CORPUS_DIR": str(self.corpus),
            },
            cwd=str(self.root),
        )
        # Upstream stderr and exception messages may contain paths or source content.
        try:
            with open(os.devnull, "w", encoding="utf-8") as quiet, anyio.fail_after(45):
                async with stdio_client(params, errlog=quiet) as (receive, send):
                    async with ClientSession(receive, send, read_timeout_seconds=5) as session:
                        initialized = await session.initialize()
                        if initialized.server_info.version != BUNDLE_VERSION:
                            raise BlackboardError("blackboard_version_mismatch")
                        yield session, initialized
        except BlackboardError:
            raise
        except ExceptionGroup as exc:
            # anyio task groups wrap exceptions emitted by tool calls.
            matching, _ = exc.split(BlackboardError)
            if matching:
                leaf = matching
                while isinstance(leaf, ExceptionGroup):
                    leaf = leaf.exceptions[0]
                raise leaf from None
            raise BlackboardError("blackboard_transport_failed") from None
        except (TimeoutError, OSError):
            raise BlackboardError("blackboard_transport_failed") from None

    @staticmethod
    async def _call(session, name: str, **payload) -> dict:
        if len(_json(payload).encode("utf-8")) > MAX_TOOL_REQUEST:
            raise BlackboardError("blackboard_request_too_large")
        for value in payload.values():
            if isinstance(value, list) and len(value) > MAX_TOOL_COLLECTION:
                raise BlackboardError("blackboard_collection_too_large")
        result = await session.call_tool(name, payload)
        try:
            response = json.loads(result.content[0].text)
        except (AttributeError, IndexError, TypeError, ValueError):
            raise BlackboardError("blackboard_protocol_error") from None
        if not isinstance(response, dict):
            raise BlackboardError("blackboard_protocol_error")
        if result.is_error or response.get("ok") is not True:
            error = response.get("error")
            code = error.get("code", "") if isinstance(error, dict) else ""
            if not isinstance(code, str) or not re.fullmatch(r"[a-z0-9_]{1,64}", code):
                code = "blackboard_tool_failed"
            raise BlackboardError(code)
        return response

    async def inspect(self) -> dict:
        try:
            async with self._session() as (session, initialized):
                listed = (await session.list_tools()).tools
                names = {tool.name for tool in listed}
                if names != REQUIRED_TOOLS:
                    raise BlackboardError("blackboard_tool_schema_mismatch")
                await self._call(session, "bb_open", mode="list", tag="dissentra")
                return {
                    "status": "available",
                    "version": initialized.server_info.version,
                    "protocol": initialized.protocol_version,
                    "tools": sorted(names),
                    "schemas": {tool.name: tool.input_schema for tool in listed},
                }
        except BlackboardError as error:
            return {"status": "unavailable", "version": None, "tools": [], "error": error.code}

    async def sync(self, run: dict) -> dict:
        async with self._writer, self._session() as (session, _):
            return await self._sync(session, run)

    def _archive_packet(self, target_board: str, packet: dict) -> None:
        if not packet.get("immutable") or not re.fullmatch(r"[a-f0-9]{64}", packet["packet_id"]):
            raise BlackboardError("blackboard_packet_invalid")
        _save_immutable(
            self.root / "packets" / target_board / f"{packet['packet_id']}.json",
            _json(packet).encode("utf-8"),
        )

    async def _sync(self, session, run: dict) -> dict:
        current_board = board_id(run["id"])
        brief = run.get("brief") or {}
        constraints = brief.get("constraints") or run.get("constraints") or []
        await self._call(
            session, "bb_open", id=current_board, task=run["objective"],
            constraints=[_constraint_text(rule) for rule in constraints], tags=["dissentra", run["mode"]],
        )
        receipts = []

        async def record(key: str, **payload) -> str:
            event_key = f"dissentra:v1:{_digest(key)}"
            receipt = await self._call(session, "bb_record", blackboard_id=current_board, idempotency_key=event_key, **payload)
            receipts.append({
                "key": key,
                "event_id": receipt["event_id"],
                "record_id": receipt.get("record_id"),
                "revision": receipt["revision"],
                "replayed": receipt["deduped"],
            })
            return receipt["record_id"]

        sources = {}
        for source in run.get("sources", []):
            filename = _provenance_filename(current_board, source)
            raw = source["text"].encode("utf-8")
            _save_immutable(self.corpus / filename, raw)
            metadata = {
                key: source[key]
                for key in ("id", "title", "kind", "identifier", "origin", "origin_basis", "access", "version")
                if key in source
            }
            metadata["sha256"] = sha256(raw).hexdigest()
            for field in ("document_sha256", "pdf_page_starts", "extraction_note"):
                if source.get(field):
                    metadata[field] = source[field]
            first = ""
            if source.get("access", "full") == "full":
                first = next((line for line in source["text"].splitlines() if line.strip()), "")[:500]
            provenance = {"source_id": filename, "quote": first, "verification_status": "verified"} if first else {}
            source_id = await record(
                f"source:{source['id']}", type="observation", content=_json(metadata),
                anchors=[f"source:{source['id']}"], provenance=provenance,
            )
            sources[source["id"]] = (filename, source_id)

        artifacts = run.get("artifacts") or {}
        if artifacts.get("research"):
            await record("research", type="handoff", content=_json(artifacts["research"]), anchors=["mosaic"])
        openings = {}
        affected_by_review = {}
        revisions = []
        aliases = artifacts.get("review_aliases") or {}
        seats_by_alias = {alias.casefold(): seat for seat, alias in aliases.items()}
        # The caller publishes opening artifacts only once the barrier has passed.
        for stage in COUNCIL_STAGES:
            for index, artifact in enumerate(_phase_records(artifacts, stage), 1):
                seat = artifact.get("seat")
                targets = [seats_by_alias.get(target.casefold()) for target in artifact.get("targets", [])]
                links = []
                if stage == "reviews":
                    links.extend(_record_link(openings[target], "reviews") for target in targets if target in openings)
                    for evidence in artifact.get("counterevidence", []):
                        linked_source = sources.get(evidence.get("source"))
                        if linked_source:
                            links.append(_record_link(linked_source[1], "cites_counterevidence_from"))
                if stage == "revisions" and seat in openings:
                    links.append(_record_link(openings[seat], "revises"))
                    links.extend(_record_link(item, "responds_to") for item in affected_by_review.get(seat, []))
                artifact_id = await record(
                    f"{stage}:{index}", type="challenge" if stage == "reviews" else "handoff",
                    content=_json(artifact), anchors=["council", stage], links=links,
                )
                if stage == "openings" and seat:
                    openings[seat] = artifact_id
                if stage == "reviews":
                    for target in targets:
                        if target in openings:
                            affected_by_review.setdefault(target, []).append(artifact_id)
                if stage == "revisions":
                    revisions.append(artifact_id)
        if aliases:
            await record(
                "council-review-aliases", type="handoff", content=_json(aliases),
                anchors=["council", "anonymity-audit"],
                links=[_record_link(item, "names_opening") for item in openings.values()],
            )

        verification = artifacts.get("verification") or {}
        origin_records = {}
        for index, origin in enumerate(verification.get("origins", []), 1):
            source = sources.get(origin.get("source"))
            group = origin.get("group")
            origin_status = str(origin.get("status", "")).casefold()
            known = group and origin_status == "known"
            linked_group = group and (known or origin.get("shared"))
            first = origin_records.get(group) if linked_group else None
            linked = [_record_link(source[1], "describes")] if source else []
            if first:
                linked.append(_record_link(first, "shared_origin" if known else "duplicate_identity"))
            origin_id = await record(
                f"origin:{index}", type="observation", content=_json(origin),
                anchors=[f"origin:{group}"] if linked_group else ["origin:unknown"], links=linked,
            )
            if linked_group:
                origin_records.setdefault(group, origin_id)

        basis = []
        dissent = []
        decision = run.get("decision") or artifacts.get("decision")
        selected = decision.get("selected") if isinstance(decision, dict) else None
        for index, claim in enumerate(verification.get("claims", []), 1):
            claim_key = str(claim.get("id", index))
            status = str(claim.get("status", "unverified")).casefold()
            anchor = f"claim:{claim_key}"
            evidence_ids = []
            for link_index, link in enumerate(claim.get("links", []), 1):
                source_key = link.get("source") or link.get("source_id")
                source = sources.get(source_key)
                quote = link.get("quote")
                integrity = link.get("integrity")
                exact = integrity is True or str(integrity).casefold() in {"verified", "exact", "pass"}
                failed = integrity is False or str(integrity).casefold() in {"fail", "failed", "invalid", "mismatch"}
                semantic = str(link.get("semantic") or link.get("stance") or "unknown").casefold()
                contrary = semantic in {"contradiction", "contradicts", "contradictory", *CONTESTED}
                provenance = {}
                if source and isinstance(quote, str) and quote:
                    provenance = {
                        "source_id": source[0], "quote": quote,
                        "verification_status": "verified" if exact else "failed" if failed else "unknown",
                    }
                evidence_id = await record(
                    f"claim:{claim_key}:evidence:{link_index}", type="observation",
                    content=_json({"claim": claim_key, **link}),
                    anchors=[anchor], provenance=provenance,
                    links=[_record_link(source[1], "excerpt_of")] if source else [],
                    evidence_refs=[f"{source_key}:{link.get('locator')}"] if source_key and link.get("locator") else [],
                )
                link_kind = "contradictory_evidence" if contrary else "supporting_evidence" if semantic in {"supports", "supported", "support"} else "considered_evidence"
                evidence_ids.append(_record_link(evidence_id, link_kind))
            standing = "derived" if status == "supported" else "hypothesis"
            relevant_candidate = selected is not None and claim.get("candidate") in (None, selected)
            claim_id = await record(
                f"claim:{claim_key}", type="claim", content=_json({key: value for key, value in claim.items() if key != "links"}),
                anchors=[anchor], standing=standing, links=evidence_ids,
            )
            if status == "supported" and claim.get("material") and relevant_candidate:
                basis.append(claim_id)
            if status in CONTESTED:
                dissent.append(await record(
                    f"claim:{claim_key}:challenge", action="challenge", record_id=claim_id,
                    content=f"Quorum marked this claim {status}. See the linked evidence and its scope.",
                ))
        for index, result in enumerate(verification.get("constraints", []), 1):
            source = sources.get(result.get("source"))
            status = str(result.get("status", "")).casefold()
            measurement = next((row for row in result.get("evidence", []) if row.get("source") == result.get("source")), {})
            provenance = (
                {"source_id": source[0], "quote": measurement["quote"], "verification_status": "verified"}
                if source and measurement.get("quote") else {}
            )
            constraint_id = await record(
                f"constraint-result:{index}", type="observation", content=_json(result),
                anchors=["constraint"], constraint_ids=_constraint_ids(constraints, result.get("metric")),
                links=[_record_link(source[1], "assessed_against")] if source else [],
                provenance=provenance,
            )
            if selected is not None and result.get("candidate") == selected and status in {"met", "passed", "pass", "supported", "satisfied"}:
                basis.append(constraint_id)

        measurement_disputes = await _record_measurement_disputes(
            record, verification.get("measurement_disputes", []), run.get("sources", []), sources,
        )
        if decision:
            parent = run.get("parent_id")
            supported_decision = str(decision.get("verdict", "")).casefold() in {"qualified", "supported"} and bool(selected)
            decision_id = await record(
                "decision", type="decision" if supported_decision else "handoff", content=_json(decision),
                anchors=["dossier"], closure_basis=basis if supported_decision else [],
                links=[_record_link(item, "preserves_dissent") for item in dissent]
                + [_record_link(item, "deliberation") for item in revisions],
                evidence_refs=[f"blackboard:{board_id(parent)}"] if isinstance(parent, str) else [],
            )
            if measurement_disputes:
                await record(
                    "measurement-discrepancy-audit", type="handoff", anchors=["measurement-scope"],
                    content="Dossier measurement discrepancies and their source passages.",
                    links=[_record_link(decision_id, "qualifies_scope_of")]
                    + [_record_link(item, "preserves_measurement_discrepancy") for item in measurement_disputes],
                )
            for index, uncertainty in enumerate(decision.get("uncertainties", []), 1):
                if uncertainty:
                    await record(f"decision:question:{index}", type="question", content=_json(uncertainty), links=[_record_link(decision_id, "unresolved_in")])
            if run.get("review"):
                review = run["review"]
                await record(
                    f"human-review:{_digest(_json(review))}", type="handoff", content=_json(review),
                    anchors=["human-review"], links=[_record_link(decision_id, "reviews")],
                )

        request = {"blackboard_id": current_board}
        checked = await self._call(session, "bb_check", **request)
        links = await self._call(session, "bb_links", **request)
        packet = await self._call(session, "bb_packet", **request)
        snapshot = packet["snapshot"]
        if checked["revision"] != packet["revision"] or links["revision"] != packet["revision"]:
            raise BlackboardError("blackboard_revision_changed")
        self._archive_packet(current_board, packet)
        return {
            "status": "synced", "board_id": current_board, "revision": packet["revision"],
            "packet_id": packet["packet_id"], "record_count": len(snapshot["records"]),
            "last_event_id": snapshot["last_event_id"], "events": receipts,
            "measurement_discrepancies": len(measurement_disputes),
            "replayed": sum(receipt["replayed"] for receipt in receipts),
            "grounding": {
                "status": checked["grounding_status"],
                "record_counts": dict(Counter(item["grounding"] for item in checked["evidence"])),
                "distinct_corpus_files_verified": checked["distinct_verified_source_count"],
                "unmatched_constraint_ids": checked["unmatched_constraint_ids"],
            },
            "links": {
                "active_disputes": links["active_disputes"],
                "reopened_decisions": links["reopened_decisions"],
            },
        }

    async def snapshot(self, run_id: str) -> dict:
        async with self._session() as (session, _):
            return await self._call(session, "bb_packet", blackboard_id=board_id(run_id))

    async def challenge(self, run_id: str, record_id: str, content: str, evidence_refs: list[str]) -> dict:
        """Challenge a known board dependency without overwriting its historical packet."""
        async with self._writer, self._session() as (session, _):
            return await self._challenge(session, board_id(run_id), record_id, content, evidence_refs)

    async def _challenge(self, session, target_board: str, record_id: str, content: str, evidence_refs: list[str]) -> dict:
        identity = _digest(_json([record_id, content, evidence_refs]))
        result = await self._call(
            session, "bb_record", blackboard_id=target_board, action="challenge",
            idempotency_key=f"dissentra:v1:external-challenge:{identity}",
            record_id=record_id, content=content, evidence_refs=evidence_refs,
        )
        return {
            "board_id": result["blackboard_id"], "revision": result["revision"],
            "reopened_decisions": result["reopened_decisions"], "event_id": result["event_id"],
            "record_id": result["record_id"], "replayed": result["deduped"],
        }

    async def reconcile_revision(self, parent: dict, current: dict) -> dict:
        """Reopen a prior decision when a new in-scope primary result fails its hard limit."""
        previous_decision = parent.get("decision") or {}
        candidate = previous_decision.get("selected")
        if current.get("parent_id") != parent["id"]:
            return {"status": "no_change", "reason": "No matching parent decision."}
        if not candidate or parent.get("irys", {}).get("status") != "synced":
            return {"status": "no_change", "reason": "No prior acknowledged decision to reopen."}
        verification = current.get("artifacts", {}).get("verification") or {}
        if current.get("objective") != parent.get("objective") or candidate not in verification.get("candidates", []):
            return {"status": "no_change", "reason": "The prior decision's investigation scope changed."}
        conflicts = _revision_conflicts(parent, current, candidate)
        if not conflicts:
            return {"status": "no_change", "reason": "No new primary measurement fails the prior hard limits."}

        parent_board = board_id(parent["id"])
        child_board = board_id(current["id"])
        child_receipt = current.get("irys") or {}
        if child_receipt.get("status") != "synced" or child_receipt.get("board_id") != child_board:
            raise BlackboardError("child_blackboard_pending")
        source_hashes = {source["id"]: _digest(source["text"]) for source in current["sources"]}
        async with self._writer, self._session() as (session, _):
            packet = await self._call(session, "bb_packet", blackboard_id=parent_board)
            records = packet["snapshot"]["records"]
            decision_record = next((row for row in records if row["type"] == "decision"), None)
            if not decision_record:
                raise BlackboardError("parent_blackboard_decision_missing")
            closure_ids = set(decision_record["closure_basis"])
            observations = {
                row["id"]: json.loads(row["content"])
                for row in records if row["id"] in closure_ids and row["type"] == "observation"
            }
            challenge_receipts = []
            for rule, measurements in conflicts:
                target = next((
                    record_id for record_id, result in observations.items()
                    if result["candidate"] == candidate and _constraint_result_key(result) == _constraint_key(rule)
                ), None)
                if not target:
                    raise BlackboardError("parent_blackboard_closure_missing")
                refs = sorted(
                    f"blackboard:{child_board}:{entry['source']}:{entry['locator']}:{source_hashes[entry['source']]}"
                    for entry in measurements
                )
                observed = ", ".join(sorted({entry["value"] for entry in measurements}))
                reason = (
                    f"The revised dossier contains additional primary measurements for {candidate} {rule['metric']}: "
                    f"{observed} {rule['unit']}. They fail the prior {_constraint_text(rule)} requirement and need review."
                )
                acknowledged = await self._challenge(session, parent_board, target, reason, refs)
                challenge_receipts.append({**acknowledged, "metric": rule["metric"], "evidence_refs": refs})
            after = await self._call(session, "bb_packet", blackboard_id=parent_board)
            self._archive_packet(parent_board, after)
            reopened = sorted({item for receipt in challenge_receipts for item in receipt["reopened_decisions"]})
            return {
                "status": "reconciled", "parent_board_id": parent_board, "child_board_id": child_board,
                "revision": after["revision"], "packet_id": after["packet_id"],
                "challenges": challenge_receipts, "reopened_decisions": reopened,
            }

    async def export(self, run_id: str) -> dict:
        current_board = board_id(run_id)
        async with self._writer, self._session() as (session, _):
            result = await self._call(session, "bb_export", blackboard_id=current_board)
            export_root = (self.storage / current_board / "exports").resolve()
            def read(key: str) -> str:
                exported = Path(result[key]).resolve()
                if not exported.is_relative_to(export_root) or exported.stat().st_size > LIMIT:
                    raise BlackboardError("blackboard_export_invalid")
                return exported.read_text(encoding="utf-8")
            return {
                "status": "exported", "board_id": current_board, "revision": result["revision"],
                "sha256": result["sha256"], "html": read("html_path"),
                "receipt_json": json.loads(read("receipt_json_path")), "receipt_md": read("receipt_md_path"),
            }
