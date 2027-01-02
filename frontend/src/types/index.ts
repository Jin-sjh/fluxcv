/**
 * Core Types for fluxCV Frontend
 * Shared type definitions for the application
 */

export type ProviderId = 'auto' | 'openai' | 'moonshot' | 'deepseek' | 'ollama' | 'vllm' | 'custom';

export interface ModelConfig {
  hasApiKey: boolean;
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
  provider: ProviderId;
  requiresApiKey: boolean;
  llmAvailable: boolean;
}

export interface ModelConfigData {
  base_url: string;
  default_model: string;
  instructor_model: string;
  has_api_key: boolean;
  provider: ProviderId;
  requires_api_key: boolean;
  llm_available: boolean;
}

export interface ModelConfigRequest {
  default_model: string;
  instructor_model?: string;
  api_key?: string;
  base_url?: string;
  provider?: ProviderId;
}

export interface ModelConfigResponse {
  success: boolean;
  message?: string;
  config?: ModelConfigData;
}

export interface ClearApiKeyResponse {
  success: boolean;
  message?: string;
  config?: ModelConfigData;
}

export interface TestConnectionRequest {
  api_key?: string;
  base_url?: string;
  model?: string;
  provider?: ProviderId;
  instructor_model?: string;
}

export type TestConnectionRole = 'default' | 'instructor';

export interface TestConnectionResult {
  role: TestConnectionRole;
  model: string;
  success: boolean;
  response?: string | null;
  error?: string | null;
  error_type?: string | null;
  latency_ms: number;
}

export interface TestConnectionResponse {
  success: boolean;
  response?: string;
  error?: string;
  model_used?: string;
  error_type?: string;
  config?: { base_url: string; model: string };
  results?: TestConnectionResult[];
}

// ============================================
// 点库、简历快照与导出（对照 backend/app/models/point.py、resume_snapshot.py、resume_export.py）
// ============================================

export type ProjectType = 'internship' | 'work' | 'project' | 'campus' | 'research' | 'other';

export type PointStatus = 'draft' | 'suggested' | 'confirmed' | 'locked' | 'archived';

export type PointSource = 'ai' | 'human' | 'ai_edited_by_human';

export type Actor = 'human' | 'ai';

export type CreatableStatus = 'draft' | 'confirmed' | 'locked';

