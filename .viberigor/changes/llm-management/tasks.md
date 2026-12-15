# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，看到失败再实现。所有测试打桩，不调用真实 LLM，不使用用户的 API Key，不读写 `backend/data/`（测试经 `conftest.py` 使用临时 `DATA_DIR`）。

## 1. 配置、脱敏与用量（纯模块）

- [ ] 1.1 用途表与配置校验
  - Files: `backend/app/services/llm_purposes.py`（新建）、`backend/app/config.py`、`backend/tests/test_llm_purposes.py`（新建）
  - Steps:
    - 先写测试：10 个用途都在表里；默认值与设计上表一致（超时、尝试次数、温度、模型来源）；环境变量覆盖只影响对应用途；超时 ≤ 0、尝试次数 < 1 加载时报错；未知用途报错。
    - 实现：pydantic 模型，`Field(gt=0)` 和 `Field(ge=1)`；读取 `LLM_PURPOSE_<名称>_<项>` 形式的环境变量覆盖。
  - Verify: `pytest -q tests/test_llm_purposes.py` 通过；全量测试通过

- [ ] 1.2 日志脱敏
  - Files: `backend/app/services/llm_redact.py`（新建）、`backend/tests/test_llm_redact.py`（新建）
  - Steps:
    - 先写测试：当前 `FLUXCV_API_KEY` 的值被替换为 `***`；`Bearer xxx` 和 `sk-...` 被替换；没有密钥时原样返回；不修改普通文字。
    - 实现 `redact(text) -> str`，读取当前设置里的密钥（调用时读取，不缓存）。
  - Verify: `pytest -q tests/test_llm_redact.py` 通过；全量测试通过
  - Depends on: 1.1

- [ ] 1.3 用量记录
  - Files: `backend/app/services/llm_usage.py`（新建）、`backend/tests/test_llm_usage.py`（新建）
  - Steps:
    - 先写测试（用 `tmp_path` 和 `monkeypatch` 替换 `settings.DATA_DIR`）：追加一行 JSON，字段齐全；路径在写入时读取 `settings.DATA_DIR`，目录不存在时创建；按用途汇总；写入失败只记日志、不抛出；记录里不含密钥（用 `redact` 之后的值）。
    - 实现：`record(...)`、`summarize(purpose=None)`；估算 token 按字数（中文按字符数）。
  - Verify: `pytest -q tests/test_llm_usage.py` 通过；全量测试通过
  - Depends on: 1.2

## 2. 网关

- [ ] 2.1 网关核心：结构化与纯文本调用
  - Files: `backend/app/services/llm_gateway.py`（新建）、`backend/tests/test_llm_gateway.py`（新建）
  - Steps:
    - 先写测试（替换 `llm_service.get_async_openai_client` 为假客户端，按调用时属性查找）：
      - 未配置密钥 → `not_configured`，没有请求；
      - 结构化：合法 JSON 解析为模型；空内容、非法 JSON、不符合模型 → `invalid_output`；
      - 重试：上游失败按用途的尝试次数重试，间隔 2、4 秒（替换 `asyncio.sleep` 计时）；
      - 总超时：超过用途超时被取消，分类 `timeout`，不再重试；
      - 纯文本：温度、`max_tokens`、`json_mode` 按参数传给客户端；
      - 每次调用写一条用量（成功、超时、失败各一条）；
      - 日志经过 `redact`：上游错误含测试密钥时日志里没有它（`caplog`）；
      - 客户端创建时 `max_retries=0`。
    - 实现 `structured`、`text`、`text_sync`（`client.with_options(timeout=...)`），以及内部的统一执行器（超时、重试、分类、用量写入放在 `try/finally`，`outcome` 包括 `cancelled`）。
  - Verify: `pytest -q tests/test_llm_gateway.py` 通过；全量测试通过
  - Depends on: 1.1、1.2、1.3

- [ ] 2.2 连接测试
  - Files: `backend/app/services/llm_gateway.py`、`backend/tests/test_llm_gateway.py`
  - Steps:
    - 先写测试：`check_connection` 使用 `connection_test` 用途（30 秒、1 次、温度 0、`max_tokens=10`）；成功返回回答；失败返回分类；没有密钥时分类为 `not_configured`。
    - 实现 `check_connection`。
  - Verify: `pytest -q tests/test_llm_gateway.py -k connection` 通过；全量测试通过
  - Depends on: 2.1

## 3. 迁移调用点

- [ ] 3.1 `call_llm` 改为网关的薄包装
  - Files: `backend/app/modules/resume_selection/llm.py`、`backend/tests/test_resume_selection.py`（只读，不改）
  - Steps:
    - 不改测试。先确认现有的 `call_llm` 相关测试（包括 patch `create_instructor_response_async` 的那些）在改之前全部通过。
    - 实现：`call_llm` 通过网关调用，用途分别为 `resume_selection`（选点）和 `gap_fill`（gap-fill 调用时传入）；保留模块级的 `create_instructor_response_async` 导入名，保留签名和错误码映射。
  - Verify: `pytest -q tests/test_resume_selection.py tests/test_gap_fill.py` 全部通过；全量测试通过
  - Depends on: 2.2

