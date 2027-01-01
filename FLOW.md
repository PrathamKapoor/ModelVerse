# Runtime flow

A FastAPI ASGI process owns one durable run coordinator. SQLite stores frozen briefs, progress, immutable artifact digests, model invocation reservations, exact source locators, decisions and sync receipts. The same process serves the static workspace over loopback.

```mermaid
flowchart LR
    UI[Local workbench] --> API[FastAPI]
    API --> SQL[(SQLite checkpoints)]
    API --> RUN[Bounded run coordinator]
    RUN --> MOS[MOSAIC brief and corpus]
    MOS --> C[Isolated council openings]
    C --> R[Anonymous review and revision]
    R --> Q[Quorum evidence and constraint gate]
    Q --> D[Advisory decision dossier]
    D --> BB[Irys Blackboard MCP via stdio]
    BB --> PACK[Persisted events and immutable packets]
    D --> HUMAN[Version-specific human review]
    HUMAN --> BB
    RUN --> MODEL[Explicit model routes]
    UI --> CR[Opt-in Crossref metadata]
```

The runner journals each call before dispatch, stores immutable phase artifacts after validation and records unknown usage when a response cannot be accounted for. The opening barrier releases artifacts only when every configured seat has supplied a valid opening. A stable run-specific permutation masks reviewers' provider and seat identities. Quorum distinguishes exact quote existence, model-assisted semantic review, origin documentation and exact primary measurements. Verified verdicts preserve dissent and constraint exclusions.

If interruption happens during text inference, valid checkpoints survive. Resume is explicit and does not repeat validated calls. A provider call with no acknowledgement may have used quota and is visible as unknown. When SQLite has a pending Irys acknowledgement, resume repeats stable event identifiers and reconciles the saved dossier without additional text inference. The fixture fault injection tests this across process termination.

Claims, sources and user approvals are scoped to run version. Revision creates a linked immutable successor. Concrete source evidence remains inspectable via the local record and Blackboard receipt. App configuration and credentials stay outside records.

ModelVerse adds a read-only replay path, a controlled text-layer PDF parser with page locators, a fixed allowlist for plain-text acquisition, and separate local metered admission. The existing `dissentra` database and board namespaces remain compatible. Account/global credit reservations are stored alongside the run database, and individual dollar receipts remain separate. A backup includes the run store and Irys tree under one stopped-worker lease and restores to a new directory with an integrity manifest.
