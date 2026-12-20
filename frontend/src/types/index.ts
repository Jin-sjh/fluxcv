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
}

export interface PointCreate {
  project_id: string;
  line: string;
  tags?: string[];
  metric?: string | null;
  status?: CreatableStatus;
  actor?: Actor;
}

export interface MigrationResult {
  projects_created: number;
  points_created: number;
  skipped_experiences: number;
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

export interface StarExperience {
  situation: string;
  task: string;
  action: string;
  result: string;
  tags: string[];
}

export interface Experience {
  id: string;
  type: string;
  company: string;
  role: string;
  time: string;
  raw_input: string;
  description: string;
  star?: StarExperience | null;
  tags: string[];
}

export interface UserProfile {
  user_id: string;
  basic_info: BasicInfo;
  education: Education[];
  experiences: Experience[];
  honors: string[];
  skills: string[];
  job_intention: JobIntention;
  certificates: Certificate[];
  self_evaluation: string;
  default_scenario?: ScenarioKey | null;
  created_at?: string | null;
  updated_at?: string | null;
}

/** 保存档案时提交的载荷：只含 user_id 与可编辑的顶层字段，不含 experiences/created_at/updated_at */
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

export interface SelectedPoint {
  id: string;
  line: string;
  tags: string[];
  metric?: string | null;
  reason: string;
  matched_requirements: string[];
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