export interface Project {
  id: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  type: ProjectType;
  source_experience_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreate {
  name: string;
  organization?: string;
  role?: string;
  time?: string;
  type?: ProjectType;
}

export interface PointExpression {
  id: string;
  line: string;
  tags: string[];
  metric?: string | null;
  direction?: string | null;
  is_default: boolean;
  source: PointSource;
  created_at: string;
}

export interface ExperiencePoint {
  id: string;
  project_id: string;
  line: string;
  tags: string[];
  metric?: string | null;
  status: PointStatus;
  source: PointSource;
  version: number;
  updated_by: Actor;
  created_at: string;
  updated_at: string;
  archived_from?: PointStatus | null;
  expressions?: PointExpression[] | null;
}

export interface ExpressionAddRequest {
  line?: string | null;
  tags?: string[];
  metric?: string | null;
  direction?: string | null;
}

export interface ExpressionPatchRequest {
  is_default?: boolean;
  direction?: string | null;
}

export interface PointCreate {
  project_id: string;
  line: string;
  tags?: string[];
  metric?: string | null;
  status?: CreatableStatus;
  actor?: Actor;
}

export type ScenarioKey = 'internship' | 'campus_recruit' | 'social_recruit';

export type ResumeStatus = 'draft' | 'submitted' | 'archived';

export interface JDInput {
  company?: string;
  position?: string;
  text: string;
}

export interface SelectionItem {
  project_id: string;
  point_ids: string[];
  /** D10：每点的所选表达（只传非默认选择；未给的点读默认表达） */
  expressions?: Record<string, string>;
}

export interface ResumeCreateRequest {
  title?: string;
  scenario?: ScenarioKey;
  jd?: JDInput;
  selection: SelectionItem[];
}

export interface ResumeUpdateRequest {
  title?: string;
  scenario?: ScenarioKey;
  jd?: { company?: string; position?: string; text?: string };
}

export interface ResumeSubmitRequest {
  company?: string;
  position?: string;
  applied_at?: string;
  channel?: string;
}

export interface ScenarioTemplate {
  key: ScenarioKey;
  name: string;
  modules: Array<{ key: ModuleKey; title: string }>;
}

// ============================================
// 用户档案（对照 backend/app/models/base.py）
// ============================================

export interface BasicInfo {
  name: string;
  phone: string;
  email: string;
}

export interface Education {
  school: string;
  major: string;
  degree: string;
  time: string;
  gpa?: string | null;
  courses: string[];
  ranking: string;
}

export interface Certificate {
  name: string;
  detail: string;
}

export interface JobIntention {
  positions: string[];
  cities: string[];
}

export interface UserProfile {
  user_id: string;
  basic_info: BasicInfo;
  education: Education[];
  honors: string[];
  skills: string[];
  job_intention: JobIntention;
  certificates: Certificate[];
  self_evaluation: string;
  default_scenario?: ScenarioKey | null;
  created_at?: string | null;
  updated_at?: string | null;
}

/** 保存档案时提交的完整载荷：只含 user_id 与可编辑的顶层字段，不含 created_at/updated_at */
export interface UserProfileUpdate {
  user_id: string;
  basic_info: BasicInfo;
  education: Education[];
  honors: string[];
  skills: string[];
  job_intention: JobIntention;
  certificates: Certificate[];
  self_evaluation: string;
  default_scenario: ScenarioKey | null;
}

/** 档案部分更新载荷：只放实际需要写入的顶层字段，其余沿用档案当前值 */
export type ProfilePatch = Partial<Omit<UserProfileUpdate, "user_id">> & { user_id: string };

export interface SnapshotJD {
  company: string;
  position: string;
  text: string;
}

export interface AppliedRecord {
  company: string;
  position: string;
  applied_at: string;
  channel: string;
}

export type ModuleKey =
  | 'basic_info'
  | 'job_intention'
  | 'self_evaluation'
  | 'education'
  | 'internship_experience'
  | 'work_experience'
  | 'project_experience'
  | 'campus_experience'
  | 'research_experience'
  | 'other_experience'
  | 'skills'
  | 'certificates'
  | 'honors';

export interface ResumeModule {
  key: ModuleKey;
  title: string;
  content: unknown;
}

export interface ResumeSnapshot {
  id: string;
  title: string;
  status: ResumeStatus;
  scenario: ScenarioKey;
  jd: SnapshotJD;
  modules: ResumeModule[];
  markup?: string | null;
  applied_to?: AppliedRecord | null;
  created_at: string;
  updated_at: string;
}

export interface SummaryJD {
  company: string;
  position: string;
}

export interface ResumeSummary {
  id: string;
  title: string;
  status: ResumeStatus;
  scenario: ScenarioKey;
  jd: SummaryJD;
  applied_to?: AppliedRecord | null;
  created_at: string;
  updated_at: string;
}

export type ExportFormat = 'markup' | 'text';

export interface ResumeExport {
  resume_id: string;
  format: ExportFormat;
  content: string;
}

export interface ResumeSource {
  resume_id: string;
  content: string;
}

export interface LogoUploadResponse {
  url: string;
}

// ============================================
// 工作区 AI 增强（对照 backend/app/models/experience_structure.py、
// resume_selection.py、gap_fill.py、point.py）
// ============================================

export interface ExperienceDraftProject {
  name: string;
  organization: string;
  role: string;
  time: string;
  type: ProjectType;
}

export interface ExperienceDraftPoint {
  line: string;
  tags: string[];
  metric?: string | null;
}

export interface ExperienceStructureRequest {
  raw_input: string;
}

export interface ExperienceStructureResponse {
  project: ExperienceDraftProject;
  points: ExperienceDraftPoint[];
}

export interface ResumeSelectionRequest {
  jd_text: string;
  scenario?: ScenarioKey;
}

export interface SelectionRequirement {
  id: string;
  text: string;
}

export interface SelectedProject {
  id: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  type: ProjectType;
}

export interface SelectedAlternative {
  id: string;
  line: string;
  tags?: string[];
  metric?: string | null;
  direction?: string | null;
  is_default: boolean;
}

export interface SelectedPoint {
  id: string;
  line: string;
  tags: string[];
  metric?: string | null;
  reason: string;
  matched_requirements: string[];
  expression_id?: string | null;
  direction?: string | null;
  alternatives?: SelectedAlternative[];
}

export interface SelectedProjectEntry {
  project: SelectedProject;
  reason: string;
  points: SelectedPoint[];
}

export interface SelectionModule {
  key: string;
  title: string;
  projects: SelectedProjectEntry[];
}

export interface SelectionWarning {
  code: string;
  message: string;
}

export interface ResumeSelectionResponse {
  user_id: string;
  scenario: ScenarioKey;
  scenario_source: "request" | "default";
  jd_requirements: SelectionRequirement[];
  modules: SelectionModule[];
  uncovered_requirements: SelectionRequirement[];
  hints: string[];
  warnings: SelectionWarning[];
}

export interface GapTurn {
  question: string;
  answer: string;
}

export interface GapWarning {
  code: string;
  message: string;
}

export interface GapQuestionsRequest {
  requirement: string;
  project_id: string;
  jd_text?: string | null;
}

export interface GapQuestionsResponse {
  requirement: string;
  project_id: string;
  questions: string[];
}

export interface GapAnswerRequest extends GapQuestionsRequest {
  answer: string;
  history: GapTurn[];
}

export interface GapAnswerResponse {
  status: "proposed" | "need_more";
  points: ExperiencePoint[];
  follow_up?: string | null;
  warnings: GapWarning[];
}

export interface PointUpdate {
  project_id?: string;
  line?: string;
  tags?: string[];
  metric?: string | null;
  actor?: Actor;
  expected_version?: number;
}

export type StatusAction = "confirm" | "lock" | "unlock" | "archive" | "restore";

export interface StatusChange {
  action: StatusAction;
  actor?: Actor;
  expected_version?: number;
}

export interface ProjectUpdate {
  name?: string;
  organization?: string;
  role?: string;
  time?: string;
  type?: ProjectType;
}

export interface PointVersion {
  version: number;
  snapshot: ExperiencePoint;
  actor: Actor;
  action: string;
  at: string;
}

export interface PointRollback {
  version: number;
  actor?: Actor;
  expected_version?: number;
}

// ============================================
// 完整简历导入（对照 backend/app/models/resume_import.py）
// ============================================

export interface ImportTextExtraction {
  text: string;
  filename: string;
}

export interface ImportSourceRequest {
  text: string;
  title?: string | null;
  scenario?: ScenarioKey | null;
}

export interface ImportExtractRequest {
  text: string;
}

export type ImportProjectMatchKind = "new" | "possible_duplicate" | "existing";

export interface ImportProjectMatchCandidate {
  project_id: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  kind: ImportProjectMatchKind;
  reasons: string[];
}

export interface ImportProjectMatch {
  kind: ImportProjectMatchKind;
  candidates: ImportProjectMatchCandidate[];
}

export type ImportPointDuplicateKind = "none" | "possible_duplicate" | "existing";

export interface ImportPointDuplicate {
  kind: ImportPointDuplicateKind;
  existing_point_id?: string | null;
  existing_project_id?: string | null;
  existing_line?: string | null;
}

export interface ImportPointCandidate {
  client_key: string;
  line: string;
  tags: string[];
  metric?: string | null;
  duplicate: ImportPointDuplicate;
}

export interface ImportProjectCandidate {
  client_key: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  type: ProjectType;
  match: ImportProjectMatch;
  points: ImportPointCandidate[];
}

export interface SuggestedUpdateOld {
  line: string;
  tags: string[];
  metric?: string | null;
}

export interface SuggestedUpdateNew {
  line?: string | null;
  tags?: string[] | null;
  metric?: string | null;
  direction?: string | null;
}

export interface SuggestedUpdate {
  point_id: string;
  project_id: string;
  project_name: string;
  old: SuggestedUpdateOld;
  new: SuggestedUpdateNew;
  expected_version: number;
}

export interface ImportBasicInfoCandidate {
  name?: string | null;
  phone?: string | null;
  email?: string | null;
}

export interface ImportEducationCandidate {
  school?: string | null;
  major?: string | null;
  degree?: string | null;
  time?: string | null;
  gpa?: string | null;
  ranking?: string | null;
}

export interface ImportCertificateCandidate {
  name: string;
  detail?: string | null;
}

export interface ImportProfileCandidates {
  basic_info: ImportBasicInfoCandidate;
  education: ImportEducationCandidate[];
  skills: string[];
  honors: string[];
  certificates: ImportCertificateCandidate[];
  self_evaluation?: string | null;
}

export interface ImportExtraction {
  projects: ImportProjectCandidate[];
  suggested_updates: SuggestedUpdate[];
  profile_candidates?: ImportProfileCandidates | null;
}

export type SuggestionTaskStatus = "pending" | "running" | "succeeded" | "failed";

export type SuggestionFailureReason =
  | "not_configured"
  | "timeout"
  | "upstream_error"
  | "invalid_output"
  | "insufficient_credits";

export interface ImportSuggestionTaskCreated {
  task_id: string;
  status: "pending";
}

export interface ImportSuggestionTask {
  task_id: string;
  status: SuggestionTaskStatus;
  suggested_updates?: SuggestedUpdate[];
  reason?: SuggestionFailureReason;
}

export interface ImportCommitProjectInfo {
  name: string;
  organization?: string;
  role?: string;
  time?: string;
  type?: ProjectType;
}

export interface ImportCommitPointDecision {
  client_key: string;
  action: "skip" | "import";
  line: string;
  tags: string[];
  metric?: string | null;
}

export interface ImportProjectDecision {
  client_key: string;
  action: "skip" | "new" | "merge";
  existing_project_id?: string | null;
  project?: ImportCommitProjectInfo | null;
  points: ImportCommitPointDecision[];
}

export interface ImportUpdateDecision {
  point_id: string;
  expected_version: number;
  confirm: boolean;
  line?: string | null;
  tags?: string[] | null;
  metric?: string | null;
  direction?: string | null;
}

export interface ImportCommitRequest {
  resume_id: string;
  projects?: ImportProjectDecision[];
  updates?: ImportUpdateDecision[];
}

export interface ImportCreatedProject {
  client_key: string;
  project_id: string;
  reused_existing: boolean;
}

export interface ImportSkippedPoint {
  client_key?: string | null;
  project_id: string;
  line: string;
  reason: string;
}

export type ImportFailedReason =
  | "conflict"
  | "ineligible"
  | "not_found"
  | "invalid_input"
  | "write_failed";

export interface ImportFailedItem {
  client_key?: string | null;
  point_id?: string | null;
  reason: ImportFailedReason;
  message: string;
}

export interface ImportCommitResult {
  resume_id: string;
  created_projects: ImportCreatedProject[];
  created_points: ExperiencePoint[];
  skipped_points: ImportSkippedPoint[];
  updated_points: ExperiencePoint[];
  failed_items: ImportFailedItem[];
}

// ============================================
// 运维面账号治理（对照 backend/app/routes/admin_accounts.py）
// ============================================

export type AdminAccountStatus = "active" | "disabled";

export interface AdminAccount {
  user_id: string;
  username: string;
  status: AdminAccountStatus;
  is_demo: boolean;
  created_at: string;
  disabled_at: string | null;
  disabled_reason: string | null;
  active_session_count: number;
}

export type AdminAccountEventAction =
  | "disable"
  | "enable"
  | "revoke_sessions"
  | "delete";

export interface AdminAccountEvent {
  id: number;
  user_id: string;
  username: string;
  action: AdminAccountEventAction;
  reason: string | null;
  created_at: string;
}

export interface AdminAccountListResponse {
  accounts: AdminAccount[];
  total: number;
}

export interface AdminAccountEventListResponse {
  events: AdminAccountEvent[];
  count: number;
}

export interface AdminAccountActionResponse {
  success: boolean;
  changed: boolean;
  account: AdminAccount | null;
}

// ============================================
// 积分（对照 backend/app/routes/credits.py、admin_credits.py）
// ============================================

export interface CreditBalanceResponse {
  balance: number | null;
  exempt: boolean;
}

export interface AdminCreditAccount {
  user_id: string;
  username: string;
  status: AdminAccountStatus;
  is_demo: boolean;
  exempt: boolean;
  balance: number | null;
  created_at: string;
}

export interface AdminCreditListResponse {
  accounts: AdminCreditAccount[];
  total: number;
}

export type CreditTransactionAction = "signup" | "usage" | "admin_adjust";

export interface AdminCreditTransaction {
  id: number;
  user_id: string;
  action: CreditTransactionAction;
  delta: number;
  balance_after: number;
  reason: string | null;
  purpose: string | null;
  model: string | null;
  total_tokens: number | null;
  usage_event_id: number | null;
  created_at: string;
}

export interface AdminCreditTransactionListResponse {
  transactions: AdminCreditTransaction[];
  count: number;
}

export interface AdminCreditAdjustRequest {
  user_id: string;
  delta: number;
  reason: string;
}

export interface AdminCreditAdjustResponse {
  success: boolean;
  balance: number;
  transaction: AdminCreditTransaction;
}
