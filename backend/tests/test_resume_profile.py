"""
Profile fields added by change resume-structure (tasks 1.2-1.4).
"""

import pytest
from pydantic import ValidationError

from app.models import Education, UserProfile


# ---------------------------------------------------------------- 1.2 models

def test_model_new_fields_default_to_empty():
    dumped = UserProfile(user_id="u").model_dump()
    assert dumped.get("job_intention") == {"positions": [], "cities": []}
    assert dumped.get("certificates") == []
    assert dumped.get("self_evaluation") == ""
    assert "default_scenario" in dumped and dumped["default_scenario"] is None
    edu = Education(school="某大学").model_dump()
    assert edu.get("courses") == [] and edu.get("ranking") == ""


def test_model_accepts_new_fields():
    profile = UserProfile.model_validate({
        "user_id": "u",
        "job_intention": {"positions": ["产品经理"], "cities": ["上海", "杭州"]},
        "certificates": [{"name": "英语六级", "detail": "620"}, {"name": "PMP"}],
        "self_evaluation": "热爱产品",
        "default_scenario": "campus_recruit",
        "education": [{"school": "某大学", "courses": ["数据结构"], "ranking": "前 10%"}],
    }).model_dump()
    assert profile["job_intention"] == {"positions": ["产品经理"], "cities": ["上海", "杭州"]}
    assert profile["certificates"] == [{"name": "英语六级", "detail": "620"}, {"name": "PMP", "detail": ""}]
    assert profile["default_scenario"] == "campus_recruit"
    assert profile["education"][0]["courses"] == ["数据结构"]
    assert profile["education"][0]["ranking"] == "前 10%"


@pytest.mark.parametrize("value", ["internship", "campus_recruit", "social_recruit", None])
def test_model_default_scenario_allowed(value):
    assert UserProfile(user_id="u", default_scenario=value).model_dump().get("default_scenario") == value


@pytest.mark.parametrize("field,value", [
    ("default_scenario", "gov"),
    ("default_scenario", "campus"),
    ("job_intention", None),
    ("certificates", None),
])
def test_model_rejects_invalid_values(field, value):
    with pytest.raises(ValidationError):
        UserProfile.model_validate({"user_id": "u", field: value})


def test_model_old_profile_dict_still_valid():
    old = {
        "user_id": "u",
        "basic_info": {"name": "测试", "phone": "", "email": ""},
        "education": [{"school": "测试大学", "major": "计算机", "degree": "本科", "time": "2020-2024"}],
        "experiences": [],
        "honors": ["奖学金"],
        "skills": ["Python"],
    }
    dumped = UserProfile.model_validate(old).model_dump()
    assert dumped["basic_info"]["name"] == "测试" and dumped["skills"] == ["Python"]
