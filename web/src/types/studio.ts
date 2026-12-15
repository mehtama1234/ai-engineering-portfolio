export type StudioRoute =
  | 'atlas'
  | 'course'
  | 'flow'
  | 'labs'
  | 'portfolio'
  | 'war-room'
  | 'proof';

export type RuntimeMode = 'live_python_backend' | 'static_browser';

export type StudioTheme = 'research-light' | 'research-dark';

export interface StudioViewProps {
  bundle: StudioBundle;
  runtimeMode: RuntimeMode;
  onNavigate: (route: StudioRoute, params?: Record<string, string>) => void;
  routeParams: Record<string, string>;
}

/* ---------- Command Center Receipts ---------- */

export interface CommandCenterSummary {
  receipts_total: number;
  receipts_verified: number;
  receipts_degraded: number;
  receipts_missing: number;
  layers_total: number;
  layers_healthy: number;
  all_verified: boolean;
  overall_status: string;
}

export interface CommandCenterLayer {
  id: string;
  name: string;
  order?: number;
  description?: string;
  receipts_total: number;
  receipts_verified: number;
  healthy: boolean;
  status?: string;
}

export interface CommandCenterReceipt {
  id: string;
  title: string;
  rel_path: string;
  layer: string;
  layer_name: string;
  scheme: string;
  page_href: string;
  exists: boolean;
  byte_size: number;
  file_sha256: string;
  digest_sha256: string;
  computed_sha256: string;
  merkle_root?: string | null;
  signature_verified: boolean;
  domain_passed: boolean;
  verified: boolean;
  status: string;
  headline_metric: string;
  checks_passed: number;
  checks_total: number;
  errors: string[];
}

export interface CommandCenterSnapshot {
  contract: string;
  payload: {
    contract: string;
    summary: CommandCenterSummary;
    layers: CommandCenterLayer[];
    receipts: CommandCenterReceipt[];
  };
  merkle_root: string;
  attestation: {
    algorithm: string;
    payload_sha256: string;
    merkle_root: string;
    leaf_count: number;
    receipt_count: number;
  };
  receipt_sha256: string;
}

/* ---------- Chapters (ch01..ch10) ---------- */

export interface ChapterBeat {
  label: string;
  heading: string;
  body: string;
}

export interface ChapterShortcutVsMechanism {
  shortcut_title: string;
  shortcut_body: string;
  mechanism_title: string;
  mechanism_body: string;
}

export interface ChapterWorkedExample {
  title: string;
  setup: string;
  calculation: string;
  takeaway: string;
}

export interface ChapterMentalModel {
  title: string;
  everyday_analogy: string;
  plain_rule: string;
}

export interface ChapterWhyRung {
  rung: number;
  limit_type: string;
  question: string;
  answer: string;
}

export interface ChapterData {
  chapter: number;
  slug: string;
  theme_id: string;
  title: string;
  profile: string;
  question: string;
  linked_packages: string[];
  beats: ChapterBeat[];
  shortcut_vs_mechanism: ChapterShortcutVsMechanism;
  worked_example: ChapterWorkedExample;
  counterevidence: string[];
  open_questions: string[];
  mental_model?: ChapterMentalModel;
  why_ladder?: ChapterWhyRung[];
  illustration_svg?: string;
}

/* ---------- Broken Debugging Labs (lab01..lab10) ---------- */

export interface DebuggingLab {
  lab_id: string;
  chapter: number;
  profile: string;
  title: string;
  incident: string;
  packages: string[];
  broken: Record<string, unknown>;
  solution: Record<string, unknown>;
  starter_code: string;
  solution_code: string;
  passing_criteria: string[];
}

/* ---------- 50 Packages & 9 Flagship Products ---------- */

export interface PackageBench {
  passed: boolean;
  elapsed_ms: number;
  headline: string;
  output_snippet: string;
}

export interface StudioPackage {
  id: string;
  chapter: number;
  theme_id: string;
  profile: string;
  slug: string;
  module: string;
  summary: string;
  owned_path: string;
  acceptance_cmd: string;
  bench: PackageBench;
}

export interface ProductScenario {
  id: string;
  title: string;
  description: string;
}

export interface FlagshipProduct {
  name: string;
  title: string;
  subtitle: string;
  domain: string;
  wrapped_packages: string[];
  package_count: number;
  scenarios: ProductScenario[];
}

export interface ProductsCatalog {
  product_count: number;
  total_wrapped_packages: number;
  products: FlagshipProduct[];
}

/* ---------- 6-Hop Control Plane & Chaos Game-Day ---------- */

export interface ControlPlaneHopMeta {
  hop: string;
  order: number;
  component: string;
  label: string;
  role: string;
  fault_key: string;
}

export interface TraceSpan {
  trace_id: string;
  span_id: string;
  parent_span_id: string | null;
  hop: string;
  component: string;
  status: string;
  start_ms: number;
  duration_ms: number;
  attributes: Record<string, unknown>;
}

export interface ControlPlaneTrace {
  trace_id: string;
  traceparent: string;
  status: string;
  http_status: number;
  answer: string;
  sanitized_prompt: string;
  upstream: string;
  failover_used: boolean;
  pii_redactions: number;
  citation_precision: number;
  grounded: boolean;
  schema_ok: boolean;
  rollback_recommended: boolean;
  slo_met: boolean;
  quota_exceeded: boolean;
  audit_hash: string;
  spans: TraceSpan[];
}