- [ ] 3.2 结构化调用点迁移
  - Files: `backend/app/modules/data_entry/experience_service.py`、`backend/app/modules/resume_gen/gap_filler.py`、`backend/app/modules/resume_gen/jd_parser.py`（删除同步 `parse`）
  - Steps:
    - 先确认这些调用点的现有测试通过（`test_characterization.py` 等）。
    - 逐个替换为 `structured`，用途与温度按设计（`experience_structuring`、`gap_star`、`jd_analysis`，温度 0.2）。
  - Verify: 相关测试通过；全量测试通过
  - Depends on: 3.1

- [ ] 3.3 纯文本与同步调用点迁移
  - Files: `backend/app/modules/resume_gen/enhanced_matcher.py`、`backend/app/modules/resume_gen/generator.py`、`backend/app/routes/optimization.py`（三处，并删除第 13 行的导入）
  - Steps:
    - `enhanced_matcher._calculate_semantic_score` 改用 `text_sync`（`semantic_match`，温度 0.1），签名不变；
    - `generator.py` 的纯文本生成改用 `text`（`resume_tailor`，温度 0.3，`json_mode`）；
    - `optimization.py` 三处改用 `text`（`optimization`；温度 0.3、0.5、0.3；第一、三处 `json_mode`）。
  - Verify: `pytest -q tests/test_characterization.py` 通过（包括 generate 路由的 match_score 断言）；全量测试通过
  - Depends on: 3.2

## 4. 配置接口与前端

- [ ] 4.1 配置接口与模型
  - Files: `backend/app/routes/config.py`、`backend/app/models/common.py`、`backend/app/models/__init__.py`、`backend/tests/test_llm_config_routes.py`（新建）
  - Steps:
    - 先写测试：`POST /api/config` 忽略 `api_key`，不改写 `.env` 的密钥行，不写 `base_url`（只读）；`POST /api/test-connection` 忽略 `api_key`、`base_url`、`model`；没有服务端密钥时返回"未提供 API 密钥"；`GET /api/config` 只有 `has_api_key` 布尔值，不回显密钥。
    - 实现：删除模型中的 `api_key`、`base_url`、`model` 字段（测试连接），路由改用 `check_connection`；保留"未提供 API 密钥"文字。
  - Verify: `pytest -q tests/test_llm_config_routes.py` 通过；`pytest -q tests/test_characterization.py` 通过；全量测试通过
  - Depends on: 2.2

- [ ] 4.2 前端
  - Files: `frontend/src/components/model-config-modal.tsx`、`frontend/src/hooks/useModelConfig.ts`、`frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`
  - Steps:
    - 删除密钥输入框和提交字段；只显示服务端是否已配置（`has_api_key`）；测试按钮只测服务端配置；保存配置不再提交 `base_url`（只读）。
    - 同步类型与 api-client。
  - Verify: 前端的类型检查和构建（`npm run build` 或项目现有脚本，执行前确认命令）；手工检查弹窗（checkpoint 3）
  - Depends on: 4.1

## 5. 清理与文档

- [ ] 5.1 删除无调用方的旧方法
  - Files: `backend/app/services/llm_service.py`、`backend/app/services/__init__.py`
  - Steps:
    - 删除前用 grep 再次确认 `generate_stream`、`generate_async`、`generate_json`、`generate_json_async` 无调用方；
    - 删除这些方法和 `create_instructor_response_async` 的重试循环、`fallback` 参数；导出只保留网关四个函数和 `reset_clients`。
  - Verify: `grep -rn "generate_stream\|generate_json\|generate_async\|fallback=" backend/app` 无结果；全量测试通过
  - Depends on: 3.3、4.1

- [ ] 5.2 直接客户端检查、`.gitignore`、API 文档
  - Files: `.gitignore`、`backend/API.md`、`backend/tests/test_llm_gateway.py`（增加检查）
  - Steps:
    - 增加一个测试：扫描 `backend/app`，除网关和 `llm_service.py` 外没有 `OpenAI(`、`AsyncOpenAI(`、`chat.completions`；
    - `.gitignore` 忽略 `backend/data/llm_usage.jsonl`；
    - `backend/API.md` 更新配置接口、连接测试的说明，新增用途表和用量文件说明。
  - Verify: 新增的检查测试通过；`git check-ignore backend/data/llm_usage.jsonl` 有输出；全量测试通过
  - Depends on: 5.1
  - **检查点 3**：配置接口和前端改完后，手工检查 `GET`/`POST` 配置和弹窗，结果给用户看。
  - No test needed for the .gitignore line alone; covered by the check-ignore command above.

- [ ] 5.3 冒烟（只用打桩，不用真实 LLM）
  - Files: 无（只运行）
  - Steps:
    - 在临时目录的演示数据副本上起真实服务，LLM 换成打桩；
    - 调用配置读取、选点（打桩）、连接测试（打桩）；读返回；检查用量文件只追加了预期的行；
    - 确认 `git status --short backend/data` 为空；只停止自己起的服务进程（按 pid）。
  - Verify: 上述结果记录到 verification.md；全量测试通过
  - Depends on: 5.2
  - No test needed: 运行检查，不新增代码
