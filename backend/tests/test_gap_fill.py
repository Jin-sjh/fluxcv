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


# ---------------------------------------------------------------- 1.2 validation

from app.exceptions import ResumeSelectionException  # noqa: E402
from app.modules.gap_fill.validation import (  # noqa: E402
    MAX_DRAFTS,
    clean_drafts,
    clean_follow_up,
    clean_questions,
    digits_grounded,
)


def _assert_invalid_output(exc_info):
    exc = exc_info.value
    assert exc.status_code == 502 and exc.code == "LLM_FAILED"
    assert exc.details == {"reason": "invalid_output"}


def test_questions_keep_valid_ones_in_order():
    assert clean_questions(["a?", "b?", "c?"]) == ["a?", "b?", "c?"]


def test_questions_take_only_the_first_three():
    assert clean_questions([f"问题{i}" for i in range(5)]) == ["问题0", "问题1", "问题2"]


def test_questions_drop_blank_duplicate_and_non_text_items():
    raw = ["  ", "你做了什么？", "你做了什么？", 7, None, {"q": 1}, "结果如何？"]
    assert clean_questions(raw) == ["你做了什么？", "结果如何？"]


def test_questions_fold_newlines_and_drop_overlong_items():
    out = clean_questions(["你做了\n什么？", "x" * 201, "结果\r\n如何？"])
    assert out == ["你做了 什么？", "结果 如何？"]
    assert clean_questions(["x" * 200, "y"]) == ["x" * 200, "y"]


@pytest.mark.parametrize("raw", [[], ["only one"], ["a", "a"], ["  ", ""], [1, 2, 3], ["ok", "x" * 201]])
def test_questions_fewer_than_two_valid_is_invalid_output(raw):
    with pytest.raises(ResumeSelectionException) as exc_info:
        clean_questions(raw)
    _assert_invalid_output(exc_info)


def test_follow_up_is_cleaned():
    assert clean_follow_up("  再说说\n具体做了啥？ ") == "再说说 具体做了啥？"
    assert clean_follow_up("x" * 300) == "x" * 300


@pytest.mark.parametrize("raw", [None, "", "   ", 3, ["a"], "x" * 301])
def test_follow_up_missing_blank_or_overlong_is_invalid_output(raw):
    with pytest.raises(ResumeSelectionException) as exc_info:
        clean_follow_up(raw)
    _assert_invalid_output(exc_info)


# the numbers a draft may use come only from what the user said


@pytest.mark.parametrize("user, draft", [
    ("带了 3 个人，三个月做完，转化率提升 30%", "带领 3 人团队，转化率提升 30%"),
    ("３０％", "30%"),                                  # full-width digits
    ("1,200 单", "1200 单"),                            # thousands separator
    ("3,500,000 元", "3500000 元"),
    ("2024.06-2024.09", "2024 年 6 月"),                # a date range gives its parts
    ("2024.06-2024.09", "2024.09"),
    ("3-5人", "3人"),
    ("2024-06", "6"),                                   # leading zero
    ("0.5 天", "0.5 天"),
    ("v1.2.3", "v1.2.3"),
    ("做过 2 个项目", "B2B 项目"),                       # known limitation: a digit inside a word counts
    ("没有数字", "没有任何数字的描述"),
])
def test_digits_grounded_accepts(user, draft):
    assert digits_grounded(draft, [user]) is True


@pytest.mark.parametrize("user, draft", [
    ("我做过数据分析", "拉新 50 万"),
    ("3,5 人", "35 人"),                               # a list is not one number
    ("2024年6月", "2024.06"),                          # decimal the user never wrote
    ("带了 3 个人", "带领 3.5 人团队"),
    ("带了 3 个人", "带领 30 人团队"),
    ("日活 800", "日活 8000"),
    ("٣ 个人", "3 人"),                                # non-ASCII digit in the user's text is not understood
    ("带了 3 个人", "带领 ٣ 人"),                       # non-ASCII digit in the draft
    ("", "1"),
])
def test_digits_grounded_rejects(user, draft):
    assert digits_grounded(draft, [user]) is False


def test_digits_grounded_uses_every_user_text():
    assert digits_grounded("带 3 人，日活 800", ["带了 3 人", "日活 800"]) is True
    assert digits_grounded("带 3 人，日活 800", ["带了 3 人"]) is False


def _drafts(raw, user_texts=("带了 3 个人，转化率提升 30%",)):
    return clean_drafts(raw, list(user_texts))


