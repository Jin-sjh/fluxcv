# Proposal

## Why

项目里的大模型调用分散在至少 7 个地方：`resume_selection/llm.py` 的 `call_llm`（有超时、重试、错误包装）、`services/llm_service.py` 的几组函数（自己又有一套重试和回退）、`data_entry`、`resume_gen`（jd_parser、gap_filler、enhanced_matcher）各自直接调用，`routes/config.py` 还直接建 `AsyncOpenAI` 做连接测试。模型名只有两个全局配置（`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`），超时、重试次数、用途都写死在各处。

接下来的"历史点打标"（标签体系第二步）要批量调用大模型，费用和失败处理都需要统一管理，所以先做这一层：所有大模型调用只经过一个入口，配置集中，用量可查，密钥只在服务端读取。

## Classification

- **Type**: refactor（统一调用入口）+ feature（用途配置、用量记录）
- **Level**: L3
  - 复杂度 C3：触及 7 个以上调用点，两条已有的重试路径要合并；
  - 风险 R3：涉及 API Key 和费用，错误的合并可能让超时、重试或密钥泄漏到响应和日志里。

## What Changes

- **统一入口**：新增 `app/services/llm_gateway.py`（名字在设计里定）。所有调用（包括已有的 `call_llm`、`create_instructor_response_async`、`generate*` 系列、连接测试）只经过它。超时、重试、错误分类收口到这里，`resume_selection/llm.py` 的 `call_llm` 变成对它的薄包装，保留原来的错误码。
- **用途配置**：按用途（`resume_selection`、`gap_fill`、`point_tagging`、`resume_gen`、`connection_test` 等）在一处配置模型、超时、最多尝试次数、温度；用途未配置时回到现有的 `DEFAULT_MODEL` / `INSTRUCTOR_MODEL`，保证现有行为不变。
- **密钥**：`FLUXCV_API_KEY` 只在服务端从环境读取；接口响应、日志、错误详情、测试数据都不包含密钥。
- **用量记录**：每次调用记录用途、模型、尝试次数、结果类别、大致 token 数（来自响应的 usage，没有则按字数估算并标明是估算），写入一个只追加的用量文件，按用途可汇总。
- **输出校验与失败分类**：统一的结构化输出解析（JSON 提取、Pydantic 校验），统一的失败类别（`not_configured`、`timeout`、`upstream_error`、`invalid_output`）。业务模块只拿到业务结果或一个分类好的异常。
- **不做**：批量任务调度、真实 LLM 的任何调用、前端、改变任何现有接口的请求或响应、换模型。

## Existing Behavior To Preserve

- `gap-fill` 的两个接口、简历选点接口的请求、响应、错误码（503 `LLM_NOT_CONFIGURED`、502 `LLM_FAILED` 及其 `details.reason`）保持不变。它们的测试不改，只通过打桩 `call_llm` 的路径验证。
- 现有的 `call_llm` 最多 2 次尝试、总超时 45 秒，这两个数值作为 `resume_selection` 用途的默认值保留。
- `create_instructor_response_async` 现在的重试间隔（2 秒、4 秒）在网关里保留；`fallback` 参数删除（见 Decisions 第 6 条）。
- 连接测试接口（`routes/config.py`）的请求和响应不变。
- 测试全部打桩，不调用真实 LLM，不使用用户的 API Key，不读写 `backend/data`。
- 真实跑批量任务前必须经用户确认（涉及密钥和费用）；本变更本身不跑。

## Acceptance Criteria

1. 所有调用点（上面列出的 7 处加连接测试）改为经统一入口；代码里不再有直接构造 `OpenAI` / `AsyncOpenAI` 客户端、直接调用 `chat.completions` 的业务模块（用 grep 检查）。
2. 现有的 gap-fill、简历选点、数据录入、简历生成相关测试全部通过，断言的错误码和响应不变。
3. 用途配置：按用途能指定模型和超时；未配置的用途回到 `DEFAULT_MODEL` / `INSTRUCTOR_MODEL`；配置非法（超时为负、尝试次数为 0）启动或加载时报错。
4. 密钥：测试断言接口响应、错误详情、日志输出和用量文件里都不包含密钥字符串；`has_api_key` 之类的布尔状态可以返回。
5. 用量：每次调用（成功或失败）追加一条记录，字段包括用途、模型、尝试次数、结果类别、token 数和它是否为估算；按用途汇总的函数有测试。
6. 失败分类：超时、上游错误、输出格式不对、未配置各自映射到对应类别；业务模块看不到原始上游文字。
7. 重试：总尝试次数和总超时受用途配置限制（包括重试间隔的等待）。
8. 以上由 pytest 覆盖，LLM 全部打桩；`backend/API.md` 的相关说明同步（如果有对外的配置接口变化）。

## Capabilities

### New Capabilities
- `llm-management`：统一的大模型调用入口，用途配置，密钥边界，用量记录，输出校验与失败分类。

### Modified Capabilities
- 无（现有能力的接口不变，只是调用路径改走统一入口；不修改任何现有规格的需求）。

## Source

- **Document**: 没有单独的需求文档。需求来自另一个会话的转达（用户在侧边会话里确认的标签体系决定，其中包含"先做 llm-management"的前置要求），以及用户在主会话的确认。
- **Date**: 2026-12-14
- **Added by clarification**:
  - 用途列表、用量记录的形式（只追加文件）、批量任务的调度不在本变更内，由标签第二步处理。

## Impact

- 修改：`backend/app/services/llm_service.py`、`backend/app/modules/resume_selection/llm.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/app/modules/resume_gen/`（jd_parser、gap_filler、enhanced_matcher）、`backend/app/routes/config.py`（连接测试和保存配置）、`backend/app/config.py`（用途配置的读取）。
- 新增：统一入口模块、用量记录模块、对应测试。
- 数据：新增一个用量文件，位于 `DATA_DIR` 下；不改已有数据文件。
- 运行时：调用次数和行为不变；多了一次写用量文件。

## Decisions（2026-12-15 与用户共识，全部按推荐）

1. **迁移范围**：全部直接调用大模型的地方都改走统一入口（data_entry、resume_gen 的 jd_parser / gap_filler / enhanced_matcher、连接测试），不留旁路。
2. **用途配置**：环境变量加代码里的默认表；不新增可写配置接口，改配置需要重启。
3. **密钥**：取消通过配置接口提交 `api_key` 和写入 `.env`；密钥只从服务端环境变量读取。接口只返回"是否已配置"的布尔值。
4. **token 数**：响应没有 usage 时按字数估算，记录里标明"估算"。
5. **用量记录**：只追加的 JSONL 文件，放在 `DATA_DIR` 下，可按用途汇总。
6. **重试层次**：只在统一入口做重试和超时；`create_instructor_response_async` 自己的重试循环删除；`fallback` 参数删除（已核实：代码里没有任何调用方传它）。
7. **前端一起改**：删掉模型配置弹窗的密钥输入，`useModelConfig` 不再提交密钥，只显示服务端是否已配置。前端类型和 `backend/API.md` 同步更新。
8. **初始用途表**：`resume_selection`、`gap_fill`、`point_tagging`、`resume_gen`、`connection_test`；模型取现有的 `DEFAULT_MODEL` / `INSTRUCTOR_MODEL`（与各调用点现在的选择一致）；超时 45 秒，最多 2 次尝试，温度沿用各调用点现有的值。
9. **兼容**：`.env` 里已有的 `FLUXCV_API_KEY` 继续有效，无需迁移；取消的只是通过接口提交密钥和写 `.env` 两条路径。

