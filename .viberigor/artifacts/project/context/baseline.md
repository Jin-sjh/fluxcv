# 测试基线

记录日期：2026-12-17（阶段 7 归档 llm-provider-abstraction 后更新）　基于提交：`62bd62e`（PR #27 合并提交；测试运行于内容相同的分支提交 `f2861ed`）　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次以合并提交 `62bd62e` 的代码为准，替代 2026-12-17 的 resume-editor 基线（后端全量由 957 passed 增至 1242 passed、1 skipped）。阶段 4/5 期间出现的失败（适配层白名单、kimi-k2.6 旧断言、刷新字段类型、审查修复项）均已修复并补充回归测试，不列入已知失败；阶段 5 改动后的全量测试在最终代码上通过。

## 检查结果

项目没有的检查写“不适用”，有但没能运行的写明原因。

| 类别 | 命令 | 结果 | 备注 |
|---|---|---|---|
| 前端构建 | `cd frontend && npm run build` | 通过（2026-12-17 重放分支 `f2861ed`，树与合并提交 `62bd62e` 一致） | 生成包含 `/`、`/_not-found`、`/workspace`、`/workspace/resume` 的静态路由；构建会把 `frontend/dist` 换成静态导出，复测后须执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原；构建配置跳过类型与 Lint 检查 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 通过，退出码 0、0 错误（2026-12-17，分支 `f2861ed`） | 包含 provider 类型、连接测试 `results` 与弹窗/工作区改动 |
| 前端 Lint | `cd frontend && npm run lint` | 通过，退出码 0、0 错误、0 警告（2026-12-17，分支 `f2861ed`） | `✔ No ESLint warnings or errors` |
| 依赖安全审计 | `cd frontend && npm audit --omit=dev` | 未重跑（2026-12-12 记录 5 个漏洞：1 严重、3 高、1 中） | 涉及 `next`（≤16.3.0-preview.10，严重）、`postcss`、`nanoid`、`source-map-js`、`postcss-selector-parser`；本次未新增依赖；后端未做依赖审计（没有安装 pip-audit） |
| 后端 Lint 与类型检查 | 不适用 | — | 项目没有配置 |
| 后端单元与接口测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过，1242 passed、1 skipped（2026-12-17，提交 `f2861ed`/`62bd62e`，315.10s；重放分支复跑同为 1242 passed、1 skipped） | 覆盖特征测试、点库、模型配置、管理令牌、工作区 AI、resume、LLM 错误模型/厂商档案/适配器/网关/用量，以及本次新增的配置加载与刷新、本地免 Key 客户端、连接测试双模型与固定文案、业务模块无文本分类静态扫描；LLM 调用全部打桩或走本地免 Key 路径，`DATA_DIR` 与 `FLUXCV_ENV_FILE` 指向临时目录，不读写真实 `backend/.env` 与 `backend/data/`；1 skipped 为 Windows 不适用的 POSIX 文件权限位用例 |
| 集成测试 | 不适用 | — | 没有前后端联调自动化测试；接口级流程测试见 `tests/test_experience_structure.py`、`tests/test_resume_source_api.py`、`tests/test_llm_config_routes.py` 等；阶段 5 以临时 `FLUXCV_ENV_FILE`/`DATA_DIR` 启动两个隔离后端进程 A/B 与本机 mock OpenAI 端点完成跨进程刷新与连接测试联调，输出 `ALL E2E CHECKS PASSED`（证据见归档 `verification.md`） |
| 端到端测试 | 不适用 | — | 没有自动化 E2E；阶段 5 以隔离后端 + 本机 mock OpenAI 端点 + 静态前端在真实浏览器验证模型配置、本地免 Key 双模型测试、部分失败固定文案、密钥不回显与清除二次确认、工作区 AI 显示/隐藏，证据见归档 `verification.md` 的 QA 节 |
| 提交信息检查 | `sh tools/check-commit-msg.sh --range <任务起点>..HEAD` | 通过（2026-12-17，用 Git 自带 `D:\Git\bin\sh.exe` 运行 `--range b17f603..HEAD` 与 `--range origin/main..HEAD` 均退出码 0；`core.hooksPath=tools/git-hooks` 已启用） | 本任务与 PR #27 分支提交均符合 `<type>[(scope)][!]: <描述>`；项目没有 CI，本地 `commit-msg` hook 已放行提交 |
| CI | 不适用 | — | 项目没有配置 CI（无 `.github/workflows`） |

### 特征测试（`backend/tests/`）

固定既有行为，包括可能并非有意的行为。失败表示行为变了，先判断变化是否有意，再改测试。