def _codes(warnings):
    return [w.code for w in warnings]


def test_drafts_keep_grounded_ones_with_cleaned_tags():
    kept, warnings = _drafts([{"line": "  带领 3 人团队，转化率提升 30%  ", "tags": ["增长", " 增长 ", "", "数据"]}])
    assert [(d.line, d.tags) for d in kept] == [("带领 3 人团队，转化率提升 30%", ["增长", "数据"])]
    assert warnings == []


def test_drafts_ungrounded_number_drops_the_whole_draft():
    kept, warnings = _drafts([{"line": "拉新 50 万", "tags": []}, {"line": "带领 3 人团队", "tags": []}])
    assert [d.line for d in kept] == ["带领 3 人团队"]
    assert _codes(warnings) == ["UNGROUNDED_NUMBER"]


def test_drafts_numbers_in_questions_and_requirements_do_not_count():
    kept, warnings = clean_drafts([{"line": "负责 100 人的培训", "tags": []}], ["我做过培训"])
    assert kept == [] and _codes(warnings) == ["UNGROUNDED_NUMBER"]


@pytest.mark.parametrize("item", [None, "just text", 5, ["line"], {"tags": ["a"]}, {"line": None}, {"line": 3},
                                  {"line": ""}, {"line": "  \n "}, {"line": "字" * 201}])
def test_drafts_bad_items_are_dropped_with_a_warning_not_a_failure(item):
    kept, warnings = _drafts([item, {"line": "带领 3 人团队", "tags": []}])
    assert [d.line for d in kept] == ["带领 3 人团队"]
    assert len(warnings) == 1 and warnings[0].code


def test_drafts_line_may_be_exactly_200_chars():
    kept, _ = _drafts([{"line": "字" * 200}])
    assert len(kept) == 1


def test_drafts_fold_newlines_into_one_space():
    kept, _ = _drafts([{"line": "带领 3 人团队\n转化率提升 30%\r\n完成上线"}])
    assert kept[0].line == "带领 3 人团队 转化率提升 30% 完成上线"


def test_drafts_duplicates_keep_the_first():
    kept, warnings = _drafts([{"line": "Led the Team"}, {"line": "  led   the team "}, {"line": "另一条"}])
    assert [d.line for d in kept] == ["Led the Team", "另一条"]
    assert _codes(warnings) == ["DUPLICATE_LINE"]


def test_drafts_more_than_three_keeps_the_first_three_and_warns():
    kept, warnings = _drafts([{"line": f"做了第{n}件事"} for n in ("一", "二", "三", "四", "五")])
    assert [d.line for d in kept] == ["做了第一件事", "做了第二件事", "做了第三件事"]
    assert _codes(warnings) == ["TOO_MANY_DRAFTS"] and MAX_DRAFTS == 3


def test_drafts_tags_rules():
    tags = ["数据分析", " 数据分析 ", "", "增长", "a", "b", "c", "d"]
    kept, _ = _drafts([{"line": "做了事", "tags": tags}])
    assert kept[0].tags == ["数据分析", "增长", "a", "b", "c"]
    kept, _ = _drafts([{"line": "做了事", "tags": ["字" * 21, "字" * 20, 5, None, ["x"]]}])
    assert kept[0].tags == ["字" * 20]
    kept, _ = _drafts([{"line": "做了事", "tags": ["增\n长"]}])
    assert kept[0].tags == ["增 长"]


@pytest.mark.parametrize("tags", ["增长", None, 5, {"a": 1}, ()])
def test_drafts_tags_that_are_not_a_list_count_as_none(tags):
    kept, warnings = _drafts([{"line": "做了事", "tags": tags}])
    assert [d.tags for d in kept] == [[]] and warnings == []


def test_drafts_tags_with_unsupported_numbers_lose_only_that_tag():
    kept, warnings = _drafts([{"line": "带领 3 人团队", "tags": ["DAU500万", "增长", "30%"]}])
    assert kept[0].tags == ["增长", "30%"] and warnings == []


def test_drafts_warning_messages_are_short():
    kept, warnings = _drafts([{"line": "字" * 5000}, {"line": "拉新 " + "9" * 5000}])
    assert kept == [] and len(warnings) == 2
    assert all(len(w.message) <= 200 for w in warnings)


def test_drafts_non_list_input_is_empty():
    assert clean_drafts([], ["x"]) == ([], [])
