# Design

## Context

- 现在的调用路径分 4 类（2026-12-15 查代码）：
  1. **结构化输出、异步**：`resume_selection/llm.py` 的 `call_llm`（45 秒超时、2 次尝试、错误包装）；`services/llm_service.py` 的 `create_instructor_response_async`（3 次循环、间隔 2 和 4 秒、`fallback` 参数、无总超时）。调用方：`resume_selection/service.py` 三次、`gap_fill/service.py` 两次（经 `call_llm`）、`data_entry/experience_service.py`（STAR 结构化）、`resume_gen/gap_filler.py`、`resume_gen/jd_parser.py` 的 `parse_async`。
  2. **纯文本、异步，直接用原始客户端，无超时无重试无用量**：`routes/optimization.py` 三处（277、503、656 行）、`resume_gen/generator.py` 一处（143 行）。
  3. **同步**：`resume_gen/jd_parser.py` 的同步 `parse`（无调用方）；`resume_gen/enhanced_matcher.py` 的 `_calculate_semantic_score`（166–181 行，`get_llm_client().generate`，1 次、无超时）。它被同步的 `EnhancedMatcher.match_experiences` 调用，后者被同步的 `Matcher`（`matcher.py:36`）和 async 的 `generator.py:84` 调用。调用链：`routes/resume_gen/match.py:25`（async）→ `matcher.py` → `match_experiences`（同步）→ `_calculate_semantic_score`。
  4. **连接测试**：`routes/config.py` 的 `test_api_connection` 直接建 `AsyncOpenAI`，30 秒、1 次、温度 0、`max_tokens=10`。
