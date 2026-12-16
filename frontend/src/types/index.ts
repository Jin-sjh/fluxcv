/**
 * Core Types for fluxCV Frontend
 * Shared type definitions for the application
 */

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
  gpa?: string;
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
  type: 'internship' | 'project' | 'work' | 'campus' | 'research' | 'other';
  company: string;
  role: string;
  time: string;
  raw_input: string;
  description: string;
  star?: StarExperience;
  tags: string[];
}

export interface UserProfile {
  user_id: string;
  basic_info: BasicInfo;
  education: Education[];
  experiences: Experience[];
  honors: string[];
  skills: string[];
  created_at?: string;
  updated_at?: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface ChatRequest {
  messages: ChatMessage[];
  job_type?: string;
  user_id?: string;
  stream?: boolean;
}

export interface ChatResponse {
  message: ChatMessage;
  star_extracted?: StarExperience;
  should_extract: boolean;
}

export interface JDAnalysisResult {
  keywords: string[];
  hard_skills: string[];
  soft_skills: string[];
  core_responsibilities: string[];
}

export interface SkillMatchDetail {
  keyword: string;
  similarity: number;
  matched: boolean;
  match_type?: string;
  best_match?: string;
}

export interface ExtractedSkill {
  skill: string;
  source: string;
  proficiency: string;
  evidence: string;
}

export interface SkillExtractionResult {
  extracted_skills: ExtractedSkill[];
  skill_categories: Record<string, string[]>;
}

export interface MatchSummary {
  overall_score: number;
  skill_match_score: number;
  experience_match_score: number;
  potential_score: number;
  match_level: string;
}

export interface DetailedMatch {
  category: string;
  jd_requirement: string;
  user_evidence: string;
  match_score: number;
  match_type: string;
  notes: string;
}

export interface Strength {
  point: string;
  evidence: string;
  relevance: string;
}

export interface Gap {
  gap: string;
  importance: string;
  reason: string;
  suggestion: string;
  effort: string;
}

export interface OptimizationPriority {
  priority: number;
  action: string;
  target_section: string;
  expected_improvement: string;
}

export interface JDComparisonResult {
  match_summary: MatchSummary;
  detailed_matches: DetailedMatch[];
  strengths: Strength[];
  gaps: Gap[];
  optimization_priorities: OptimizationPriority[];
}

export interface JDAnalysisResponse {
  analysis: JDAnalysisResult;
  matched_skills: string[];
  gaps: string[];
  score: number;
  keyword_score: number;
  semantic_score: number;
  match_details: SkillMatchDetail[];
  detailed_tasks: OptimizationTask[];
  llm_match_result?: JDComparisonResult;
  extracted_skills?: SkillExtractionResult;
}

export interface ResumeExperience {
  type?: string;
  company: string;
  role: string;
  time: string;
  description?: string;
  bullets: string[];
  tags?: string[];
}

export interface ResumeBasicInfo {
  name: string;
  phone: string;
  email: string;
}

export interface ResumeContent {
  basic_info?: ResumeBasicInfo;
  education: Education[];
  experiences: ResumeExperience[];
  honors: string[];
  skills: string[];
  match_score: number;
  highlights: string[];
  generated_at: string;
}

export interface ResumeGenerateRequest {
  user_id: string;
  jd_text: string;
  template?: string;
}

export interface ResumeGenerateResponse {
  resume: ResumeContent;
  suggestions: string[];
}

export interface ModelConfig {
  hasApiKey: boolean;
  baseUrl: string;
  defaultModel: string;
  instructorModel: string;
}

export interface ModelConfigData {
  base_url: string;
  default_model: string;
  instructor_model: string;
  has_api_key: boolean;
}

export interface ModelConfigRequest {
  default_model: string;
  instructor_model?: string;
  api_key?: string;
  base_url?: string;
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
}

export interface TestConnectionResponse {
  success: boolean;
  response?: string;
  error?: string;
  model_used?: string;
  error_type?: string;
  config?: { base_url: string; model: string };
}

export interface GapFillRequest {
  user_id: string;
  gap_skill: string;
  user_input: string;
}

export interface GapFillResponse {
  success: boolean;
  message: string;
  extracted_experience?: StarExperience;
}

export interface OptimizationRequest {
  original_text: string;
  context: string;
  target_keywords: string[];
}

export interface OptimizationResponse {
  improved_version: string;
  reason: string;
  added_keywords: string[];
}

export interface FollowUpQuestion {
  question: string;
  purpose: string;
  hint: string;
}

export interface EvaluationSummary {
  content_completeness: Record<string, unknown>;
  jd_match: Record<string, unknown>;
  quantification: Record<string, unknown>;
  expression_quality: Record<string, unknown>;
  differentiation: Record<string, unknown>;
}

export interface JDCustomizationGap {
  jd_requirement: string;
  current_status: string;
  gap_level: string;
  task_id: string;
}

export interface OptimizationTask {
  id: string;
  category: string;
  priority: string;
  issue: string;
  suggestion: string;
  target_section?: string;
  jd_reference?: string;
  keywords: string[];
  example?: string;
  follow_up_questions: FollowUpQuestion[];
  status: string;
  user_input?: string;
  ai_response?: string;
  completed_at?: string;
}

export interface StarContent {
  situation: string;
  task: string;
  action: string;
  result: string;
  optimized_text: string;
}

export interface OptimizedContent {
  task_id: string;
  target_section: string;
  user_input: string;
  optimized_text: string;
  star_content?: StarContent;
  status: string;
}

export interface ChatSession {
  session_id: string;
  user_id: string;
  task_id: string;
  messages: ChatMessage[];
  collected_info: Record<string, unknown>;
  star_content?: StarContent;
  is_complete: boolean;
  created_at: string;
}

export interface OptimizationSession {
  session_id: string;
  user_id: string;
  jd_text: string;
  tasks: OptimizationTask[];
  optimized_contents: OptimizedContent[];
  chat_sessions: Record<string, ChatSession>;
  completed_tasks: string[];
  skipped_tasks: string[];
  evaluation_summary?: EvaluationSummary;
  created_at: string;
  updated_at: string;
}

export interface OptimizationStartRequest {
  user_id: string;
  jd_text: string;
  current_resume?: Record<string, unknown>;
}

export interface OptimizationStartResponse {
  success: boolean;
  session_id: string;
  evaluation_summary?: EvaluationSummary;
  tasks: OptimizationTask[];
  jd_customization_gaps: JDCustomizationGap[];
  message: string;
}

export interface OptimizationChatRequest {
  session_id: string;
  task_id: string;
  user_message: string;
}

export interface OptimizationChatResponse {
  success: boolean;
  response_type: string;
  message: string;
  collected_info: Record<string, unknown>;
  star_content?: StarContent;
  is_complete: boolean;
}

export interface GenerateResumeRequest {
  session_id: string;
}

export interface GenerateResumeResponse {
  success: boolean;
  optimized_resume?: Record<string, unknown>;
  optimization_summary?: {
    key_improvements: string[];
    jd_keywords_added: string[];
    quantified_achievements: number;
  };
  message: string;
}

export interface HealthCheckResponse {
  status: string;
  timestamp: string;
  services: Record<string, string>;
}

export interface ErrorResponse {
  status: 'error';
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface SuccessResponse<T = unknown> {
  status: 'success';
  message: string;
  data?: T;
}

export interface ApiResult<T> {
  success: boolean;
  data?: T;
  error?: string;
}

// ============================================
// 新增：简历评价与优化任务相关类型
// ============================================

/**
 * 简历评价维度得分
 */
export interface ResumeEvaluationDimensions {
  jd_match: number;              // JD匹配度 (0-100)
  content_quality: number;       // 内容质量 (0-100)
  skill_coverage: number;        // 技能覆盖度 (0-100)
  format_score: number;          // 格式规范 (0-100)
  experience_depth: number;      // 经历深度 (0-100)
}

/**
 * 简历评价结果
 */
export interface ResumeEvaluation {
  overall_score: number;                    // 综合评分 (0-100)
  dimensions: ResumeEvaluationDimensions;   // 各维度得分
  summary: string;                          // 评价总结
  tasks: OptimizationTask[];                // 优化任务列表
  evaluated_at: string;                     // 评价时间
}

/**
 * 优化任务状态
 */
export type OptimizationTaskStatus = 'pending' | 'in_progress' | 'completed' | 'skipped';

/**
 * 优化任务类别
 */
export type OptimizationTaskCategory = 
  | 'experience'      // 经历描述
  | 'skills'          // 技能展示
  | 'education'       // 教育背景
  | 'format'          // 格式规范
  | 'keywords'        // 关键词匹配
  | 'quantification'  // 数据量化
  | 'star_method'     // STAR法则
  | 'jd_alignment';   // JD对齐

/**
 * 优化任务优先级
 */
export type OptimizationTaskPriority = 'high' | 'medium' | 'low';

/**
 * 对话消息（扩展版）
 */
export interface ChatMessageExtended {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  task_id?: string;                        // 关联的任务ID
  is_task_transition?: boolean;            // 是否是任务切换消息
}

/**
 * 优化会话
 */
export interface ResumeOptimizationSession {
  session_id: string;
  user_id: string;
  resume_version: string;                  // 简历版本标识
  jd_text: string;                         // 原始JD文本
  evaluation: ResumeEvaluation;            // 评价结果
  tasks: OptimizationTask[];               // 所有优化任务
  current_task_index: number;              // 当前进行到的任务索引
  messages: ChatMessageExtended[];         // 对话记录
  summary?: string;                        // 对话总结
  optimization_plan?: string;              // 生成的优化方案
  is_completed: boolean;                   // 是否全部完成
  created_at: string;
  updated_at: string;
}

/**
 * 简历评价请求
 */
export interface ResumeEvaluateRequest {
  user_id: string;
  jd_text: string;
  resume_content: ResumeContent;
}

/**
 * 简历评价响应
 */
export interface ResumeEvaluateResponse {
  success: boolean;
  evaluation: ResumeEvaluation;
  error?: string;
}

/**
 * 创建优化会话请求
 */
export interface CreateOptimizationSessionRequest {
  user_id: string;
  jd_text: string;
  resume_content: ResumeContent;
  evaluation: ResumeEvaluation;
}

/**
 * 创建优化会话响应
 */
export interface CreateOptimizationSessionResponse {
  success: boolean;
  session: ResumeOptimizationSession;
  error?: string;
}

/**
 * 发送优化对话消息请求
 */
export interface SendOptimizationMessageRequest {
  session_id: string;
  user_message: string;
  current_task_id?: string;
}

/**
 * 发送优化对话消息响应
 */
export interface SendOptimizationMessageResponse {
  success: boolean;
  message: ChatMessageExtended;
  updated_task?: OptimizationTask;
  next_task?: OptimizationTask;
  is_all_completed: boolean;
  error?: string;
}

/**
 * 完成优化会话请求
 */
export interface CompleteOptimizationSessionRequest {
  session_id: string;
  user_confirm: boolean;                   // 用户确认无补充
}

/**
 * 完成优化会话响应
 */
export interface CompleteOptimizationSessionResponse {
  success: boolean;
  summary: string;                         // 对话总结
  optimization_plan: string;               // 优化方案
  optimized_resume?: ResumeContent;        // 优化后的简历
  improvements: string[];                  // 关键改进点
  error?: string;
}

export type OptimizationSuggestion = OptimizationTask;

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
