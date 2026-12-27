# 测试基线

记录日期：2026-12-25（归档 ai-enhancement-single-window 后更新）　基于提交：`d0a81b4`

本次更新（执行段 49 归档 resume-form-semantic-fields）：**纯前端交付**——后端零改动（`99c1865..00314b6` 本任务仅改 `frontend/src/components/resume-form-editor.tsx` 与 `.viberigor/specs/resume-editor/spec.md`），组件 props/handle 与源码语法、数据模型均不变；编辑模式按模块类型渲染语义字段表单：`education` 显示「学校／专业／学历／时间」、六类经历模块显示「组织／项目／角色／时间」，固定全显示、缺失为空、空值不写回源码、按模板顺序写回，模板字段裸 key 不再暴露；条目抬头按非空模板字段「 · 」拼接（全空回退「教育经历条目 N／经历条目 N」）；模板外字段（`logo`/`tags`/`city`/自定义 key）收进默认折叠「其他字段」且可增删改，学校标签与 Logo 控件保留；非模板模块、只读快照、快捷插入、参考案例、样式工具栏与 A4 预览不变。前端 `npx tsc --noEmit`、`npm run lint`、`npm run build` 在 `67895d3` 实测 0 错；Playwright（msedge headless，隔离后端 8129 + 静态服务 8130）主路径 27/27、边界路径 12/12、审查修复专项 11/11 断言通过（0 pageerror、0 console warning/error），`frontend/dist` 已还原 0 行改动；提交信息检查 `tools/check-commit-msg.sh --range 99c1865..HEAD` 通过；审查修复提交 `5e6f317` 已纳入归档 `verification.md`。证据见归档 `2026-12-24-resume-form-semantic-fields/verification.md`。后端 `pytest -q tests` 沿用 `fdb01cb` 的 1476 passed、1 skipped。　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次更新（执行段 50 归档 workspace-ux-improvements）：**纯前端交付**——后端零改动（`8137dfb..fdb01cb` 无 backend 文件），API 契约不变；工作区居中模态框放大到 `max-w-[1280px] max-h-[94vh]`；项目点库新增「全部 / 六类型」计数标签与项目名/组织/角色关键词 AND 筛选（含空态与「清除筛选」，不影响摘要统计、已选、归档与展开态）；导出面板为每份快照新增「导出 PDF (.pdf)」，复用 `format=markup` 解析结果渲染 A4 `ResumePreview` 并触发浏览器打印另存 PDF（零新增依赖、零后端接口）；AI 增强默认进入「JD 诊断」工作台，匹配结果展示诊断概览（已覆盖/未覆盖/推荐点/覆盖率）、绿色已覆盖与红色未覆盖要求分组及紧凑建议卡，四个原子能力与「去确认」跳转保持原样。前端 tsc/lint/build 在审查修复后的代码上实测 0 错；隔离 Playwright QA 47/47 断言通过（0 pageerror、0 console warning/error，含 `page.pdf()` 3 页 A4 输出与取消打印恢复），证据见归档 `2026-12-24-workspace-ux-improvements/verification.md`；后端 `pytest -q tests` 在 `fdb01cb` 实跑 1476 passed、1 skipped（484.20s）。　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次以提交 `8bfd0a7` 为准（相对上次基线 `0e4aed3`，执行段 44 交付了「简历信息库整合折叠面板」：抽屉内「总览/档案/录入/手动选点」四 tab 合并为单一折叠面板（摘要条、档案区、项目卡、归档区、已选粘性条），点行新增就地编辑/状态机操作/版本历史与回滚，归档区提供恢复与二次确认彻底删除，项目提供编辑与空项目删除，`?tab=` 四键降级为区段锚点（URL 同步收窄为一级入口与收起）。**纯前端交付**：后端零改动（`14ca91c..HEAD` 无 backend 文件），API 契约不变；行为变化仅在 UI 结构与地址栏 `tab` 语义。前端检查采用审查修复提交 `4d118c5` 上的 lint/tsc/build 与隔离浏览器 QA 46 项，证据出处为归档 `2026-12-22-unified-library-panel/verification.md`；后端检查沿用 `30cd832` 后的 1355 passed、1 skipped（执行段 44 阶段 5 复跑持平）。上一次基线交付的旧经历链路移除（`0e4aed3`）与用户登录体系（`cd3430c`）仍成立，见对应归档 `verification.md`。

