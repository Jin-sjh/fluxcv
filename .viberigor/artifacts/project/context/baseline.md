# 测试基线

记录日期：2026-12-17（阶段 7 归档 resume-editor 后更新）　基于提交：`6935dcb`（`feat/resume-editor` 代码提交；PR #26 合并提交 `89722a1`，其后仅文档与 PR 状态提交）　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次以分支 `feat/resume-editor` 的实际运行结果为准，替代 2026-12-16 基线。阶段 4 浏览器 QA 期间，并行执行段 26 未提交的改动曾在工作树上造成 8 项 `test_llm_gateway.py` 失败；这些失败已随并行提交修复，交付分支的完整全量测试为 957 passed、1 skipped，不列入已知失败。

## 检查结果

项目没有的检查写“不适用”，有但没能运行的写明原因。

| 类别 | 命令 | 结果 | 备注 |
|---|---|---|---|
| 前端构建 | `cd frontend && npm run build` | 通过（2026-12-17 阶段 5；分支前端文件与交付一致） | 生成包含 `/`、`/_not-found`、`/workspace`、`/workspace/resume` 的静态路由；构建会把 `frontend/dist` 换成静态导出，复测后须执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原；构建配置跳过类型与 Lint 检查 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 通过，退出码 0、0 错误（2026-12-17，分支 `feat/resume-editor`） | 包含新增 `/workspace/resume` 页面、源码解析与编辑组件 |
| 前端 Lint | `cd frontend && npm run lint` | 通过，退出码 0、0 错误、0 警告（2026-12-17，分支 `feat/resume-editor`） | `✔ No ESLint warnings or errors` |
| 依赖安全审计 | `cd frontend && npm audit --omit=dev` | 未重跑（2026-12-12 记录 5 个漏洞：1 严重、3 高、1 中） | 涉及 `next`（≤16.3.0-preview.10，严重）、`postcss`、`nanoid`、`source-map-js`、`postcss-selector-parser`；后端未做依赖审计（没有安装 pip-audit） |
| 后端 Lint 与类型检查 | 不适用 | — | 项目没有配置 |
| 后端单元与接口测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过，957 passed、1 skipped（2026-12-17，分支 `feat/resume-editor`，116.37s） | 覆盖特征测试、点库、模型配置、管理令牌、工作区 AI，以及本次新增的源码生成/解析、统一导出与 `source` 接口（`test_resume_source.py`、`test_resume_export.py`、`test_resume_source_api.py`、`test_resume_snapshot.py`）；resume 相关 8 个测试文件 392 passed；LLM 调用全部打桩或走无 Key 路径，`DATA_DIR` 指向临时目录，不读写 `backend/data/`；1 skipped 为 Windows 不适用的 POSIX 文件权限位用例 |
| 集成测试 | 不适用 | — | 没有前后端联调自动化测试；接口级流程测试见 `tests/test_experience_structure.py`、`tests/test_llm_call_sites.py`、`tests/test_workspace_ai_flow.py`、`tests/test_resume_source_api.py` |
| 端到端测试 | 不适用 | — | 没有自动化 E2E；浏览器 QA 在隔离数据副本、临时 `FLUXCV_ENV_FILE` 与无 LLM Key 的隔离后端下人工执行，证据记录于各变更 `verification.md` |
| 提交信息检查 | `sh tools/check-commit-msg.sh --range <任务起点>..HEAD` | 通过（2026-12-17 阶段 5 用 PowerShell 按同一正则核对 `bb0588f..HEAD`；本环境无 `sh`，未直接运行脚本） | PR #26 分支提交均符合 `<type>[(scope)][!]: <描述>`；项目没有 CI，本地 `commit-msg` hook 已放行提交 |
| CI | 不适用 | — | 项目没有配置 CI（无 `.github/workflows`） |

### 特征测试（`backend/tests/`）

固定既有行为，包括可能并非有意的行为。失败表示行为变了，先判断变化是否有意，再改测试。

| 测试 | 固定的行为 |
|---|---|
| `test_root_health`、`test_api_health` | `/health` 和 `/api/health` 返回 200、`status: healthy` |
| `test_profile_roundtrip`、`test_profile_is_written_to_data_dir` | `POST /api/profile/{id}` 后 `GET` 读回相同内容；写入 `DATA_DIR/user_<id>.json` |
| `test_unknown_profile_returns_empty_profile_not_404` | 不存在的用户返回 200 和空档案 |
| `test_experience_add_list_delete` | 新增经历返回生成的 ID，经历出现在列表和档案里；删除后再删返回 404 |
| `test_test_connection_without_key_reports_error` | 没有 Key 时测试连接返回 200、`success: false`、`error: 未提供 API 密钥` |
| `test_get_config_does_not_expose_key` | `GET /api/config` 只返回 `has_api_key`，不返回 Key 本身 |
| `test_experience_structure.py` | 抽取接口静态路由不被动态路由抢占、JSON 校验与 422、宽松清洗、错误分类 503/502 与不泄露、usage purpose=`experience_structuring` |
| `test_legacy_cleanup.py` | 旧接口路径返回 404、路由表无旧路径、9 个已删模块不可导入、5 个退役用途按未知用途拒绝且不记用量 |
| `test_workspace_ai_flow.py` | 点库 draft 点创建、PATCH 只改变化字段与版本递增、确认后 `confirmed`、`ai_edited_by_human` 来源、归档/保护/版本冲突 409 |
| `test_llm_call_sites.py` | 各业务用途经统一网关调用且 purpose 正确 |
| `test_llm_gateway.py` | 网关超时/重试/错误分类/用量记录与日志密钥脱敏 |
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

- 前端没有自动化测试框架，页面/交互行为只能通过浏览器 QA 与后端流程测试证明；项目当前明确定位为不新增前端测试框架（`workspace-ai` design D8、`resume-editor` design D9），后续如引入需单独立项。
- 简历源码语法由后端 Python 与前端 TypeScript 各实现一份解析/生成规则，没有自动跨语言一致性测试；目前靠两侧各自单测与浏览器 QA 的黄金源码对照覆盖，后续修改语法需同步核对两侧。
- 浏览器 QA 依赖临时环境与本地隔离后端，未自动纳入 CI；跨浏览器、无障碍专项与真实上游 LLM 质量未覆盖。
- 前后端契约（路径、字段）没有自动校验；前端类型与后端模型靠人工同步。
- 依赖审计未纳入例行检查；后端无 pip-audit。
- 性能没有可重复基准；仅 `frontend build` 记录静态页体积。
