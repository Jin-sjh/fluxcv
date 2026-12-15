"""标签接口的请求模型"""

from pydantic import BaseModel, field_validator


def _clean_text(value: str, field: str) -> str:
    text = " ".join(str(value).split())
    if not text:
        raise ValueError(f"{field} must not be blank")
    return text


class CustomTagRequest(BaseModel):
    """新增自定义标签：必须指定能力域（词表中的 id）"""
    name: str
    domain: str

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        return _clean_text(v, "name")

    @field_validator("domain")
    @classmethod
    def _domain(cls, v):
        return _clean_text(v, "domain")


class ResolveTagRequest(BaseModel):
    """处理待归位标签：目标为标准标签、别名或自定义标签"""
    target: str

    @field_validator("target")
    @classmethod
    def _target(cls, v):
        return _clean_text(v, "target")


class MigrationConfirmRequest(BaseModel):
    """确认迁移：必须带上预览返回的指纹"""
    fingerprint: str