## 检查结果

项目没有的检查写“不适用”，有但没能运行的写明原因。

本次更新（执行段 57 归档 ai-enhancement-unified-input，基于提交 `ac1d099`）：**纯前端交付**——后端零改动，API 契约、`types/index.ts`、`api-client.ts` 与 localStorage 键不变；AI 增强主窗口改为左侧对话 + 唯一统一输入框/快捷按钮、右侧处理结果区，移除右侧「结果与功能」重复栏与切换冲突弹窗/清空逻辑；四个处理面板不再自带任务输入框（JD 无文本域、缺口无需求/JD/回答输入、AI 入口下完整/单条导入无原文与标题输入、草稿无新增输入），功能内继续输入统一走同一输入框（JD 自动重匹配、缺口需求/多轮回答且失败原文回填、完整导入上限 100000、单条/其余 10000、缺口回答 2000；信息库入口内联导入保持原文本域/标题）；四个处理面板切换与工作区一级入口切换/收起展开均状态冻结保留，一级入口按 `navTab` 记录并恢复滚动位置，普通点击入口不强制锚点定位（深链/去选择/带入选点仍定位），`LibraryPanel` 锚点副作用只在 `anchorNonce` 变化时执行。新增纯函数 `ai-composer.ts` 5 条断言，既有 4 个纯函数测试 34 条，共 39 passed；隔离 Playwright `qa.py` 84 checks passed / 0 failed（0 非预期 pageerror/console.error，覆盖单输入、四面板无任务输入、上下文路由、失败回填、状态冻结、滚动恢复、收起展开、未识别点选、改选、无 AI 回退与 900px 窄屏）；`npx tsc --noEmit`、`npm run lint`、`npm run build` 0 错，`frontend/dist` 已还原 0 行改动；提交信息检查 `ac1d099..HEAD` 通过；三份正式规格已同步（`workspace-ai` 12 条需求、`resume-import` 20 条需求、`resume-library` 同步滚动冻结）并更新 `domain-model.md`；证据见归档 `2026-12-27-ai-enhancement-unified-input/verification.md`。后端 `pytest -q tests` 沿用 `b078dd2` 的 1484 passed、1 skipped。　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次更新（执行段 58 归档 ai-composer-attachment-upload，基于提交 `2ca0a30`）：**纯前端交付**——后端零改动，`POST /api/import/{user_id}/extract` 契约与校验、`types/index.ts`、`api-client.ts` 与 localStorage 键不变；AI 增强统一输入框操作行新增回形针「添加附件」（隐藏 file input `accept=".md,.txt,.pdf,.docx"`），复用 `validateImportFile` 与 `extractImportFile`，选文件即提取并写入共享 `importState.text/filename/title`（默认标题取文件名去扩展名）、切回完整导入模式并进入导入面板，追加用户附件消息与系统提示，不隐式保存/抽取；读取中按钮禁用并显示「读取中…」，非法类型/>5 MB/空文件/后端失败只在统一输入框下方显示固定中文错误，不切面板、不改 `importState`、不建快照；AI 增强入口完整导入面板移除「选择文件」按钮与隐藏 file input，信息库内联导入保留原文本域/标题/选择文件并共享同一 `importState`；`ResumeImportPanel` 支持受控 `mode` 且完整/单条两块 `hidden` 常驻，切换模式保留单条导入原文与预览。纯函数测试 39 passed（`ai-composer` 5 含附件占位断言 + 既有 34）；隔离 Playwright `s58-qa/qa.py` 54 checks passed / 0 failed（0 非预期 pageerror/console.error，覆盖附件按钮/accept、读取中、自动进入完整导入与原文/标题/消息、不隐式保存抽取、随后保存抽取成功、单条模式状态保留、非法扩展名/>5 MB/空文件/后端失败不改状态、信息库入口保留且上传可用、文本意图确认/取消、附件错误清空、900px 窄屏、无 AI 隐藏）；上一任务 `s55-qa/qa.py` 回归 84 checks passed / 0 failed；`npx tsc --noEmit`、`npm run lint`、`npm run build` 0 错，`frontend/dist` 已还原 0 行改动；提交信息检查 `2ca0a30..HEAD` 通过；`workspace-ai` 与 `resume-import` 正式规格已同步并更新 `domain-model.md`「AI 增强」；证据见归档 `2026-12-27-ai-composer-attachment-upload/verification.md`。后端 `pytest -q tests` 沿用 `b078dd2` 的 1484 passed、1 skipped。　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次更新（执行段 53 归档 ai-enhancement-single-window）：**纯前端交付**——`cba4d0f..d0a81b4`（后端零改动，API 契约与 `types/index.ts`/`api-client.ts` 不变）：「AI 增强」由四个平铺 Tabs 改为单一对话式主窗口（左侧对话区/右侧「结果与功能」摘要/底部统一输入与四枚快捷按钮），四面板常驻挂载用 `hidden` 切换；前端规则优先意图判断 `ai-intent.ts`（import→jd→gap→draft）+ 用户点选兜底（不新增后端 LLM 接口）；`AiIntentDialog`（功能名+理由+四选一默认判断结果+取消/确认并切换）与 `AiSwitchConflictDialog`（保留当前/覆盖并切换，离开导入覆盖时清空未处理原文并记系统消息）；对话记录按 userId 存 `localStorage['fluxcv_ai_conversation:<userId>']`（上限 50 条、单条 2000 字、坏 JSON 容错、可清空）；外部跳转（去确认/用此要求补点）直达面板不经弹窗。纯函数测试 28 断言（13+11+4），隔离 Playwright 走查 `qa.py` 81 checks passed / 0 failed（0 pageerror、0 console.error，含 JD 匹配/带入选点/去确认、无 AI 隐藏与回退、窄屏、`?tab=ai` 深链），`npx tsc --noEmit`、`npm run lint`、`npm run build` 0 错，`frontend/dist` 已还原 0 改动；正式规格 `workspace-ai` 已同步（11 条需求，含 3 条新增）并更新 `domain-model.md`「AI 增强」；提交信息 `cba4d0f..HEAD` 通过；证据见归档 `2026-12-25-ai-enhancement-single-window/verification.md`。　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次更新（执行段 52 归档 import-profile-candidates）：**前后端交付**——`81e1dd6..b078dd2`（28 文件）：`extract-experience` 一次 LLM 调用同时返回六类档案候选（基本信息/教育/技能/荣誉/证书/自我评价），响应 `profile_candidates` 可选且无候选不输出该键（路由 `response_model_exclude_unset=True`，既有精确空响应断言不变）；`cleaning.norm` 为六类唯一归一键、`matching.norm` 委托它；前端 `import-profile-merge.ts` 纯函数 6/6（默认勾选、已存在禁用、`basic_info` 未勾子字段带原值、候选教育显式 `courses: []`/`ranking`、现有教育原对象透传、列表去重追加、有效项计数），`use-resume-import.ts` 新增独立 `profileApplying/profileApplyError/profileApplyMessage/applyProfile/retryLoadProfileBaseline` 且不触碰经历状态，`profile-errors.ts` 固定中文错误映射，`resume-import-panel.tsx` 新增「档案建议」区块与独立「应用到档案」按钮（成功提示移出 `extraction` 外修正 QA 发现 bug），`page.tsx` `onProfileApplied` 刷新档案；`POST /api/profile` 契约与 `user-profile` 规格不变。后端全量 `pytest -q tests` → 1484 passed, 1 skipped（996.05s）；前端 `tsc`/`lint`/`build` 0 错，`frontend/dist` 已还原 0 行改动；隔离 Playwright QA `qa52.py` 27 checks + `qa78.py` 25 checks 通过（0 pageerror/console warning/error，含真实 `POST /api/profile` 与 `commit` 请求体捕获、422/403/500/网络异常中文错误、跨用户 403、两入口切换与「重试保存」隔离）；独立审查子 agent 因模型配额不可用，由主执行者按同标准复核（0 CRITICAL / 0 WARNING / 3 SUGGESTION 已知限制）；正式规格 `resume-import` 已同步（19 条需求），`README.md`、`项目说明文档.md`、`backend/API.md` 已同步；证据见归档 `2026-12-25-import-profile-candidates/verification.md`。　环境：Windows 11 Pro；Python 3.12.8（`backend/venv`）；Node 22.23.3；npm 10.9.9；Next.js 14.2.35

