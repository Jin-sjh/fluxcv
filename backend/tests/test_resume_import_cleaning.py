"""
Resume import: cleaning pure-function tests (task 2.1)

No I/O, no LLM, no DATA_DIR access.
"""

import pytest

from app.modules.resume_import import cleaning


class TestHelpers:
    def test_clean_text_folds_control_and_whitespace(self):
        assert cleaning.clean_text("  a\tb\nc\r\nd  ") == "a b c d"
        assert cleaning.clean_text("a\x00b\x1fc") == "a b c"
        assert cleaning.clean_text("") == ""
        assert cleaning.clean_text(None) == ""

    def test_clean_line(self):
        assert cleaning.clean_line("  做\t数据分析\n ") == "做 数据分析"
        assert cleaning.clean_line("   ") is None
        assert cleaning.clean_line(None) is None
        assert cleaning.clean_line("x" * 2000) == "x" * 2000
        assert cleaning.clean_line("x" * 2001) is None

    def test_clean_tags(self):
        assert cleaning.clean_tags([" Python ", "python", "", "  ", "SQL"]) == ["Python", "SQL"]
        assert cleaning.clean_tags(None) == []
        assert cleaning.clean_tags("not-a-list") == []
        # single tag > 20 chars dropped
        assert cleaning.clean_tags(["a" * 20, "b" * 21]) == ["a" * 20]
        # max 5 tags
        assert cleaning.clean_tags([f"t{i}" for i in range(8)]) == [f"t{i}" for i in range(5)]

    def test_clean_metric(self):
        assert cleaning.clean_metric("提升 30%") == "提升 30%"
        assert cleaning.clean_metric("   ") is None
        assert cleaning.clean_metric(None) is None
        assert cleaning.clean_metric("x" * 100) == "x" * 100
        assert cleaning.clean_metric("x" * 101) is None

    def test_fallback_type(self):
        assert cleaning.fallback_type("internship") == "internship"
        assert cleaning.fallback_type("unknown") == "other"
        assert cleaning.fallback_type(None) == "other"
        assert cleaning.fallback_type(123) == "other"


class TestCleanProjects:
    def test_lenient_top_level(self):
        assert cleaning.clean_projects(None) == []
        assert cleaning.clean_projects("garbage") == []
        assert cleaning.clean_projects({"unexpected": 1}) == []
        assert cleaning.clean_projects([{"name": "项目A", "points": [{"line": "做了X"}]}])[0]["name"] == "项目A"

    def test_discard_empty_name_and_invalid_type(self):
        raw = [
            {"name": "   ", "points": [{"line": "做了X"}]},
            {"name": "项目B", "type": "not-a-type", "points": [{"line": "做了Y"}]},
        ]
        res = cleaning.clean_projects(raw)
        assert len(res) == 1
        assert res[0]["name"] == "项目B"
        assert res[0]["type"] == "other"

    def test_field_folding(self):
        raw = [{"name": " 实习\n项目 ", "organization": "A\tB", "role": " 开发 ", "time": "2024.01\r\n-2024.06", "points": [{"line": "做了X"}]}]
        res = cleaning.clean_projects(raw)
        assert res[0]["name"] == "实习 项目"
        assert res[0]["organization"] == "A B"
        assert res[0]["role"] == "开发"
        assert res[0]["time"] == "2024.01 -2024.06"

    def test_point_cleaning_and_dedup(self):
        raw = [{
            "name": "项目",
            "points": [
                {"line": "做了 X", "tags": [" Python ", "python", ""], "metric": "30%"},
                {"line": "做了  X", "tags": ["SQL"], "metric": None},  # duplicate line
                {"line": "   ", "tags": []},  # empty line dropped
                {"line": "y" * 2001},  # too long dropped
            ],
        }]
        res = cleaning.clean_projects(raw)
        assert len(res[0]["points"]) == 1
        pt = res[0]["points"][0]
        assert pt["line"] == "做了 X"
        assert pt["tags"] == ["Python"]
        assert pt["metric"] == "30%"

    def test_project_limit_20(self):
        raw = [{"name": f"项目{i}", "points": [{"line": "x"}]} for i in range(25)]
        assert len(cleaning.clean_projects(raw)) == 20

    def test_points_limit_20_per_project(self):
        raw = [{"name": "项目", "points": [{"line": f"line {i}"} for i in range(25)]}]
        assert len(cleaning.clean_projects(raw)[0]["points"]) == 20

    def test_project_with_no_valid_points_kept(self):
        """A project with a valid name but no valid points is still kept (empty points)."""
        raw = [{"name": "项目", "points": [{"line": "   "}]}]
        res = cleaning.clean_projects(raw)
        assert len(res) == 1 and res[0]["points"] == []

    def test_cleaned_can_be_empty(self):
        assert cleaning.clean_projects([{"name": ""}]) == []


class TestCleanProfile:
    def test_lenient_and_empty(self):
        assert cleaning.clean_profile(None) is None
        assert cleaning.clean_profile("garbage") is None
        assert cleaning.clean_profile({}) is None
        assert cleaning.clean_profile({"basic_info": {"name": "  "}}) is None

    def test_basic_info_length_and_empty_to_none(self):
        raw = {"basic_info": {"name": " 张三 ", "phone": "   ", "email": "a" * 101}}
        res = cleaning.clean_profile(raw)
        assert res["basic_info"] == {"name": "张三", "phone": None, "email": None}

    def test_list_cleaning_dedup_and_limits(self):
        raw = {
            "skills": [" Python ", "python", "SQL!", "", 123, "x" * 101] + [f"s{i}" for i in range(60)],
            "honors": ["国家奖学金", "国家奖学金"],
            "self_evaluation": "热爱编程",
        }
        res = cleaning.clean_profile(raw)
        assert res["skills"][:3] == ["Python", "SQL!", "s0"]
        assert len(res["skills"]) == 50
        assert res["honors"] == ["国家奖学金"]
        assert res["self_evaluation"] == "热爱编程"

    def test_education_and_certificates_dedup(self):
        raw = {
            "education": [
                {"school": "A 大学", "major": "计算机", "degree": "本科", "time": "2020-2024", "gpa": "3.8", "ranking": "前10%"},
                {"school": "A大学", "major": "计算机", "degree": "本科", "time": "2020-2024", "gpa": None, "ranking": ""},
                {"school": "  ", "major": "", "degree": "", "time": ""},
            ],
            "certificates": [
                {"name": "英语六级", "detail": "580"},
                {"name": "英语六级", "detail": "600"},
                {"name": "  ", "detail": "x"},
            ],
        }
        res = cleaning.clean_profile(raw)
        assert len(res["education"]) == 1
        assert res["education"][0]["school"] == "A 大学"
        assert res["education"][0]["gpa"] == "3.8"
        assert len(res["certificates"]) == 1
        assert res["certificates"][0]["detail"] == "580"

    def test_normalize_key_shared(self):
        assert cleaning.norm("Ａ－Ｂ") == cleaning.norm("ab")
        assert cleaning.norm(" Python! ") == "python"