# 测试基线

记录日期：2026-12-16（阶段 7 归档 legacy-cleanup 后更新）　基于提交：`refactor/legacy-cleanup` 分支头（PR #22）　环境：Windows 11 Pro；Python 3.12.10（`backend/venv`）；Node 24.22.1；Next.js 14.2.35

本次以实际运行结果为准，替代 2026-12-11/12 基线中已过期的前端失败记录；旧页面删除后 Lint 警告与旧接口测试一并移除。

## 检查结果

项目没有的检查写“不适用”，有但没能运行的写明原因。

| 类别 | 命令 | 结果 | 备注 |
|---|---|---|---|
| 前端构建 | `cd frontend && npm run build` | 通过（2026-12-16） | 只生成 3 个静态路由（`/`、`/_not-found`、`/workspace`），旧页面路由不再生成；构建会把 `frontend/dist` 换成静态导出，复测后须执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原；构建配置跳过类型与 Lint 检查 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 通过，退出码 0、0 错误（2026-12-16） | 历史残留 profile-panel 已删除、类型错误与 `src/lib` 旧版本问题已修复，旧基线中的 90/243 个错误已不存在 |
| 前端 Lint | `cd frontend && npm run lint` | 通过，退出码 0、0 错误、0 警告（2026-12-16） | 旧页面删除后原有 2 个 `react-hooks/exhaustive-deps` 警告随文件消失；旧基线中的 76 个错误已不存在 |
| 依赖安全审计 | `cd frontend && npm audit --omit=dev` | 未重跑（2026-12-12 记录 5 个漏洞：1 严重、3 高、1 中） | 涉及 `next`（≤16.3.0-preview.10，严重）、`postcss`、`nanoid`、`source-map-js`、`postcss-selector-parser`；后端未做依赖审计（没有安装 pip-audit） |
| 后端 Lint 与类型检查 | 不适用 | — | 项目没有配置 |
| 后端单元与接口测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过，977 passed、1 skipped（2026-12-16） | 覆盖特征测试、点库、模型配置、管理令牌、工作区 AI（`test_experience_structure.py`、`test_workspace_ai_flow.py`、`test_llm_call_sites.py` 等）；LLM 调用全部打桩、桩或走无 Key 路径，`DATA_DIR` 指向临时目录，不读写 `backend/data/`；1 skipped 为 Windows 不适用的 POSIX 文件权限位用例 |
| 集成测试 | 不适用 | — | 没有前后端联调自动化测试；接口级流程测试见 `tests/test_experience_structure.py`、`tests/test_llm_call_sites.py`、`tests/test_workspace_ai_flow.py` |
| 端到端测试 | 不适用 | — | 没有自动化 E2E；浏览器 QA 在临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩下人工执行并记录于各变更 `verification.md` |
| 提交信息检查 | `sh tools/check-commit-msg.sh --range 5866629..HEAD` | 通过（2026-12-16，`--range de98522..HEAD`） | 本克隆 `core.hooksPath` 未设置；项目没有 CI，需手工运行 |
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

## 已知失败

以后的运行里再出现这些失败，属于历史遗留，不算新增。

| 用例或检查 | 现象 | 原因（已知的话） | 处理计划 |
|---|---|---|---|
| 后端 `test_atomic_write_uses_restricted_temp_permissions` | 在 Windows 上被跳过 | 依赖 POSIX 文件权限位 | 非失败；在 POSIX 环境运行即可覆盖 |
| 依赖审计 | `npm audit --omit=dev` 历史记录 5 个漏洞（2026-12-12，本次未重跑） | 依赖版本较旧 | 记为后续任务（升级 Next.js 属于迁移，需单独评估） |
| 前端 Lint 警告 | 当前无（2026-12-16，0 错误 0 警告） | 原 2 个警告随旧页面删除消失 | 此后出现的警告按新增处理 |

## 覆盖缺口

- 前端没有自动化测试框架，页面/交互行为只能通过浏览器 QA 与后端流程测试证明；项目当前明确定位为不新增前端测试框架（`workspace-ai` design D8），后续如引入需单独立项。
- 浏览器 QA 依赖临时环境与本地桩，未自动纳入 CI；跨浏览器、无障碍专项与真实上游 LLM 质量未覆盖。
- 前后端契约（路径、字段）没有自动校验；前端类型与后端模型靠人工同步。
- 依赖审计未纳入例行检查；后端无 pip-audit。
- 性能没有可重复基准；仅 `frontend build` 记录静态页体积。