本次更新（执行段 51 归档 plain-text-to-resume-source）：**纯前端交付**——后端零改动（`24f537b..81e1dd6` 后端无改动），API/数据/鉴权契约不变；编辑页加载非源码格式 `markup` 时于前端内存调用新纯函数 `convertPlainTextToResumeSource` 转为简历源码（NFKC 归一、去 NUL/控制字符、错位基本信息置顶、中文模块标题映射 `::模块`、教育/经历抬头拆语义字段、`· ` 等要点转 `- `、PDF 折行合并），编辑模式以既有语义模板呈现结构化字段，未点保存前不发 `PUT`、后端原文逐字不变，点保存才写回转换后源码；源码简历与空简历原样加载；`resume-source.ts` 仅导出 `escapeDirective`/`escapeLine`，`tsconfig.json` 增加 `allowImportingTsExtensions`。纯函数测试 6/6、隔离 Playwright QA 34/34 断言通过（0 pageerror、0 console warning/error，含真实 `PUT`/`GET`/`export?format=markup` payload），`tsc`/`lint`/`build` 0 错，`frontend/dist` 已还原 0 行改动；提交信息检查 `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range 24f537b..HEAD` 退出码 0；证据见归档 `2026-12-24-plain-text-to-resume-source/verification.md`。后端 `pytest -q tests` 沿用 `fdb01cb` 的 1476 passed、1 skipped。