export interface GameDayScenario {
  id: string;
  title: string;
  fault_category: string;
  target_hop: string;
  passed: boolean;
  mttm_ms: number;
  blast_radius: string;
  mitigation: string;
  trace_id: string;
  http_status: number;
  audit_chain_valid: boolean;
  audit_head: string;
  spans: TraceSpan[];
  postmortem_summary: string;
}

export interface GameDayReport {
  schema_version: string;
  suite: string;
  scenarios_total: number;
  scenarios_passed: number;
  all_passed: boolean;
  avg_mttm_ms: number;
  scenarios: GameDayScenario[];
  receipt_sha256: string;
}

export interface ControlPlaneData {
  hops: ControlPlaneHopMeta[];
  default_trace: ControlPlaneTrace;
  gameday: GameDayReport;
  local_receipt: Record<string, unknown>;
}

/* ---------- 5 Multi-Agent DAGs ---------- */

export interface AgentDagNode {
  node_id: string;
  role: string;
  order: number;
  parents: string[];
  input_state: Record<string, unknown>;
  output_state: Record<string, unknown>;
  tokens: number;
  cost_usd: number;
  latency_ms: number;
  status: string;
  policy_decision: string;
  model_tier: string;
  prompt_guard: string;
  policy_mode: string;
  trace_id: string;
  forked: boolean;
  state_hash: string;
}

export interface AgentDagWorkflow {
  workflow_id: string;
  title: string;
  domain: string;
  tenant: string;
  description: string;
  default_config: Record<string, unknown>;
  default_fork: string;
  node_ids: string[];
  edges: Array<{ from: string; to: string }>;
  baseline: {
    nodes: AgentDagNode[];
    total_tokens: number;
    total_cost_usd: number;
    total_latency_ms: number;
    final_status: string;
    preserved_count: number;
    forked_count: number;
  };
}

/* ---------- 11 Systems Simulators ---------- */

export interface SimulatorBundleEntry {
  catalogs: Record<string, unknown>;
  default: Record<string, unknown>;
  receipt: Record<string, unknown>;
}

export interface SimulatorsBundle {
  roofline: SimulatorBundleEntry;
  cluster: SimulatorBundleEntry;
  posttrain: SimulatorBundleEntry;
  rag: SimulatorBundleEntry;
  voice: SimulatorBundleEntry;
  memory: SimulatorBundleEntry;
  finops: SimulatorBundleEntry;
  data_curation?: SimulatorBundleEntry;
  edge_quant?: SimulatorBundleEntry;
  ann_index?: SimulatorBundleEntry;
  arena: Record<string, unknown>;
}

/* ---------- War-Room & Staff Certification ---------- */

export interface WarRoomCandidatePatch {
  label: string;
  patch: Record<string, unknown>;
}

export interface WarRoomIncident {
  id: string;
  severity: string;
  title: string;
  affected_hop: string;
  component: string;
  alert_banner: string;
  symptom_metrics: Record<string, unknown>;
  correlated_trace: Record<string, unknown>;
  current_config: Record<string, unknown>;
  reference_patch: Record<string, unknown>;
  candidate_patches: WarRoomCandidatePatch[];
  root_cause_note: string;
}

export interface WarRoomData {
  incidents: WarRoomIncident[];
  receipt: Record<string, unknown>;
}

export interface CertChallengePreset {
  label: string;
  answer: Record<string, unknown>;
}

export interface CertPublicChallenge {
  id: string;
  domain_id: string;
  domain_label: string;
  title: string;
  difficulty: string;
  scenario: string;
  fixed_context: Record<string, unknown>;
  rubric_summary: string;
  initial_answer: Record<string, unknown>;
  presets: CertChallengePreset[];
}

export interface CertDomainInfo {
  id: string;
  label: string;
  description?: string;
}

export interface CertCheckMetadata {
  domain_id: string;
  required_keys: string[];
  rubric_summary: string;
  reference_answer_sha256: string;
}

export interface CertificationData {
  exam: {
    schema_version: string;
    suite: string;
    time_limit_sec: number;
    passing_score_pct: number;
    total_challenges: number;
    domains: CertDomainInfo[];
    challenges: CertPublicChallenge[];
  };
  receipt: Record<string, unknown>;
  check_metadata: Record<string, CertCheckMetadata>;
}

/* ---------- Career OS, Briefings, Compliance, Passport ---------- */

export interface CareerOsData {
  bootstrap: Record<string, unknown>;
  market_pulse: Record<string, unknown>;
}

export interface StudioBundle {
  schema_version: 'studio-bundle.v1';
  generated_at: string;
  command_center: CommandCenterSnapshot;
  chapters: ChapterData[];
  labs: DebuggingLab[];
  packages: StudioPackage[];
  products: ProductsCatalog;
  control_plane: ControlPlaneData;
  agent_dags: AgentDagWorkflow[];
  simulators: SimulatorsBundle;
  war_room: WarRoomData;
  certification: CertificationData;
  career_os: CareerOsData;
  briefings: Record<string, unknown>;
  compliance: Record<string, unknown>;
  passport: Record<string, unknown>;
}
