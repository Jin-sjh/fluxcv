# Proposal

## Why

核心先行方案（`docs/ideas/fluxcv-core-first.md`）把模型配置列为变更 A：在页面写入 Key、Base URL、模型名，测试连接，清除 Key（二次确认）。

当前问题：
- `llm-management` 与 `api-access-control` 之后，Key 和 Base URL 只能在服务器 `backend/.env` 中手工修改并重启，页面只能改模型名（`frontend/src/components/model-config-modal.tsx:61-188`）。
- 用户无法在页面验证一组尚未保存的 Key、Base URL、模型是否可用；`POST /api/test-connection` 忽略请求体，只测服务端已保存配置（`backend/app/routes/config.py:45-97`）。
- 页面上没有清除 Key 的入口。

## Classification

- **Type**: feature（模型配置的写入、测试、清除），并修改已有密钥边界契约
- **Level**: L3。C3：跨后端配置接口、运行时设置与 LLM 客户端缓存、前端弹窗与 API 类型、测试与文档。R3：涉及 API Key 与 `backend/.env` 写入、受管理令牌保护的接口和对外契约变更。

## What Changes

- **BREAKING** 配置保存接口允许写入或更新 API Key、Base URL、默认模型和结构化输出模型；保存写入后端 `.env` 并更新运行时配置，无需重启立即生效。现有 `.env` 中的其他行不变。
- **BREAKING** 测试连接接口允许接收当前弹窗尚未保存的 Key、Base URL、模型作为临时测试参数，只测试，不保存、不写 `.env`；请求未提供 Key 时使用服务器已保存的 Key。
- **BREAKING** 新增清除 Key 操作：弹窗中提供入口，用户二次确认后由服务端清除 Key；Base URL 和模型名保留，后续 LLM 调用按未配置处理。
- 前端模型配置弹窗：Key、Base URL、默认模型、结构化输出模型均可编辑；Key 输入框不回显已有密钥，只显示“服务器已配置／未配置”；清除 Key 必须二次确认。
- 修改 `llm-management` 的“密钥边界”要求：允许受管理令牌保护的配置接口接收并持久化 Key 与 Base URL，允许连接测试接口临时接收当前表单值；响应、错误详情、日志和用量记录仍不得包含密钥。
- 不包含：旧页面和旧接口的删除（变更 4）；把配置入口迁移到 `/workspace`；按用途选模型；多用户或每人自带 Key；测试中调用真实 LLM。

## Existing Behavior To Preserve