| 类别 | 命令 | 结果 | 备注 |
|---|---|---|---|
| 前端构建 | `cd frontend && npm run build` | 通过，退出码 0（2026-12-24，提交 `678e3cc`，阶段 4/5/7 实跑） | 9 页静态导出（`/`、`/_not-found`、`/login`、`/register`、`/resumes`、`/workspace`）；构建会把 `frontend/dist` 换成静态导出，复测后须执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原；**构建期间不可有 `next dev` 同时运行**（dev 与 build 同写 `frontend/dist` 会 `UNKNOWN -4094` 互踩、页面 500，见归档 `2026-12-22-unified-library-panel/knowledge.md`）；`next dev` 不支持 `--dist-dir`，隔离 QA 须停常驻 dev 独占端口；3000 静态服务在读 `frontend/dist` 时重建/清理会导致 `ENOENT: 404.html`，先停服务再还原 dist |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 通过，退出码 0、0 错误（2026-12-24，提交 `678e3cc`） | tsconfig 会把 `.next/types` 与 `dist/types` 纳入检查：删除路由后要清掉残留的生成类型再跑 |
| 前端 Lint | `cd frontend && npm run lint` | 通过，退出码 0、0 错误、0 警告（2026-12-24，提交 `678e3cc`） | `✔ No ESLint warnings or errors`；会在 `frontend/dist/cache/eslint/` 留下缓存，按前端目录规则用 `git clean -fd -- frontend/dist` 清理 |
| 依赖安全审计 | `cd frontend && npm audit --omit=dev --registry=https://registry.npmjs.org` | 未通过，退出码 1，5 个漏洞（1 critical、3 high、1 moderate）（2026-12-20 运行结果；本次无依赖改动，未重跑） | 涉及 `next`（≤16.3.0-preview.10，critical，多条 RCE/SSRF/XSS/DoS 通告）、`postcss`（high）、`postcss-selector-parser`（moderate）、`source-map-js`（high）；`npm audit fix --force` 会升级到 `next@16.5.3`（破坏性变更）；默认镜像 `registry.npmmirror.com` 不支持 audit 端点（`[NOT_IMPLEMENTED]`），须指定官方 registry；后端未做依赖审计（没有安装 pip-audit） |
| 后端 Lint 与类型检查 | 不适用 | — | 项目没有配置 |
| 后端单元与接口测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过：1484 passed、1 skipped（2026-12-25，提交 `b078dd2` 实跑，996.05s） | 全量含新增完整简历导入测试 10 个文件（extraction/source/cleaning/matching/extract/commit/updates/flow/point_library_import/llm_purposes，共 134 项）；全量耗时约 5 分钟，此前 120s/180s 超时为时长所致非挂起；测试全部使用临时 `DATA_DIR` 与 `FLUXCV_ENV_FILE`，不写真实 `backend/.env` 或 `backend/data/`；1 skipped 为 Windows 下跳过的 POSIX 文件权限位用例 |
| 集成测试 | 不适用 | — | 没有前后端联调自动化测试；接口级流程测试见 `tests/test_auth_api.py`、`tests/test_session_gate.py`、`tests/test_demo_account.py`、`tests/test_experience_structure.py`、`tests/test_resume_source_api.py`、`tests/test_llm_config_routes.py` 等；隔离环境浏览器 QA 记录在归档变更的 `verification.md` |
| 端到端测试 | 不适用 | — | 没有自动化 E2E；浏览器验证靠隔离 `DATA_DIR` 副本、本地隔离后端与前端静态导出/开发服务人工执行（执行段 34 学校标签与 Logo、执行段 35 参考案例弹窗、执行段 39 简历管理页 69 项检查、执行段 40 简历信息库 86 项检查、执行段 41 登录/注册/会话门/改密/登出 6 路径走查与阶段 5 定向走查 11 断言、执行段 44 信息库整合面板 46 项走查含网络层 PATCH/DELETE 断言，证据见对应执行段记录与归档 `verification.md`） |
| 提交信息检查 | `bash tools/check-commit-msg.sh --range <任务起点>..HEAD` | 通过（2026-12-24，执行段 48 范围 `587ae58..HEAD` 按 `tools/check-commit-msg.sh` 全部符合；各提交经本地 `commit-msg` hook 放行；`core.hooksPath=tools/git-hooks` 已启用） | 本环境无 POSIX sh，用 `D:\Git\bin\sh.exe` 跑同一脚本；项目没有 CI |
| CI | 不适用 | — | 项目没有配置 CI（无 `.github/workflows`） |

