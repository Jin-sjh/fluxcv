"""
Gap fill (follow-up questions and supplementary point drafts), change gap-fill.

No test here reaches a real LLM: business tests stub
app.modules.gap_fill.service.call_llm. Every test uses its own user id because
conftest shares one temporary DATA_DIR across the whole session.
"""

import pytest
from pydantic import ValidationError

from app.models.gap_fill import (
    GAP_ANSWER_MAX_CHARS,
    GAP_HISTORY_MAX_TURNS,
    GAP_JD_MAX_CHARS,
    GAP_QUESTION_MAX_CHARS,
    GAP_REQUIREMENT_MAX_CHARS,
    GapAnswerRequest,
    GapAnswerResponse,
    GapQuestionsRequest,
    GapQuestionsResponse,
    GapWarning,
    LLMGapAnswer,
    LLMGapQuestions,
)


# ---------------------------------------------------------------- 1.1 models

def _q(**kw):
    return GapQuestionsRequest(**{"requirement": "有数据分析经验", "project_id": "p1", **kw})


def _a(**kw):
    return GapAnswerRequest(**{"requirement": "有数据分析经验", "project_id": "p1", "answer": "做过转化漏斗", **kw})


def test_model_requests_strip_and_accept_a_minimal_body():
    q = _q(requirement="  有数据分析经验  ", project_id=" p1 ")
    assert q.requirement == "有数据分析经验" and q.project_id == "p1" and q.jd_text is None
    a = _a(answer="  做过转化漏斗 ")
    assert a.answer == "做过转化漏斗" and a.history == []


@pytest.mark.parametrize("field", ["requirement", "project_id"])
@pytest.mark.parametrize("value", ["", "   ", "\n\t"])
def test_model_blank_required_text_is_rejected(field, value):
    with pytest.raises(ValidationError):
        _q(**{field: value})
    with pytest.raises(ValidationError):
        _a(**{field: value})


@pytest.mark.parametrize("value", ["", "  "])
def test_model_blank_answer_is_rejected(value):
    with pytest.raises(ValidationError):
        _a(answer=value)


def test_model_length_limits_are_inclusive():
    _q(requirement="a" * GAP_REQUIREMENT_MAX_CHARS, jd_text="b" * GAP_JD_MAX_CHARS)
    _a(answer="c" * GAP_ANSWER_MAX_CHARS)
    with pytest.raises(ValidationError):
        _q(requirement="a" * (GAP_REQUIREMENT_MAX_CHARS + 1))
    with pytest.raises(ValidationError):
        _q(jd_text="b" * (GAP_JD_MAX_CHARS + 1))
    with pytest.raises(ValidationError):
        _a(answer="c" * (GAP_ANSWER_MAX_CHARS + 1))


def test_model_jd_text_absent_or_null_is_fine_but_blank_is_not():
    assert _q().jd_text is None
    assert _q(jd_text=None).jd_text is None
    assert _q(jd_text="  招聘数据分析师  ").jd_text == "招聘数据分析师"
    for blank in ["", "   "]:
        with pytest.raises(ValidationError):
            _q(jd_text=blank)
        with pytest.raises(ValidationError):
            _a(jd_text=blank)


def test_model_extra_fields_are_rejected():
    with pytest.raises(ValidationError):
        _q(scenario="campus")
    with pytest.raises(ValidationError):
        _a(history=[{"question": "q", "answer": "a", "extra": 1}])


def test_model_history_limits():
    turn = {"question": "你负责什么？", "answer": "我负责日报"}
    assert len(_a(history=[turn] * GAP_HISTORY_MAX_TURNS).history) == GAP_HISTORY_MAX_TURNS
    with pytest.raises(ValidationError):
        _a(history=[turn] * (GAP_HISTORY_MAX_TURNS + 1))
    for bad in [
        {"question": "", "answer": "a"},
        {"question": "q", "answer": "  "},
        {"question": "q" * (GAP_QUESTION_MAX_CHARS + 1), "answer": "a"},
        {"question": "q", "answer": "a" * (GAP_ANSWER_MAX_CHARS + 1)},
        {"question": "q"},
    ]:
        with pytest.raises(ValidationError):
            _a(history=[bad])
    ok = _a(history=[{"question": "q" * GAP_QUESTION_MAX_CHARS, "answer": "a" * GAP_ANSWER_MAX_CHARS}])
    assert len(ok.history) == 1


def test_model_history_items_are_stripped():
    a = _a(history=[{"question": " 做了什么？ ", "answer": " 写日报 "}])
    assert a.history[0].question == "做了什么？" and a.history[0].answer == "写日报"


def test_model_llm_questions_only_requires_questions():
    assert LLMGapQuestions(questions=["a", 1, None]).questions == ["a", 1, None]
    with pytest.raises(ValidationError):
        LLMGapQuestions()


def test_model_llm_answer_only_requires_enough():
    a = LLMGapAnswer(enough=False)
    assert a.follow_up is None and a.points == []
    b = LLMGapAnswer(enough=True, points=[{"line": "x", "tags": "y"}, "z"], follow_up=3)
    assert b.points == [{"line": "x", "tags": "y"}, "z"] and b.follow_up == 3
    with pytest.raises(ValidationError):
        LLMGapAnswer()


def test_model_responses():
    q = GapQuestionsResponse(requirement="r", project_id="p", questions=["a", "b"])
    assert q.model_dump() == {"requirement": "r", "project_id": "p", "questions": ["a", "b"]}
    need = GapAnswerResponse(status="need_more", follow_up="再说说", warnings=[GapWarning(code="X", message="m")])
    assert need.points == [] and need.follow_up == "再说说"
    with pytest.raises(ValidationError):
        GapAnswerResponse(status="done")
