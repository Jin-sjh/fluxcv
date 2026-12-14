"""
Gap Fill Models
Gap 补点追问（变更 gap-fill）：请求、响应，以及 LLM 返回内容的模型
"""

from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .point import ExperiencePoint

GAP_REQUIREMENT_MAX_CHARS = 200  # 与简历选点里单条 JD 要求的上限一致
GAP_QUESTION_MAX_CHARS = 500
GAP_ANSWER_MAX_CHARS = 2000
GAP_JD_MAX_CHARS = 10000
GAP_HISTORY_MAX_TURNS = 6


def _text(value: str, name: str, max_chars: int) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{name} 不能为空")
    if len(value) > max_chars:
        raise ValueError(f"{name} 不能超过 {max_chars} 个字符")
    return value


# ---------------------------------------------------------------- request

class GapTurn(BaseModel):
    """之前一轮的追问和用户的回答；服务端不存会话，由前端带回来"""
    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str

    @field_validator("question")
    @classmethod
    def _question(cls, value: str) -> str:
        return _text(value, "question", GAP_QUESTION_MAX_CHARS)

    @field_validator("answer")
    @classmethod
    def _answer(cls, value: str) -> str:
        return _text(value, "answer", GAP_ANSWER_MAX_CHARS)


class _GapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requirement: str
    project_id: str
    jd_text: Optional[str] = None  # 不传或 null 表示没有；传空白字符串报错

    @field_validator("requirement")
    @classmethod
    def _requirement(cls, value: str) -> str:
        return _text(value, "requirement", GAP_REQUIREMENT_MAX_CHARS)

    @field_validator("project_id")
    @classmethod
    def _project_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("project_id 不能为空")
        return value

    @field_validator("jd_text")
    @classmethod
    def _jd_text(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else _text(value, "jd_text", GAP_JD_MAX_CHARS)


class GapQuestionsRequest(_GapRequest):
    pass


class GapAnswerRequest(_GapRequest):
    answer: str
    history: List[GapTurn] = Field(default_factory=list, max_length=GAP_HISTORY_MAX_TURNS)

    @field_validator("answer")
    @classmethod
    def _answer(cls, value: str) -> str:
        return _text(value, "answer", GAP_ANSWER_MAX_CHARS)


# ---------------------------------------------------------------- response

class GapWarning(BaseModel):
    code: str
    message: str


class GapQuestionsResponse(BaseModel):
    requirement: str
    project_id: str
    questions: List[str]


class GapAnswerResponse(BaseModel):
    """proposed：points 是刚存进点库的建议点；need_more：follow_up 是下一个追问，什么都没存"""
    status: Literal["proposed", "need_more"]
    points: List[ExperiencePoint] = Field(default_factory=list)
    follow_up: Optional[str] = None
    warnings: List[GapWarning] = Field(default_factory=list)


# ---------------------------------------------------------------- what the LLM returns
# 顶层只有必要的字段必填；列表元素用 Any 接收，由校验函数逐项处理，一项不合格只丢这一项。

class LLMGapQuestions(BaseModel):
    questions: List[Any]


class LLMGapAnswer(BaseModel):
    enough: bool
    follow_up: Any = None
    points: List[Any] = Field(default_factory=list)

    @field_validator("points", mode="before")
    @classmethod
    def _points_null_is_empty(cls, value):  # LLM 常把没有的列表写成 null
        return [] if value is None else value