### 特征测试（`backend/tests/`）

固定既有行为，包括可能并非有意的行为。失败表示行为变了，先判断变化是否有意，再改测试。

| 测试 | 固定的行为 |
|---|---|
| `test_root_health`、`test_api_health` | `/health` 和 `/api/health` 返回 200、`status: healthy` |
| `test_profile_roundtrip`、`test_profile_is_written_to_data_dir` | `POST /api/profile/{id}` 后 `GET` 读回相同内容；写入 `DATA_DIR/user_<id>.json` |
| `test_unknown_profile_returns_empty_profile_not_404` | 不存在的用户返回 200 和空档案（响应不含 `experiences`） |
| `test_test_connection_without_key_reports_error` | 需要密钥的 provider 未配置 Key 时测试连接返回 200、`success: false`、`error: 未提供 API 密钥` |
| `test_get_config_does_not_expose_key` | `GET /api/config` 不返回 Key 本身，返回 `has_api_key` 与 `provider`、`requires_api_key`、`llm_available` |
| `test_experience_structure.py` | 抽取接口静态路由不被动态路由抢占、JSON 校验与 422、宽松清洗、错误分类 503/502 与不泄露、usage purpose=`experience_structuring`、本地免 Key 可调用 |
| `test_legacy_cleanup.py` | 旧接口路径返回 404（含已删 experience CRUD）、migrate POST 返回 405（路径被 `/{user_id}/{point_id}` 吸收）、路由表无旧路径、11 个已删模块不可导入（含 `point_library.migration`、`data_entry.tagging_service`）、5 个退役用途按未知用途拒绝且不记用量 |
| `test_workspace_ai_flow.py` | 点库 draft 点创建、PATCH 只改变化字段与版本递增、确认后 `confirmed`、`ai_edited_by_human` 来源、归档/保护/版本冲突 409 |
| `test_llm_call_sites.py` | 各业务用途经统一网关调用且 purpose 正确 |
| `test_llm_errors.py`、`test_llm_profiles.py`、`test_llm_adapter.py` | 四类 kind、12 个 cause 与可重试表、固定中文文案；7 个 provider 档案、主机识别与模型能力（温度策略、token 字段、`json_object`）；SDK 异常映射、`Retry-After`、温度单次回退、内容拦截/空回复、长度/内容过滤完成原因 |
| `test_llm_gateway.py` | 网关按 `cause.retryable` 重试、等待遵守 `retry_after` 且不越过总超时、同步/异步脱敏、用途默认值、用量明细与日志不含密钥 |
| `test_llm_usage.py` | 旧用量字段兼容、新字段、`summarize` 结构不变、本地价格表查找/缓存/非法与缺失、写入失败不影响业务、不含提示词/回答/密钥 |
| `test_config_loading.py`、`test_model_config_service.py` | 进程环境变量 > `.env` > 默认、同路径文件变化刷新、只处理新增/变更/删除键并按字段类型转换、非法 provider 告警忽略、删除键恢复默认；保存/清除同步运行时与基线并重置客户端 |
| `test_llm_service_provider.py`、`test_model_config_models.py` | 本地 provider 免 Key 时使用占位密钥建立/缓存客户端、需要密钥未配置抛 `LLMException`、非法 `FLUXCV_PROVIDER` 启动失败、请求模型 provider 校验固定文案 |
| `test_llm_config_routes.py` | `GET/POST/DELETE /api/config` 新字段与不回显密钥、provider 保存与清除后可用性、连接测试单模型/无 body 双模型/草稿双模型/部分失败/本地免 Key/固定错误文案/并发与用量行、入口刷新外部 `.env` |
| `test_resume_selection.py`、`test_experience_structure.py`、`test_gap_fill.py`、`test_llm_no_text_classification.py` | 业务错误映射按分类异常（503/502 与 `details.reason`）、未知异常脱敏归 `upstream_error`、本地免 Key 不返回 503；静态扫描禁止业务模块与路由按上游文本分类与 Key 预检查 |
| `test_resume_source.py`、`test_resume_export.py` | 简历源码生成、解析回读、纯文本剥离与净化转义（含 `::模块` 与纯文本行首记号）；导出 `markup` 在保存过源码时原样输出，否则由模块生成，`text` 从同一源码剥离；旧快照无 `markup` 可读；异常形状字段跳过；纯文本教育标题按 `学校[标签] · 专业（学位）｜时间` 输出显式 `tags`，不出现 `标签：...` 拼接字段 |
| `test_logo_upload.py` | Logo 上传与公开读取：按文件魔数校验 PNG/JPEG/WebP/GIF、2MB 上限、拒绝 SVG/文本且不写文件、随机 32 位文件名、上传接口需令牌（无令牌 401）、`/uploads/logos/{filename}` 公开读取只放行随机 Logo 文件名 |
| `test_resume_source_api.py`、`test_resume_snapshot.py` | `GET/PUT /api/resumes/{user_id}/{resume_id}/source`、PUT 仅草稿（已投递/已淘汰 409 `RESUME_STATUS_CONFLICT` 且 `details.action=source`）、同步清空 `markup`、复制保留 `markup`、PATCH 不改 `markup`、权限与校验错误；`selection: []` 创建空白草稿（只含档案模块）、缺 `selection` 与空 `point_ids` 仍 422、改场景只限空白草稿（含经历模块 409 `SCENARIO_NOT_CHANGEABLE` 且整次不写）、同值不改场景不写文件、非草稿改场景 409 `RESUME_STATUS_CONFLICT` |
| `test_known_issue_fixes.py` | 旧档案 `basic_info`/`skills`/`honors`/`education`/`user_profile` 缺失或类型异常容错（含读取畸形文件后保存）、时间戳非字符串为 null；`Alice`/`alice` 点库、简历、档案、备份文件名隔离与删除互不影响且全小写路径不变；旧大写文件名被跳过；`INVALID_USER_ID` 的 `details.user_id` 截断 64 字符 |
| `test_accounts.py`、`test_token_service.py`、`test_auth_api.py`、`test_session_gate.py`、`test_demo_account.py`、`test_ai_status.py` | 账号存储（bcrypt、`username_lower` 唯一键、原子写、大小写重名 409）；JWT 会话构成与三重校验（`exp/ver/sid`）、改密版本递增与全失效；注册/登录/登出/改密接口错误码与统一提示、鉴权先于请求体解析（畸形 JSON 401 非 422）、未知路径默认 401、跨面凭据无效（管理令牌打业务接口 401、会话打运维面接口 401）、运维面收窄清单（含 `GET /api/profiles`）、身份一致 403 与大小写变体隔离；演示账号启动同步、运行时开关停用 401；`GET /api/ai/status` 的 `llm_available/has_api_key` 语义 |

