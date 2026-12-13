# 测试基线

记录日期：2026-12-11，前端各项 2026-12-12 在恢复 `src/lib` 后复测　基于提交：a89706b（工作区另有新增的 `backend/tests/`）；前端复测基于 e955033 加 `src/lib` 恢复改动　环境：Windows 11 Pro；Python 3.12.10（`backend/venv`，fastapi 0.167.0、pydantic 2.14.4、openai 3.66.0）；Node 24.21.0、npm 12.2.3，Next.js 14.2.35（`npm ci` 按 `package-lock.json` 安装）

## 检查结果

项目没有的检查写“不适用”，有但没能运行的写明原因。

| 类别 | 命令 | 结果 | 备注 |
|---|---|---|---|
| 前端构建 | `cd frontend && npm run build` | 通过（2026-12-12） | `src/lib` 恢复前失败（缺 `@/lib/*`）。构建会把 `frontend/dist` 换成静态导出，复测后已还原；构建时忽略类型和 Lint 错误 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 失败，退出码 2，90 个错误 | 全部是语法错误，平均分布在未被引用的 `profile-panel-old.tsx`、`profile-panel-backup.tsx`、`profile-panel-test.tsx`（各 30 个）。有语法错误时 tsc 不做语义检查。恢复 `src/lib` 前后相同 |
| 前端类型检查（语义） | 用临时 tsconfig 继承 `frontend/tsconfig.json`，排除上述三个文件后运行 `tsc --noEmit -p <临时配置>` | 失败，243 个错误（2026-12-12） | 恢复 `src/lib` 前 75 个（其中 14 个找不到 `@/lib/*`）。恢复的是旧版本，与页面对不上（I-009）：TS2339 88、TS18047 56、TS2551 18、TS2322 17、TS7006 16、TS2554 16、TS2353 12、TS2345 12、其他 8。按文件：`resume/page.tsx` 75、`user-selector.tsx` 63、`chat/page.tsx` 42、`warehouse/page.tsx` 30、`onboarding/page.tsx` 25、`profile-panel.tsx` 6、`ui/calendar.tsx` 1、`lib/crypto.ts` 1 |
| 前端 Lint | `cd frontend && npm run lint` | 失败，退出码 1，76 个错误、3 个警告（2026-12-12） | 恢复 `src/lib` 前 36 个错误；新增 40 个全部是 `src/lib/api-client.ts` 的 `@typescript-eslint/no-explicit-any`。其余：`no-unused-vars` 32、`react-hooks/exhaustive-deps` 3、`no-explicit-any` 1；按文件 `chat/page.tsx` 14、`resume/page.tsx` 9、`components/ui` 下 5、`user-selector.tsx` 2、其余各 1 |
| 依赖安全审计 | `cd frontend && npm audit --omit=dev` | 5 个漏洞：1 严重、3 高、1 中 | 涉及 `next`（≤16.3.0-preview.10，严重）、`postcss`、`nanoid`、`source-map-js`、`postcss-selector-parser`。后端未做依赖审计（没有安装 pip-audit） |
| 后端 Lint 与类型检查 | 不适用 | — | 项目没有配置 |
| 后端单元与接口测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（Windows PowerShell 用 `backend\venv\Scripts\python -m pytest -q tests`） | 通过，111 个（2026-12-13 经历点库变更后：特征测试 11 个 + 点库 100 个） | 特征测试见下文；点库测试为 `test_point_library.py`、`test_point_api.py`、`test_point_migration.py`。LLM 调用全部打桩或无 Key，`DATA_DIR` 指向临时目录，不读写 `backend/data/` |
| 集成测试 | 不适用 | — | 没有前后端联调测试 |
| 端到端测试 | 不适用 | — | 没有；前端无法构建，也没做浏览器实测 |
| 提交信息检查 | `sh tools/check-commit-msg.sh --range 4dfd882..HEAD` | 通过 | 接入后的提交都符合格式 |
| CI | 不适用 | — | 项目没有 CI |

### 新增的特征测试（`backend/tests/`）

固定当前行为，包括可能并非有意的行为。失败表示行为变了，先判断变化是否有意，再改测试。

| 测试 | 固定的行为 |
|---|---|
| `test_root_health`、`test_api_health` | `/health` 和 `/api/health` 返回 200、`status: healthy` |
| `test_profile_roundtrip`、`test_profile_is_written_to_data_dir` | `POST /api/profile/{id}` 后 `GET` 读回相同内容；写入 `DATA_DIR/user_<id>.json`，结构为 `{user_id, user_profile: {basic_info, ...}}` |
| `test_unknown_profile_returns_empty_profile_not_404` | 不存在的用户返回 200 和空档案 |
| `test_experience_add_list_delete` | 新增经历返回生成的 ID，经历出现在列表和档案里；删除后再删返回 404 |
| `test_jd_analyze_without_llm_key_returns_empty_analysis` | 没有 Key 时 `/api/jd/analyze` 不报错，返回 200、空分析、分数 0 |
| `test_test_connection_without_key_reports_error` | 没有 Key 时测试连接返回 200、`success: false`、`error: 未提供 API 密钥` |
| `test_get_config_does_not_expose_key` | `GET /api/config` 只返回 `has_api_key`，不返回 Key 本身 |
| `test_resume_generate_falls_back_when_llm_unavailable` | 没有 Key 时 `/api/resume/generate` 返回 200 和规则兜底简历 |
| `test_resume_generate_maps_llm_json` | LLM 返回的 JSON 的经历、技能、匹配分、亮点原样映射到响应；`suggestions` 为 `["简历生成成功"]` |

## 已知失败

以后的运行里再出现这些失败，属于历史遗留，不算新增。

| 用例或检查 | 现象 | 原因（已知的话） | 处理计划 |
|---|---|---|---|
| 前端类型检查 | 三个 `profile-panel-*` 残留文件共 90 个语法错误 | 未被引用的残留文件 | 记为后续清理；是否删除由用户决定 |
| 前端类型检查（语义） | 243 个错误，分布见上表 | I-009（恢复的 `src/lib` 是旧版本）与原有类型错误 | PRD 重构时重做前端存储；新代码不得增加错误，修改到的文件顺带处理 |
| 前端 Lint | 76 个错误、3 个警告 | `api-client.ts` 的 any（40 个）和未使用变量为主 | 修改到相关文件时顺带处理，不单独开任务；新增代码不得引入新的 Lint 错误 |
| 依赖审计 | `next` 等 5 个漏洞 | 依赖版本较旧 | 记为后续任务（升级 Next.js 属于迁移，需单独评估） |

## 覆盖缺口

- 后端只覆盖了档案、经历、JD 分析的降级路径、简历生成（兜底与 LLM 映射）、模型配置的只读部分。没有覆盖：`/api/match/*`、`/api/gap/*`、`/api/experience/structure`、`/api/resume/evaluate`、整个优化会话（`/api/optimization/session/*`）、`POST /api/config` 改写 `.env`、`DELETE /api/profile/{id}`。
- `EnhancedMatcher` 的打分规则没有单独测试；语义打分恒为 0（I-002）没有用测试固定，避免把缺陷写成预期行为。
- LLM 真实输出的质量与格式稳定性没有任何验证。
- 前端完全没有测试；页面行为只能人工验证，且读写本地用户数据的功能受 I-009 影响很可能不可用。
- 前后端契约（路径、字段）没有自动校验；前端类型与后端模型靠人工同步。
- PRD 重构（经历点库）会替换档案与经历的大部分接口；上表的档案、经历测试是重构时“需保留的现有行为”的判断依据，被有意替换的行为在对应变更里写明。