| 测试 | 固定的行为 |
|---|---|
| `test_root_health`、`test_api_health` | `/health` 和 `/api/health` 返回 200、`status: healthy` |
| `test_profile_roundtrip`、`test_profile_is_written_to_data_dir` | `POST /api/profile/{id}` 后 `GET` 读回相同内容；写入 `DATA_DIR/user_<id>.json` |
| `test_unknown_profile_returns_empty_profile_not_404` | 不存在的用户返回 200 和空档案 |
| `test_experience_add_list_delete` | 新增经历返回生成的 ID，经历出现在列表和档案里；删除后再删返回 404 |
| `test_test_connection_without_key_reports_error` | 需要密钥的 provider 未配置 Key 时测试连接返回 200、`success: false`、`error: 未提供 API 密钥` |
| `test_get_config_does_not_expose_key` | `GET /api/config` 不返回 Key 本身，返回 `has_api_key` 与 `provider`、`requires_api_key`、`llm_available` |
| `test_experience_structure.py` | 抽取接口静态路由不被动态路由抢占、JSON 校验与 422、宽松清洗、错误分类 503/502 与不泄露、usage purpose=`experience_structuring`、本地免 Key 可调用 |
| `test_legacy_cleanup.py` | 旧接口路径返回 404、路由表无旧路径、9 个已删模块不可导入、5 个退役用途按未知用途拒绝且不记用量 |
| `test_workspace_ai_flow.py` | 点库 draft 点创建、PATCH 只改变化字段与版本递增、确认后 `confirmed`、`ai_edited_by_human` 来源、归档/保护/版本冲突 409 |
| `test_llm_call_sites.py` | 各业务用途经统一网关调用且 purpose 正确 |
| `test_llm_errors.py`、`test_llm_profiles.py`、`test_llm_adapter.py` | 四类 kind、12 个 cause 与可重试表、固定中文文案；7 个 provider 档案、主机识别与模型能力（温度策略、token 字段、`json_object`）；SDK 异常映射、`Retry-After`、温度单次回退、内容拦截/空回复、长度/内容过滤完成原因 |
| `test_llm_gateway.py` | 网关按 `cause.retryable` 重试、等待遵守 `retry_after` 且不越过总超时、同步/异步脱敏、用途默认值、用量明细与日志不含密钥 |
| `test_llm_usage.py` | 旧用量字段兼容、新字段、`summarize` 结构不变、本地价格表查找/缓存/非法与缺失、写入失败不影响业务、不含提示词/回答/密钥 |
| `test_config_loading.py`、`test_model_config_service.py` | 进程环境变量 > `.env` > 默认、同路径文件变化刷新、只处理新增/变更/删除键并按字段类型转换、非法 provider 告警忽略、删除键恢复默认；保存/清除同步运行时与基线并重置客户端 |
| `test_llm_service_provider.py`、`test_model_config_models.py` | 本地 provider 免 Key 时使用占位密钥建立/缓存客户端、需要密钥未配置抛 `LLMException`、非法 `FLUXCV_PROVIDER` 启动失败、请求模型 provider 校验固定文案 |
| `test_llm_config_routes.py` | `GET/POST/DELETE /api/config` 新字段与不回显密钥、provider 保存与清除后可用性、连接测试单模型/无 body 双模型/草稿双模型/部分失败/本地免 Key/固定错误文案/并发与用量行、入口刷新外部 `.env` |
| `test_resume_selection.py`、`test_experience_structure.py`、`test_gap_fill.py`、`test_llm_no_text_classification.py` | 业务错误映射按分类异常（503/502 与 `details.reason`）、未知异常脱敏归 `upstream_error`、本地免 Key 不返回 503；静态扫描禁止业务模块与路由按上游文本分类与 Key 预检查 |
| `test_resume_source.py`、`test_resume_export.py` | 简历源码生成、解析回读、纯文本剥离与净化转义（含 `::模块` 与纯文本行首记号）；导出 `markup` 在保存过源码时原样输出，否则由模块生成，`text` 从同一源码剥离；旧快照无 `markup` 可读；异常形状字段跳过 |
| `test_resume_source_api.py`、`test_resume_snapshot.py` | `GET/PUT /api/resumes/{user_id}/{resume_id}/source`、PUT 仅草稿（已投递/已淘汰 409 `RESUME_STATUS_CONFLICT` 且 `details.action=source`）、同步清空 `markup`、复制保留 `markup`、PATCH 不改 `markup`、权限与校验错误 |

## 已知失败

以后的运行里再出现这些失败，属于历史遗留，不算新增。

| 用例或检查 | 现象 | 原因（已知的话） | 处理计划 |
|---|---|---|---|
| 后端 `test_atomic_write_uses_restricted_temp_permissions` | 在 Windows 上被跳过 | 依赖 POSIX 文件权限位 | 非失败；在 POSIX 环境运行即可覆盖 |
| 依赖审计 | `npm audit --omit=dev` 历史记录 5 个漏洞（2026-12-12，本次未重跑） | 依赖版本较旧 | 记为后续任务（升级 Next.js 属于迁移，需单独评估） |
| 前端 Lint 警告 | 当前无（2026-12-17，0 错误 0 警告） | 原 2 个警告随旧页面删除消失 | 此后出现的警告按新增处理 |

## 覆盖缺口

- 前端没有自动化测试框架，页面/交互行为只能通过浏览器 QA 与后端流程测试证明；项目当前明确定位为不新增前端测试框架（`workspace-ai` design D8、`resume-editor` design D9、`llm-provider-abstraction` design D10），后续如引入需单独立项。
- 简历源码语法由后端 Python 与前端 TypeScript 各实现一份解析/生成规则，没有自动跨语言一致性测试；目前靠两侧各自单测与浏览器 QA 的黄金源码对照覆盖，后续修改语法需同步核对两侧。
- 真实上游 LLM 服务（OpenAI/Moonshot/DeepSeek/Ollama/vLLM）的网络错误、限流、额度与质量未纳入自动化测试；通过 SDK 异常模拟、本机 mock 端点与隔离联调覆盖协议行为。
- 浏览器 QA 依赖临时环境与本地隔离后端，未自动纳入 CI；跨浏览器、无障碍专项与真实上游 LLM 质量未覆盖。
- 前后端契约（路径、字段）没有自动校验；前端类型与后端模型靠人工同步。
- 依赖审计未纳入例行检查；后端无 pip-audit。
- 性能没有可重复基准；仅 `frontend build` 记录静态页体积。
