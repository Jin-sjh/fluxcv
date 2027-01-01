"""
Resume Import models and constants.
"""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.base import ScenarioKey
from app.models.point import ExperiencePoint, ProjectType

# --- constants (design D7) -------------------------------------------------

IMPORT_FILE_MAX_BYTES = 5 * 1024 * 1024
IMPORT_EXTRACT_MAX_CHARS = 30000
IMPORT_PROJECTS_MAX = 20
IMPORT_POINTS_PER_PROJECT_MAX = 20
IMPORT_LINE_MAX_CHARS = 2000
IMPORT_TAGS_MAX = 5
IMPORT_TAG_MAX_CHARS = 20
IMPORT_METRIC_MAX_CHARS = 100
IMPORT_TITLE_MAX_CHARS = 100
IMPORT_SOURCE_MAX_CHARS = 100000

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx"}
DOCX_MAX_ENTRIES = 2000
DOCX_MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024


# --- response models (task 1.1) -------------------------------------------


class ImportTextExtraction(BaseModel):
    """Response for POST /api/import/{user_id}/extract"""

    text: str = Field(..., description="提取出的纯文本")
    filename: str = Field(..., description="文件名（仅 basename）")


# --- request models (task 1.2) ----------------------------------------------


class ImportSourceRequest(BaseModel):
    """Request for POST /api/import/{user_id}/source"""

    model_config = {"extra": "forbid"}

    text: str = Field(..., min_length=1, max_length=IMPORT_SOURCE_MAX_CHARS, description="简历原文")
    title: Optional[str] = Field(None, max_length=IMPORT_TITLE_MAX_CHARS, description="快照标题")
    scenario: Optional[ScenarioKey] = Field(None, description="场景")

    @field_validator("text")
    @classmethod
    def _text_not_whitespace(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("简历内容不能为空")
        return v


# --- request models (task 2.2) ----------------------------------------------


class ImportExtractRequest(BaseModel):
    """Request for POST /api/import/{user_id}/extract-experience"""

    model_config = {"extra": "forbid"}

    text: str = Field(..., min_length=1, description="简历原文")

    @field_validator("text")
    @classmethod
    def _text_not_whitespace(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("简历内容不能为空")
        return v


# --- LLM lenient container (task 2.2) ---------------------------------------


class LLMResumeImport(BaseModel):
    """Lenient top-level container; bad items are dropped during cleaning."""

    projects: List[Any] = Field(default_factory=list)
    profile: Any = Field(default_factory=dict)

    @field_validator("projects", mode="before")
    @classmethod
    def _null_is_empty(cls, value):
        return [] if value is None else value


class LLMResumeImportSuggestions(BaseModel):
    """Lenient container for the background suggested-updates call."""

    suggested_updates: List[Any] = Field(default_factory=list)

    @field_validator("suggested_updates", mode="before")
    @classmethod
    def _null_is_empty(cls, value):
        return [] if value is None else value


# --- profile candidate response models --------------------------------------


class ImportBasicInfoCandidate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None


class ImportEducationCandidate(BaseModel):
    school: Optional[str] = None
    major: Optional[str] = None
    degree: Optional[str] = None
    time: Optional[str] = None
    gpa: Optional[str] = None
    ranking: Optional[str] = None


class ImportCertificateCandidate(BaseModel):
    name: str
    detail: Optional[str] = None


class ImportProfileCandidates(BaseModel):
    basic_info: ImportBasicInfoCandidate = Field(default_factory=ImportBasicInfoCandidate)
    education: List[ImportEducationCandidate] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    honors: List[str] = Field(default_factory=list)
    certificates: List[ImportCertificateCandidate] = Field(default_factory=list)
    self_evaluation: Optional[str] = None


# --- response models (task 2.2) ---------------------------------------------


class ImportProjectMatchCandidate(BaseModel):
    project_id: str
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    kind: str
    reasons: List[str] = Field(default_factory=list)


class ImportProjectMatch(BaseModel):
    kind: Literal["new", "possible_duplicate", "existing"]
    candidates: List[ImportProjectMatchCandidate] = Field(default_factory=list)


class ImportPointDuplicate(BaseModel):
    kind: Literal["none", "possible_duplicate", "existing"]
    existing_point_id: Optional[str] = None
    existing_project_id: Optional[str] = None
    existing_line: Optional[str] = None


class ImportPointCandidate(BaseModel):
    client_key: str
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None
    duplicate: ImportPointDuplicate


class ImportProjectCandidate(BaseModel):
    client_key: str
    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType = "other"
    match: ImportProjectMatch
    points: List[ImportPointCandidate] = Field(default_factory=list)


class SuggestedUpdateOld(BaseModel):
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None


class SuggestedUpdateNew(BaseModel):
    line: Optional[str] = None
    tags: Optional[List[str]] = None
    metric: Optional[str] = None
    direction: Optional[str] = None


class SuggestedUpdate(BaseModel):
    point_id: str
    project_id: str
    project_name: str
    old: SuggestedUpdateOld
    new: SuggestedUpdateNew
    expected_version: int


class ImportExtraction(BaseModel):
    """Response for POST /api/import/{user_id}/extract-experience"""

    projects: List[ImportProjectCandidate] = Field(default_factory=list)
    suggested_updates: List[SuggestedUpdate] = Field(default_factory=list)
    profile_candidates: Optional[ImportProfileCandidates] = None


SuggestionFailureReason = Literal[
    "not_configured",
    "timeout",
    "upstream_error",
    "invalid_output",
    "insufficient_credits",
]


class SuggestionTaskCreated(BaseModel):
    """Response for POST /api/import/{user_id}/suggestion-tasks"""

    task_id: str
    status: Literal["pending"] = "pending"


class SuggestionTaskResponse(BaseModel):
    """Response for GET /api/import/{user_id}/suggestion-tasks/{task_id}"""

    task_id: str
    status: Literal["pending", "running", "succeeded", "failed"]
    suggested_updates: Optional[List[SuggestedUpdate]] = None
    reason: Optional[SuggestionFailureReason] = None


# --- commit request models (task 2.4) ----------------------------------------


class ImportCommitProjectInfo(BaseModel):
    """Project fields for a 'new' decision."""

    model_config = {"extra": "forbid"}

    name: str
    organization: str = ""
    role: str = ""
    time: str = ""
    type: ProjectType = "other"


class ImportCommitPointDecision(BaseModel):
    """A single point decision inside a project decision."""

    model_config = {"extra": "forbid"}

    client_key: str
    action: Literal["skip", "import"]
    line: str
    tags: List[str] = Field(default_factory=list)
    metric: Optional[str] = None


class ImportProjectDecision(BaseModel):
    """Project-level decision in commit."""

    model_config = {"extra": "forbid"}

    client_key: str
    action: Literal["skip", "new", "merge"]
    existing_project_id: Optional[str] = None
    project: Optional[ImportCommitProjectInfo] = None
    points: List[ImportCommitPointDecision] = Field(default_factory=list)


class ImportUpdateDecision(BaseModel):
    """Suggested-update decision in commit."""

    model_config = {"extra": "forbid"}

    point_id: str
    expected_version: int
    confirm: bool
    line: Optional[str] = None
    tags: Optional[List[str]] = None
    metric: Optional[str] = None
    direction: Optional[str] = None


class ImportCommitRequest(BaseModel):
    """Request for POST /api/import/{user_id}/commit"""

    model_config = {"extra": "forbid"}

    resume_id: str
    projects: List[ImportProjectDecision] = Field(default_factory=list)
    updates: List[ImportUpdateDecision] = Field(default_factory=list)


# --- commit response models (task 2.4) ---------------------------------------


class ImportCreatedProject(BaseModel):
    client_key: str
    project_id: str
    reused_existing: bool = False


class ImportSkippedPoint(BaseModel):
    client_key: Optional[str] = None
    project_id: str
    line: str
    reason: str


class ImportFailedItem(BaseModel):
    client_key: Optional[str] = None
    point_id: Optional[str] = None
    reason: Literal["conflict", "ineligible", "not_found", "invalid_input", "write_failed"]
    message: str


class ImportCommitResult(BaseModel):
    """Response for POST /api/import/{user_id}/commit"""

    resume_id: str
    created_projects: List[ImportCreatedProject] = Field(default_factory=list)
    created_points: List[ExperiencePoint] = Field(default_factory=list)
    skipped_points: List[ImportSkippedPoint] = Field(default_factory=list)
    updated_points: List[ExperiencePoint] = Field(default_factory=list)
    failed_items: List[ImportFailedItem] = Field(default_factory=list)