## 已知失败

以后的运行里再出现这些失败，属于历史遗留，不算新增。

| 用例或检查 | 现象 | 原因（已知的话） | 处理计划 |
|---|---|---|---|
| 后端 `test_atomic_write_uses_restricted_temp_permissions` | 在 Windows 上被跳过 | 依赖 POSIX 文件权限位 | 非失败；在 POSIX 环境运行即可覆盖 |
| 依赖审计 | `npm audit --omit=dev --registry=https://registry.npmjs.org` 退出码 1，`5 vulnerabilities (1 moderate, 3 high, 1 critical)`（2026-12-20） | 依赖版本较旧：`next@14.2.35` 命中多条 RCE/SSRF/XSS/DoS 通告，另含 `postcss`、`postcss-selector-parser`、`source-map-js`；`npm audit fix --force` 会升级到 `next@16.5.3` | 记为后续任务（升级 Next.js 属于迁移，需单独评估） |
| 前端 Lint 警告 | 当前无（2026-12-21，0 错误 0 警告） | 原 2 个警告随旧页面删除消失 | 此后出现的警告按新增处理 |

## 覆盖缺口

- 前端没有自动化测试框架，页面/交互行为只能通过浏览器 QA 与后端流程测试证明；项目当前明确定位为不新增前端测试框架（`workspace-ai` design D8、`resume-editor` design D9、`llm-provider-abstraction` design D10、`known-issue-fixes` design D4），后续如引入需单独立项。
- 前端错误消息解析（I-016，`frontend/src/lib/api-error.ts`）没有仓库内自动化测试：本次用临时编译 + Node 13 条断言验证，工作区 UI 校验拦截非法请求，真实浏览器 422 展示路径未覆盖。
- 简历源码语法由后端 Python 与前端 TypeScript 各实现一份解析/生成规则，没有自动跨语言一致性测试；目前靠两侧各自单测与浏览器 QA 的黄金源码对照覆盖，后续修改语法需同步核对两侧。
- 真实上游 LLM 服务（OpenAI/Moonshot/DeepSeek/Ollama/vLLM）的网络错误、限流、额度与质量未纳入自动化测试；通过 SDK 异常模拟、本机 mock 端点与隔离联调覆盖协议行为。
- 浏览器 QA 依赖临时环境与本地隔离后端，未自动纳入 CI；跨浏览器、无障碍专项与真实上游 LLM 质量未覆盖。
- 认证体系未覆盖（归档 `2026-12-22-user-auth/verification.md`「未覆盖的范围」）：性能与并发基准（登录/会话校验吞吐）、多 worker 部署形态（`accounts.json` 并发写无锁，W-R1 已裁决不立项）、7 天 TTL 的真实时间等待（用时间注入模拟）、浏览器兼容矩阵（仅 Chromium/Edge 实测）、运维面四端点的浏览器走查（配置页令牌流程与改版前行为一致，回归由 `test_admin_auth`/`test_llm_config_routes` 全量覆盖）。
- `/resumes` 管理页（列表、新建、重命名、投递、淘汰、复制、删除、空列表、加载失败重试、无令牌弹窗、窄屏）与编辑页/抽屉入口、抽屉快照标签、导出标签经执行段 39 隔离环境浏览器 QA 69 项检查覆盖（见归档 `2026-12-20-resume-management/verification.md`），未纳入 CI。
- `/workspace` 的信息库与选点：执行段 44 已把抽屉内「总览/档案/录入/手动选点」四 tab 合并为单一折叠面板（摘要条、档案区、项目卡、归档区、已选粘性条），并补齐点/项目的前端管理（就地编辑、状态机、版本历史与回滚、彻底删除、项目编辑/空项目删除），`?tab=` 四键降级为区段锚点；执行段 48 进一步把右侧抽屉改为居中模态框、两层导航合并为单层四入口（简历信息库 / AI 增强 / 快照 / 导出），常驻挂载、关闭只隐藏，当前结构由执行段 48 隔离环境 Playwright QA 169 项断言覆盖（见归档 `2026-12-24-workspace-modal-unified-nav/verification.md`）。执行段 40 的「简历信息库 86 项」QA 与 `core-workspace`/`resume-library` 里针对旧「四子 tab + 手动选点独立入口」的描述已被执行段 44 取代，执行段 44 的「抽屉/两层导航」断言已被执行段 48 取代，仅作历史基线，复现旧断言前先确认口径。整体 `/workspace` 编辑页主体、快照/导出入口、AI 增强的既有覆盖仍在：执行段 40 隔离环境 Playwright QA 86 项检查覆盖默认抽屉、顶部一级标签与 `?tab=` 7 键、档案表单保存成功/失败/保存中、快照冻结、收起展开状态保留、375px、AI 可用/不可用与「去确认」跳转（见归档 `2026-12-21-resume-library/verification.md`）；执行段 42 移除旧经历链路后，录入页不再有「旧档案迁移」卡片、总览不再有「旧经历」行，另用隔离 QA 20 项复验（见归档 `2026-12-22-remove-legacy-experience-chain/verification.md`）。未覆盖：真实上游 LLM 四子功能网络交互（含导入抽取成功预览路径——隔离环境 LLM 端点不可用，由 `test_experience_structure.py` 覆盖契约）、项目编辑的 PATCH 请求体字段级浏览器断言（与点编辑同构实现，仅代码走查确认）、保存/清除管理令牌的实时切换与配置探测失败、打开态焦点陷阱与自动聚焦/关闭回焦（执行段 48 用户裁决 A 已知限制）、无障碍工具扫描/读屏实测、Chromium 外的浏览器与真实移动设备；均未纳入 CI。执行段 34/35 已补做学校标签与 Logo 选择上传、参考案例弹窗与只读快照载入禁用的浏览器实测。
- 窄屏溢出：375px 视口下编辑器头部工具条（`shrink-0`）导致整页横向溢出约 48px（信息库模态框自身无溢出），记为 I-022，历史遗留未修。
- 前后端契约（路径、字段）没有自动校验；前端类型与后端模型靠人工同步。
- 依赖审计未纳入例行检查（2026-12-20 手工执行一次，见上表）；后端无 pip-audit。
- 性能没有可重复基准；仅 `frontend build` 记录静态页体积。
