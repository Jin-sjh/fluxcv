"""
Scenario Templates
从仓库配置 scenarios.json 加载并校验场景模板
"""

import json
from pathlib import Path
from typing import Dict, Optional, get_args

from pydantic import ValidationError

from app.models import ScenarioKey
from app.models.resume_structure import ScenarioTemplate

CONFIG_PATH = Path(__file__).with_name("scenarios.json")

_templates: Optional[Dict[str, ScenarioTemplate]] = None


class TemplateConfigError(Exception):
    """场景模板配置无效；启动时抛出，服务不带着坏模板运行。"""


def load_templates(path: Optional[Path] = None, require_all: bool = False) -> Dict[str, ScenarioTemplate]:
    """require_all：三个场景都必须有，仓库配置按此加载。"""
    path = Path(path) if path else CONFIG_PATH
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise TemplateConfigError(f"无法读取场景模板 {path.name}：{e}") from e
    if not isinstance(raw, list):
        raise TemplateConfigError(f"场景模板 {path.name} 顶层必须是列表")
    templates: Dict[str, ScenarioTemplate] = {}
    for item in raw:
        try:
            template = ScenarioTemplate.model_validate(item)
        except ValidationError as e:
            raise TemplateConfigError(f"场景模板 {path.name} 无效：{e}") from e
        if template.key in templates:
            raise TemplateConfigError(f"场景模板 {path.name} 有重复的场景：{template.key}")
        templates[template.key] = template
    if require_all:
        missing = [k for k in get_args(ScenarioKey) if k not in templates]
        if missing:
            raise TemplateConfigError(f"场景模板 {path.name} 缺少场景：{', '.join(missing)}")
    return templates


def get_templates() -> Dict[str, ScenarioTemplate]:
    """仓库配置的模板，首次调用时加载并缓存。"""
    global _templates
    if _templates is None:
        _templates = load_templates(require_all=True)
    return _templates
