# Threat model and operating boundaries

Dissentra serves a single local operator on loopback. A process-level lease ensures one worker owns the same execution database. Explicitly exposing the server to other machines would require application authentication, HTTPS and a separate deployment review.

| Boundary | Control | Evidence or limitation |
|---|---|---|
| Local browser to API | Host validation, same-origin writes, JSON body admission, size caps and no cross-origin allowance | API tests and browser smoke. Local applications on the same machine are within the trust boundary. |
| Corpus to models | Model system instructions are separate from serialized data. Roles have no model tools or arbitrary execution. Per-run consent is required. | Opening input isolation tests. Untrusted language can still influence model conclusions, so outputs must pass structured validation and evidence gates. |
| Bibliographic requests | Fixed Crossref HTTPS host, bounded query and download, no redirects, metadata only | Live discovery evidence. Arbitrary URL fetch is outside V1. |
| Provider credentials | Dedicated provider routes, numbered-key precedence, redacted errors and recognized-key guards before persistence and model dispatch | Presence-only preflight and cost-policy tests. Credentials live in environment or ignored .env files. |
| Spending | Explicit route policy, no automatic provider substitution, request/token/time reservation and separate known or unknown receipt metadata | Budget, cancellation and recoverable external-call tests. Provider receipt after interruption may be unavailable. |
| SQLite and Irys | Immutable digest-bearing checkpoints, per-run custody, bounded MCP inputs and deterministic event application | Real abrupt termination and restart receipts. The bundled upstream interface remains isolated in a dedicated Node subprocess. |
| Rendered reports | DOM text APIs, a restrictive CSP and escaped downloaded HTML and Markdown | Adversarial text upload and export tests. Review full source contents before sharing selected dossier exports. |
| Human authorization | Version-bound local advisory review and stale-version rejection | Approval/revision tests. No downstream execution or publishing actions. |

Source reliability and lineage reflect evidence supplied in the corpus. A source label alone provides no assurance of authenticity. The corpus, Run DB, and Irys data are stored locally without encryption at rest. The upstream Zod advisory is tracked in THIRD_PARTY.md. Treat the service as an advisory tool and keep the state directory private.

The OSV query matched zero listed advisories across 34 pinned PyPI packages on 1 January 2027. The direct npm development dependencies had zero audit findings. The optional isolated OmniRoute tree had one high-severity dependency finding and eight low-severity findings. These inventories describe known advisory matches at the verification time. [Python audit evidence](evidence/python-audit.json), [Dissentra npm audit](evidence/npm-audit.json), [OmniRoute audit summary](evidence/omni-audit-summary.json)

## ModelVerse changes

- The ingestion endpoint isolates the text-layer PDF parser in a short-lived subprocess with bounded input, page count, execution time and output. It clears provider configuration from the parser environment. Linux additionally imposes process resource limits. Windows relies on subprocess timeout and input/output caps.
- Opt-in URL intake accepts two exact HTTPS RFC URLs, uses TLS validation, and disables redirects and environment proxy inheritance. Crossref remains metadata discovery. Public replay is a standalone static artifact without credential intake or model calls.
- The metered guard reserves credits transactionally by local UTC day, account, global ceiling and run. Provider-reported USD is a separate receipt. When credit settlement cannot be verified, the reservation stays held. Ambiguous retries require the operator to explicitly authorize another attempt under the remaining cap.
- The supported live profile remains single-operator and loopback. Treat backups as sensitive state. Restoration verifies snapshot hashes and uses a new directory.
- The current upstream Zod and optional gateway advisories are retained and documented. The public replay excludes both runtimes. [Third-party notices](THIRD_PARTY.md)