- 无调用方的旧代码：`OpenAICompatibleClient.generate_stream`、`generate_async`、`generate_json`、`generate_json_async`；同步的 `JDParser.parse`。
- 配置：`config.py` 只有 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`。`routes/config.py` 的 `POST /config` 把它们写进 `.env`，并且没有鉴权、CORS 全开（已知问题 I-003）。
- 测试：`tests/test_resume_selection.py`、`tests/test_gap_fill.py`、`tests/test_characterization.py` 会 patch `app.services.llm_service.get_async_openai_client`、`app.modules.resume_selection.llm.create_instructor_response_async` 等名字；`tests/conftest.py` 导入 `reset_clients`。现有测试不改，所以这些名字要保留。
- 项目规则：改 `/api` 契约要同步前端类型、api-client 和 `backend/API.md`。

## Goals / Non-Goals

**Goals:**
- 所有大模型调用经过 `app/services/llm_gateway.py`；超时、重试、错误分类、用量记录都在这里。
- 用途配置集中一处；每个用途的模型、超时、尝试次数、温度有默认值。
- 密钥只从服务端环境变量读取，接口、日志、用量记录都不出现密钥。
- 现有接口的请求、响应、错误码和现有测试保持不变。

**Non-Goals:**
- 不做批量任务调度，不跑真实 LLM，不换模型，不做流式输出。
- 不改任何业务的提示词和输出模型。
- 不把同步的匹配链改成异步。

## Impact Analysis

- **Direct changes**:
  - 新增 `backend/app/services/llm_gateway.py`：统一入口（`structured`、`text`、`text_sync`、`check_connection`）。
  - 新增 `backend/app/services/llm_usage.py`：用量记录（追加 JSONL）和按用途汇总。
  - 新增 `backend/app/services/llm_purposes.py`：用途表（默认值，可被环境变量覆盖；用 pydantic `Field(gt=0)`、`Field(ge=1)` 校验）。
  - 修改 `backend/app/services/llm_service.py`：`create_instructor_response*`、`generate*` 只作为网关内部实现；删除重试循环和 `fallback` 参数；删除无调用方的 `generate_stream`、`generate_async`、`generate_json`、`generate_json_async`；客户端创建时 `max_retries=0`。
  - 修改 `backend/app/services/__init__.py`：导出网关的四个函数，并保留 `reset_clients`。
  - 修改 `backend/app/modules/resume_selection/llm.py`：`call_llm` 变成对网关的薄包装；保留 `create_instructor_response_async` 的模块级导入名（测试 patch 它）；保留签名和错误码。
  - 修改调用点：`data_entry/experience_service.py`、`resume_gen/gap_filler.py`、`resume_gen/jd_parser.py`（异步保留，同步 `parse` 删除）、`resume_gen/enhanced_matcher.py`（`_calculate_semantic_score` 改用 `text_sync`，签名不变）、`resume_gen/generator.py`、`routes/optimization.py`（三处，并删除第 13 行对 `get_async_openai_client` 的导入）、`routes/config.py`（连接测试和保存配置）。
  - 修改 `backend/app/config.py`：读取用途表的环境变量覆盖。
  - 修改 `backend/app/models/common.py`：`ModelConfigRequest` 去掉 `api_key`；`TestConnectionRequest` 去掉 `api_key`、`base_url`、`model`。`backend/app/models/__init__.py` 只跟随字段变化。
  - 修改 `.gitignore`：忽略 `backend/data/llm_usage.jsonl`。
  - 前端：`components/model-config-modal.tsx`、`hooks/useModelConfig.ts`、`types/index.ts`、`lib/api-client.ts`（删除密钥字段，显示布尔状态）。`app/resume/page.tsx` 调用测试连接但不发请求体，不受影响。
  - 测试：新增 `tests/test_llm_gateway.py`、`tests/test_llm_usage.py`；`tests/conftest.py` 增加网络守卫；`tests/test_characterization.py` 中涉及配置提交的用例按新契约调整（见 Compatibility）。
  - 文档：`backend/API.md` 更新配置接口和连接测试。
- **Upstream / downstream and interfaces**:
  - 对外接口：`POST /api/config` 请求体去掉 `api_key`（以及 `base_url` 写入，见决定 6 和 Open Questions）；`GET /api/config` 的 `has_api_key` 保留；`POST /api/test-connection` 请求体去掉 `api_key`、`base_url`、`model`，只测服务端配置。
  - 业务接口（resume-selection、gap-fill、resume-gen、optimization、data-entry）的请求、响应、错误码不变。
- **Existing data and state**:
  - `.env` 格式不变；已有的 `FLUXCV_API_KEY` 继续读取。
  - 新增用量文件 `DATA_DIR/llm_usage.jsonl`（只追加）。

## Decisions

1. **统一入口的形状**：
   - `structured(purpose, response_model, messages, *, temperature=None, max_tokens=None)`（异步）；
   - `text(purpose, messages, *, temperature=None, max_tokens=None, json_mode=False)`（异步）；
   - `text_sync(purpose, messages, *, temperature=None, json_mode=False)`（同步）；
   - `check_connection(purpose)`（异步，给连接测试用）。
   温度、`max_tokens`、`json_mode` 是每次调用的参数，用途表只放默认值（同一用途内温度可能不同，如 optimization 的 0.3 和 0.5）。流式没有调用方，不做。

2. **同步路径保持同步**：`_calculate_semantic_score` 改为调用 `text_sync`，`match_experiences` 和 `Matcher` 的签名不变。理由：本变更要求现有行为不变；把匹配链改成异步会牵动 `Matcher` 和 `generator.py`，超出范围。阻塞事件循环是原有问题，在风险里记录。

3. **用途表（10 个，偏离已确认决定 8，已确认）**：`resume_selection`、`gap_fill`、`point_tagging`（为标签第二步预留，本变更不调用）、`experience_structuring`、`jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization`、`connection_test`。

   模型：结构化输出取 `INSTRUCTOR_MODEL`，纯文本和连接测试取 `DEFAULT_MODEL`。

   超时和尝试次数（已确认）：按各用途现在的实际行为设定，不统一：

   | 用途 | 现在的超时 / 尝试 | 设计的默认 |
   |---|---|---|
   | `resume_selection` | 45 秒 / 2 次 | 45 秒 / 2 次 |
   | `gap_fill` | 45 秒 / 2 次 | 45 秒 / 2 次 |
   | `point_tagging` | 无（新用途） | 120 秒 / 2 次 |
   | `experience_structuring` | 无总超时 / 3 次 | 120 秒 / 3 次 |
   | `jd_analysis` | 无总超时 / 3 次 | 120 秒 / 3 次 |
   | `gap_star` | 无总超时 / 3 次 | 120 秒 / 3 次 |
   | `semantic_match` | 无 / 1 次（同步） | 45 秒 / 1 次 |
   | `resume_tailor` | 无 / 1 次 | 120 秒 / 1 次 |
   | `optimization` | 无 / 1 次（三处） | 120 秒 / 1 次 |
   | `connection_test` | 30 秒 / 1 次 | 30 秒 / 1 次 |

   温度（逐个对照代码，0.7 只在未使用的旧方法里出现，不用）：`resume_selection` 0.2（默认）、`gap_fill` 0.2、`experience_structuring` 0.2、`gap_star` 0.2、`jd_analysis` 0.2、`semantic_match` 0.1、`resume_tailor` 0.3 且 `json_mode`、`optimization` 0.3 / 0.5 / 0.3（第一、三处 `json_mode`）、`connection_test` 0 且 `max_tokens=10`。

4. **重试只在网关一层**：`create_instructor_response_async` 的循环删除，由网关统一重试，间隔沿用 2 秒、4 秒（写在网关里，不进用途表）。创建 SDK 客户端时设 `max_retries=0`，使"尝试次数"由网关说了算，不与 SDK 自己的重试叠加。`fallback` 删除（无调用方）。

5. **失败分类与日志脱敏**：网关抛出 `LLMException` 的子分类：`not_configured`、`timeout`、`upstream_error`、`invalid_output`。映射到业务错误码的工作留给 `call_llm`（保持它的错误码）。原始上游文字只写日志，不进异常的 `details`。**网关的所有日志经过脱敏**：把 `FLUXCV_API_KEY` 的值，以及形如 `Bearer xxx`、`sk-...` 的串，替换成 `***`。现在 `call_llm` 直接记录原始异常，可能含密钥，所以网关的日志路径统一经过这个脱敏。

6. **密钥与 base_url**：
   - 只读 `settings.FLUXCV_API_KEY`。`POST /api/config` 删除请求体里的 `api_key`，不再写入 `.env` 的密钥行；`.env` 里已有的密钥行原样保留。
   - **base_url（已确认：改为只读）**：`POST /api/config` 没有鉴权，且能写入 `base_url`，之后网关会把服务端密钥发给这个地址。只删 `api_key` 关不住这条路径。推荐：`POST /api/config` 不再写入 `base_url`（只读）。
   - `POST /api/test-connection` 删除 `base_url` 和 `model`，只测服务端配置，这样就关闭了"请求带密钥和地址"的路径。

7. **用量记录**：每次调用（成功或失败）追加一行 JSON：`{time, purpose, model, attempts, outcome, prompt_tokens, completion_tokens, tokens_estimated}`。写入放在 `try/finally` 中，超时（`asyncio.wait_for` 取消协程）和异常都会写一行；`outcome` 为 `ok`、`timeout`、`cancelled`、`upstream_error`、`invalid_output`、`not_configured` 之一。token 来自响应的 `usage`，没有时按字数估算，`tokens_estimated=true`。路径在写入时读取 `settings.DATA_DIR`，并 `mkdir(parents=True, exist_ok=True)`。写入失败只记日志，不影响业务结果。

8. **连接测试**：走网关的 `check_connection`，用途 `connection_test`，30 秒、1 次尝试、温度 0、`max_tokens=10`，与现在一致。`routes/config.py` 保留"未提供 API 密钥"这句文字（测试断言它）。错误文字的映射（401、404、超时等）留在路由里。

9. **删除无调用方的代码**：`generate_stream`、`generate_async`、`generate_json`、`generate_json_async`，以及同步的 `JDParser.parse`。删除前已全仓库搜索确认无调用方。

10. **对外导出**：`app/services/__init__.py` 导出网关的四个函数，并保留 `reset_clients`（`tests/conftest.py:36` 导入它）。`get_*_client` 只在网关内部使用，不再导出。`routes/optimization.py:13` 的导入随迁移删除。

11. **测试兼容**：
    - 网关在调用时通过模块属性查找客户端（`llm_service.get_async_openai_client()`），不在导入时绑定，所以现有测试的 patch 仍然生效。
    - `resume_selection/llm.py` 保留 `create_instructor_response_async` 的模块级导入名，`call_llm` 通过它调用（它是网关内部的实现入口）。
    - `tests/conftest.py` 增加 autouse 守卫：测试里如果真的发起网络连接，直接失败。
    - 现有测试不修改，除了 `test_characterization.py` 中涉及配置提交的用例（它们按新契约调整，已在 Compatibility 中列出）。

12. **`text_sync` 的超时**：用 `client.with_options(timeout=45)` 设置请求超时（`asyncio.wait_for` 对同步调用无效）；消息结构保持 `[system, user]`。

## Compatibility

- 业务接口的请求、响应、错误码、测试断言不变。`call_llm` 的签名不变。
- 超时和尝试次数：各用途保持现在的实际行为；原来无总超时的几处会被加上上限（上表），这是对单次调用可见的变化，已确认。
- 配置接口的契约变化：`POST /api/config` 请求体去掉 `api_key`（以及 base_url 写入，待确认）；`POST /api/test-connection` 去掉 `api_key`、`base_url`、`model`。`GET /api/config` 不变。
- 测试：`test_characterization.py` 的连接测试只 POST `{"model": ...}`，额外字段被 pydantic 忽略，可以保留；"未提供 API 密钥"的断言保持成立。没有测试提交 `POST /api/config`。
- 旧部署：`.env` 不变，服务端行为不变。

## Regression Scope

- 所有调用点的现有测试：`test_resume_selection.py`、`test_gap_fill.py`、`test_characterization.py`（配置、连接测试、generate 路由 match_score 的断言）、`resume_gen` 相关测试。
- 手工检查：`GET /api/config`、`POST /api/config`、模型配置弹窗（只读状态、保存、测试按钮）。
- 全量测试 `pytest -q tests`（当前 658 passed）。

## Rollback

- 代码层面回退提交即可。没有数据迁移，`.env` 格式不变。
- 用量文件 `llm_usage.jsonl` 回退后保留，旧代码不读它；可手动删除。
- 前端先回退、后端没回退：前端提交的 `api_key` 会被忽略，无影响。

## Checkpoints

1. 网关、用途表和脱敏完成、调用点迁移前：确认网关签名、用途表和超时数值。
2. 业务调用点迁移完成后、改配置接口前：全量测试通过，业务行为不变。
3. 配置接口和前端改完后：`GET`/`POST` 配置和弹窗的手工检查结果给用户看。

## Risks / Trade-offs

- [同步路径阻塞事件循环] → 保留原状（决定 2），记为已知问题，后续单独处理。
- [现有无总超时的调用被加上上限] → 上表按各用途设 120 秒，比 SDK 默认（约 600 秒/次）更紧，对单次调用是可见变化；已确认。
- [`max_retries=0` 去掉了 SDK 的隐式重试] → 偶发网络抖动更容易失败，但尝试次数变得可控；记为有意的收紧。
- [同步路径的 `time.sleep(2)`] → `semantic_match` 只 1 次，没有 sleep。
- [日志泄漏密钥] → 决定 5 的脱敏，测试用 `caplog` 断言测试密钥不出现在日志中。
- [用量估算不准] → 标注 `tokens_estimated`，文档写明只用于看大致花费。
- [删除 `fallback` 导致行为变化] → 已核实无调用方；测试覆盖"上游失败时抛出分类异常而不是返回 fallback"。
- [前端和后端不同步] → 同一个变更一起发布；checkpoint 3 手工检查。
- [`.gitignore` 漏掉用量文件] → 决定里已加入忽略规则。

## Decisions Confirmed（2026-12-15 用户确认）

1. 用途表 10 个（偏离提案决定 8，已确认）。
2. 超时和尝试次数按上表保持各用途现在的实际行为（结构化和长生成 120 秒，`resume_selection`、`gap_fill` 45 秒 2 次，连接测试 30 秒 1 次）。
3. `POST /api/config` 的 `base_url` 改为只读，不再写入。
4. 删除 `generate_stream`、`generate_async`、`generate_json`、`generate_json_async` 和同步的 `JDParser.parse`。
