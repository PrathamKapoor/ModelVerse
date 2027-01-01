export type Verdict = "supported" | "qualified" | "blocked";
export type FindingStatus =
  | "supported"
  | "qualified"
  | "blocked"
  | "fail"
  | "pass"
  | "unknown"
  | "insufficient"
  | "disputed"
  | "contradicted"
  | "unverified"
  | "hypothesis"
  | "known"
  | "scope_unresolved";

export interface SceneManifestItem {
  id: "intake" | "independent" | "challenge" | "assemble" | "reopen";
  code: "A" | "B" | "C" | "D" | "E";
  title: string;
  shortLabel: string;
  meaning: string;
  durationSec: number;
  mp4: string;
  webm: string;
  poster: string;
  width: number;
  height: number;
  altDescription: string;
  caption: string;
  evidenceHref: string;
  evidenceLabel: string;
}

export interface Passage {
  locator: string;
  excerpt: string;
  hash: string;
}

export interface SourceRecord {
  id: string;
  title: string;
  kind: string;
  origin: string;
  originBasis: string;
  access: string;
  hash: string;
  passages: Passage[];
}

export interface OriginRecord {
  source: string;
  group?: string;
  status: string;
  shared?: boolean;
}

export interface EvidenceLink {
  source: string;
  locator: string;
  quote: string;
  integrity: string;
  semantic: string;
  reason: string;
}

export interface ClaimRecord {
  id: string;
  statement: string;
  status: string;
  known_roots: string[];
  links: EvidenceLink[];
}

export interface ConstraintEvidence {
  source: string;
  locator: string;
  quote: string;
  value: string;
}

export interface ConstraintRecord {
  candidate: string;
  metric: string;
  op: string;
  limit: number;
  unit: string;
  status: string;
  evidence: ConstraintEvidence[];
}

export interface MeasurementDispute {
  candidate: string;
  metric: string;
  status: string;
  reason: string;
  reports: ConstraintEvidence[];
  primary: ConstraintEvidence[];
}

export interface CouncilEntry {
  seat: string;
  role: string;
  provider: string;
  model: string;
  position: string | null;
  reason: string;
  alias: string;
  objection: string;
  targets: string[];
  counterevidence: Array<{ source: string; locator: string; quote?: string }>;
  revisionAction: string;
  revisionReason: string;
}

export interface EventEntry {
  seq: number;
  time: string;
  phase: string;
  message: string;
}

export interface IrysBinding {
  capture: string;
  dossierRevision: number;
  exportRevision: number;
  reopenedDecisions: string[];
}

export interface IrysInfo {
  status: string;
  boardId: string;
  revision: number;
  packetId: string;
  exportRevision: number;
  exportSha256: string;
  binding: IrysBinding | null;
  parentReconciliation: {
    parent_board_id?: string;
    revision?: number;
    reopened_decisions?: string[];
    packet_id?: string;
  } | null;
}

export interface ReviewInfo {
  decision: string;
  dossier_digest: string;
  reason: string;
  time: string;
  version: number;
}

export interface ReplayVersion {
  id: string;
  parentId: string | null;
  supersededBy: string | null;
  version: number;
  title: string;
  objective: string;
  status: string;
  verdict: Verdict;
  selected: string | null;
  recommendation: string;
  digest: string;
  dissent: Array<{ seat?: string; position?: string; reason: string }>;
  uncertainties: string[];
  review: ReviewInfo | null;
  research: {
    approaches: string[];
    coverage: string;
  };
  sources: SourceRecord[];
  origins: OriginRecord[];
  disputes: MeasurementDispute[];
  claims: ClaimRecord[];
  constraints: ConstraintRecord[];
  council: CouncilEntry[];
  irys: IrysInfo;
  events: EventEntry[];
}

export interface ReplayDataset {
  schemaVersion: string;
  label: string;
  readOnly: boolean;
  proof: {
    parentId: string;
    childId: string;
    selectedBefore: string;
    verdictAfter: string;
    approvalRevision: number;
    reopenedRevision: number;
    reopenedDecisions: string[];
    childRevision: number;
    rejectedApprovals: number[];
  };
  versions: ReplayVersion[];
  comparison: {
    limitations: string[];
    results: Array<{
      mode: string;
      selected: string | null;
      verdict: string;
      attempts: number;
      distinctModels: number;
    }>;
  };
  quorumSuite: {
    passed: number;
    total: number;
    holdoutPassed: number;
    holdoutTotal: number;
    hardConstraintViolations: number;
  };
}