- `/api/config` 与 `/api/test-connection` 继续受 `FLUXCV_ADMIN_TOKEN` 管理令牌保护：未配置令牌时返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或错误令牌返回 401 `UNAUTHORIZED`（`api-access-control` 规格）。
- `GET /api/config` 继续返回 `base_url`、`default_model`、`instructor_model`、`has_api_key`，不返回 API Key；`has_api_key` 仍为布尔值。
- 现有 `.env` 中的 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL` 无需迁移，继续生效。
- 所有 LLM 调用继续经统一网关；未配置 Key 时分类为 `not_configured`，业务接口仍返回 503 `LLM_NOT_CONFIGURED`。
- 模型名校验规则（`MODEL_NAME_PATTERN`）和保存后立即生效的行为不变。
- 原有的模型配置弹窗入口保留，不删除 `/`、`/resume`、`/workspace` 等页面，不改动其他业务接口。

## Acceptance Criteria

1. 页面保存 Key、Base URL、默认模型或结构化输出模型后，`.env` 与运行时配置同步更新；无需重启后端，后续连接测试或 LLM 调用立即使用新值。
2. 任何接口响应、错误详情、日志和用量记录都不包含 Key 原文；`GET /api/config` 只返回 `has_api_key` 布尔值，不返回 Key。
3. 保存配置时 Key 字段留空不覆盖或清除已配置的 Key；填写新 Key 会更新；含换行的 Key/Base URL 或不符合现有规则的模型名被拒绝，且 `.env` 与运行时配置保持不变。
4. 测试连接使用弹窗当前未保存的 Key、Base URL、默认模型且不修改 `.env`；Key 留空时回退使用服务器已保存的 Key；错误提示不回显 Key。
5. 清除 Key 必须经过二次确认；取消时服务端配置与密钥不变；确认后 `GET /api/config` 的 `has_api_key` 为 `false`，后续 LLM 调用返回 503 `LLM_NOT_CONFIGURED`，Base URL 与模型名保留。
6. 弹窗中的 Key、Base URL、默认模型、结构化输出模型字段均可编辑；Key 输入框不回显已有密钥；清除按钮有二次确认。
7. 后端新增测试覆盖上述行为且全量测试通过；前端 `npx tsc --noEmit`、`npm run lint`、`npm run build` 不出现新增错误（构建后还原 `frontend/dist`）。
8. `backend/API.md`、`backend/.env.example` 同步更新；不提交 `.env` 或真实密钥，不改动 `backend/data/`。

## Decisions Confirmed

- **A. 规格冲突裁决**：改回可写。通过受 `FLUXCV_ADMIN_TOKEN` 保护的配置接口接收并写入后端 `.env`，密钥不回显、不写日志，同步修改 `llm-management` 正式规格。
- **B. 测试连接**：测当前弹窗表单中尚未保存的值，不保存、不落盘；Key 缺省时回退已保存的服务器 Key。
- **C. Key 保存与清除**：保存时 Key 留空表示保持不变；清除 Key 走独立操作并二次确认，清除后 `.env` 不再保留旧密钥值（具体写法与确认交互在阶段 2 决定）。
- **D. 模型字段**：保留默认模型与结构化输出模型两项，不新增按用途选模型；连接测试使用当前表单的默认模型。
- **E. 入口**：继续使用现有模型配置弹窗，本变更不迁移到 `/workspace`，不删除旧页面。

## Capabilities

### New Capabilities
无。

### Modified Capabilities
- `llm-management`: 修改“密钥边界”需求：配置接口允许在管理令牌保护下接收并持久化 `api_key` 与 `base_url`，连接测试接口允许临时接收当前表单的 `api_key`、`base_url`、模型；响应、错误详情、日志和用量记录仍不得包含密钥。

## Source

- **Document**: `docs/ideas/fluxcv-core-first.md`
- **Date or version**: 2026-12-15，提交 `75f65c1`
- **Added by clarification**:
  - 规格冲突裁决：按变更 A 允许页面写入与清除 Key/Base URL，写入后端 `.env`，同步修改 `llm-management` 密钥边界。
  - 测试连接测当前表单未保存值，不落盘；Key 留空回退服务器已保存 Key。
  - Key 留空保存不覆盖已有 Key；清除 Key 需二次确认；模型保留默认模型与结构化输出模型两项。
  - 配置入口仍为现有弹窗，旧页面与旧接口保留到变更 4。

## Impact

- **后端**：`backend/app/routes/config.py`（配置保存、连接测试、清除 Key）、`backend/app/config.py`（运行时设置）、`backend/app/services/llm_service.py`（Key/Base URL 变更后缓存客户端失效）、相关测试与 `backend/API.md`、`backend/.env.example`。
- **前端**：`frontend/src/components/model-config-modal.tsx`、`frontend/src/hooks/useModelConfig.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`。
- **配置与数据**：后端 `.env` 是本地运行时配置，不进入版本库；`backend/data/` 不受影响；LLM 用量记录仍不得包含密钥。
- **安全边界**：配置与连接测试接口继续要求管理令牌；新增 API Key 与 Base URL 的写入和临时测试传入，需在设计中明确输入校验、`.env` 写入安全、错误脱敏和客户端缓存刷新。
- **调用方**：依赖旧契约（`POST /api/config` 忽略 `api_key`/`base_url`、`POST /api/test-connection` 忽略请求体）的现有调用方与测试将随本变更更新。
