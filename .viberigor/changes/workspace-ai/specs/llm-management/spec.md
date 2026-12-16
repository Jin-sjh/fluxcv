# Spec Delta

## Purpose
为 `llm-management` 的“现有行为不变”需求补充导入抽取接口 `POST /api/experience/structure` 的契约调整例外，使其改为 JSON 请求体并返回项目与多条点草稿，其余现有接口、密钥边界、用途配置与统一调用入口保持不变。

## MODIFIED Requirements

### Requirement: 现有行为不变
现有业务接口（resume-selection、gap-fill、resume-gen、optimization、data-entry 除 `POST /api/experience/structure` 外的接口）的请求、响应、错误码和测试断言 SHALL 保持不变；`POST /api/experience/structure` 按 `workspace-ai` 契约改为 JSON `{raw_input}` 并返回项目信息与多条点草稿；`call_llm` 的签名不变，只改为调用网关。密钥边界、模型用途配置与 `GET /api/config` 的响应结构不变。

#### Scenario: 选点接口行为不变
- **WHEN** 没有配置密钥时调用简历选点接口
- **THEN** 仍返回 503 `LLM_NOT_CONFIGURED`，与变更前一致

#### Scenario: 旧密钥继续有效
- **WHEN** `.env` 中已有 `FLUXCV_API_KEY`
- **THEN** 服务端继续使用它，无需迁移

#### Scenario: 导入抽取接口按新契约
- **WHEN** 调用 `POST /api/experience/structure` 并提交 JSON `{raw_input}`
- **THEN** 按 `workspace-ai` 契约返回项目信息与多条点草稿；未配置密钥时返回 503 `LLM_NOT_CONFIGURED`，其余接口行为不变
