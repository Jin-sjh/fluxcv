# Verification

任务起点提交：`c46ee2d`

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 新增 `resume_import_suggestions` 用途配置 | `backend\venv\Scripts\python -m pytest -q tests/test_llm_purposes.py` | 通过 | 先写预期失败断言，再在 `llm_purposes._DEFAULTS` 增加 `("instructor", 600, 3, 0.2)`；7 个用途及环境变量覆盖均有断言 |
| 1.2 拆分主抽取与建议提示词 | `backend\venv\Scripts\python -m pytest -q tests/test_resume_import_extract.py` | 通过 | 主提示不含现有点/建议输出，`build_messages(text)` 用户消息仅 `{"text": ...}`；建议提示含四字段样例与边界清洗 |
| 1.3 主抽取精简与建议分析服务函数 | `backend\venv\Scripts\python -m pytest -q tests/test_resume_import_extract.py tests/test_resume_import_flow.py` | 通过 | 主抽取固定 `suggested_updates=[]`、只调一次 `resume_import`；`analyze_suggested_updates` 按返回时最新快照校验、无可建议点不调模型 |
| 1.4 任务管理器 `SuggestionTaskManager` | `backend\venv\Scripts\python -m pytest -q tests/test_resume_import_suggestion_tasks.py` | 通过 | 覆盖状态流转、失败映射、TTL 过期、取消删除记录、`shutdown()` 收尾、`user_id` 隔离、不保存原文 |
| 1.5 任务路由与 lifespan 收尾 | `backend\venv\Scripts\python -m pytest -q tests/test_resume_import_suggestion_tasks.py` | 通过 | 覆盖 401/403/404、202→轮询成功/失败、输入校验、只读与用量行、精简 payload、边界清洗、用途覆盖；`with TestClient(app)` 共享事件循环 |
| 1.6 后端回归（CP1 收尾） | `backend\venv\Scripts\python -m pytest -q tests`（提交 `c8bb460`） | 通过 | `test_resume_import_*` 与 `test_llm_*` 全通过 |
| 2.1 类型与 API 客户端 | `npx tsc --noEmit` | 退出码 0 | 新增任务类型与 `createImportSuggestionTask`/`getImportSuggestionTask` |
| 2.2 共享固定错误文案映射 | `npx tsc --noEmit`、`npm run lint` | 0 错 0 警告 | `ai-errors.ts` 导出共享固定 reason 映射与 422 文案，主抽取与建议任务共用 |
| 2.3 hook 建议状态机、轮询与陈旧防护 | `npx tsc --noEmit`、`npm run lint` | 0 错 0 警告 | generation/taskId 校验、2 秒递归轮询、保存 200 后立即失效；代码复核 `doCommit` 非 200 不失效、重试使用绑定原文 |
| 2.4 面板建议区域与保存按钮条件 | `npx tsc --noEmit`、`npm run lint`、`npm run build` | 全部通过 | 独立建议区、计时、成功/空/失败/重试、保存按钮条件与 `busy` 不含建议分析；构建后已用 `git restore`/`git clean` 还原 `frontend/dist` |
| 3.1 规格一致性、全量回归与静态检查 | 见「规格一致性」与「回归验证」 | 通过 | `tasks.md` 1.1–2.5 全部勾选，实现与规格 delta/design 逐项核对无阻塞偏差 |
| 3.2 真浏览器 QA | `backend\venv\Scripts\python -X utf8 %TEMP%\opencode\s62-qa\qa.py` | `49 checks passed, 0 failed` | 隔离后端 18000 + stub LLM 19001 + 静态导出前端 3100；`qa_backend.py`/`qa.py`/关键截图存于 `%TEMP%\opencode\s62-qa\`；无意外 pageerror/console error |
| 3.3 文档与规格同步、独立审查、归档 | 见「审查」与「交付」 | 已完成 | `backend/API.md` 用途表 7 个用途、10.3/10.4（含单 worker 约束）；`README.md` 同步；两份正式规格同步；独立代码审查完成；已归档至 `.viberigor/changes/archive/2026-12-27-split-resume-import-suggestions/`，执行记录与基线已更新 |
| 3.3（审查修复） | `pytest -q tests/test_resume_import_suggestion_tasks.py tests/test_resume_import_extract.py tests/test_resume_import_flow.py tests/test_llm_purposes.py`、全量 `pytest -q tests`、`npm run lint`、`npx tsc --noEmit`、`npm run build`、真浏览器 QA 重跑 | `64 passed in 19.04s`；全量 `1513 passed, 1 skipped in 292.22s`；lint 0 错 0 警告、tsc 退出码 0、build 退出码 0；QA `49 checks passed, 0 failed` | 修复提交 `b69ab15`；处理独立审查 3 WARNING + 3 SUGGESTION（详见「审查」）：关闭中标记与拒绝新建、基线加载代次校验、卸载/切换用户复位建议状态、异常日志只记异常类型、补 3 个后端测试、docstring 对齐；修复后重跑全量与 QA 均通过 |

## 规格一致性

检查时间：2026-12-27　轮次：第 1 轮
改动范围：`c46ee2d..b69ab15`（`979e5cc`、`347544d`、`7e8b151`、`c8bb460`、`b0a5dc3`、`b69ab15`）加文档同步工作树。
检查方式：主执行者对照两份规格 delta、`design.md` 与全部改动文件逐条核对；独立子 agent 对同一提交范围做只读代码审查（见「审查」）。

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 13 | 13 | 0 | 0 | 0 |
| 需求（新增、修改） | 8（6 MODIFIED + 2 ADDED） | 8 | 0 | 0 | 0 |
| 需求（删除） | 0 | — | 0 | 无删除 | 0 |
| 需求（改名） | 0 | — | 0 | 无改名 | 0 |
| 场景 | 47（`resume-import` 39 + `llm-management` 8） | 47 | 0 | 0 | 0 |
| 设计决定 | 7（D1–D7） | 7 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

核对要点：
- 主抽取：`prompts.build_messages(text)` 数据块仅 `{"text": safe_text}`；`service.extract_experience` 仍读本人快照只用于匹配标注，只调一次 `resume_import`，固定 `suggested_updates=[]`；`LLMResumeImport` 仅保留 `projects`/`profile`（extra ignore）；无档案候选时 `response_model_exclude_unset=True` 省略 `profile_candidates` 键。
- 建议任务：`suggestion_tasks.SuggestionTaskManager` 单例记录不存原文/上游错误，任务 id 用 `secrets.token_urlsafe`，状态 `pending→running→succeeded|failed` 终态不可变，TTL 1800 机会清理，取消删除记录，`shutdown()` cancel→gather→清空；`main.py` lifespan 启动清空与退出 `await shutdown()`；`conftest.py` autouse fixture 重置单例。
- 路由：`POST .../suggestion-tasks` 202 与 `GET .../suggestion-tasks/{task_id}` 200 `response_model_exclude_unset=True`，复用 `_ImportRoute` 422 映射，404 固定 `SUGGESTION_TASK_NOT_FOUND`「建议分析任务不存在或已过期」，401/403 沿用 `require_current_user`/`ensure_own_identity`。
- 建议服务：`analyze_suggested_updates` 只送可建议点的 `point_id`/`line`/`tags`/`metric`，无合格点直接 `[]` 不调模型，返回后按最新快照 `eligible_suggested_update` 校验；建议提示清洗点字段边界标记；用途 `resume_import_suggestions = ("instructor", 600, 3, 0.2)`，`resume_import` 保持 240 秒且两用途均不传思考参数。
- 前端：`use-resume-import.ts` 的 `runGenerationRef`/`activeTaskIdRef`/`pollTimerRef`/`activeSuggestionTextRef` 与 `invalidateSuggestionRun()` 在抽取、建议启动/重试、轮询、保存 200 后、卸载/切换用户处校验代次；`doCommit` 非 200 不失效，200 后先失效再刷新点库并处理全成功/部分失败；`resume-import-panel.tsx` 建议区独立状态与 `role="alert"` 错误、保存按钮按项目行或建议更新显示、`busy` 不含建议分析；`ai-errors.ts` 固定文案与规格逐字一致，不展示上游信息。
- 规格外行为：`tasks.md` 1.3 步骤描述保留旧容器名 `LLMResumeImport`（实现为主抽取容器精简 + 新增 `LLMResumeImportSuggestions`），与 design D3/D4 一致，不影响行为；`backend/API.md` 已将 10.4 确认为新增建议任务并把「确认保存」顺延为 10.5（原无外部锚点引用）。

### CRITICAL

无

### WARNING

无

### SUGGESTION

独立审查提出 3 条 WARNING 与 3 条 SUGGESTION，全部按「审查」一节修复（均未改变规格承诺或对外契约）：关闭中拒绝新建任务、基线加载代次校验、卸载/切换用户复位建议状态、异常日志只记异常类型、补测试与 docstring 对齐。

### 结论

无 CRITICAL、无 WARNING；13 任务 / 8 需求 / 47 场景 / 7 设计决定全部符合，无规格外行为。独立审查意见全部处理并复测。

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npm run lint`、`npx tsc --noEmit`、`npm run build`（审查修复后重跑） | lint 0 错 0 警告；tsc 退出码 0；build 退出码 0（9/9 静态页）；构建后已还原 `frontend/dist` | 0 | 0 |
| 单元 | `cd backend && venv\Scripts\python -m pytest -q tests/test_llm_purposes.py tests/test_resume_import_extract.py tests/test_resume_import_flow.py tests/test_resume_import_suggestion_tasks.py`（审查修复后） | `64 passed in 19.04s` | 0 | 0 |
| 集成 | 同上含 `test_resume_import_suggestion_tasks.py`（新增 lifespan 关闭与版本变化用例） | 全部通过 | 0 | 0 |
| 兼容性回归 | `cd backend && venv\Scripts\python -m pytest -q tests`（审查修复后） | `1513 passed, 1 skipped in 292.22s` | 0 | 0（与基线 1 skipped 一致） |
| 端到端 | 真浏览器 QA：`backend\venv\Scripts\python -X utf8 %TEMP%\opencode\s62-qa\qa.py`（审查修复后重建静态导出并重跑） | `49 checks passed, 0 failed`；0 意外 pageerror/console error | 0 | 0 |
| 性能与安全 | `tests/test_resume_import_extract.py`（主抽取消息不含现有点）、`tests/test_resume_import_suggestion_tasks.py`（只读/权限/不泄露/TTL/关闭）、`tests/test_llm_call_sites.py` 回归 | 通过 | 0 | 0 |
| 提交信息 | `sh tools/check-commit-msg.sh --range c46ee2d..HEAD` | 阶段 7 提交后运行并通过（见「交付」） | 0 | 0 |

## 审查

审查时间：2026-12-27　范围：`c46ee2d..b0a5dc3` 全部代码改动（审查修复提交 `b69ab15`）
方式：独立子 agent（全新上下文，只读审查）按 CRITICAL / WARNING / SUGGESTION 分级审查后端抽取/建议任务/用途配置/路由与 lifespan、前端 hook/面板/错误映射及测试。

| 意见 | 来源 | 处理 |
|---|---|---|
| W1 `shutdown()` 未实现 D2 承诺的“先标记关闭中”，gather 期间新建任务会逃过取消并被 `clear()` 丢掉记录，留下无主协程（`suggestion_tasks.py:81-93,164-177`） | 独立子 agent（WARNING） | 已修复：新增 `_closing` 标志，`shutdown()` 开头置位，`create()` 在关闭中抛 `RuntimeError` 且不建记录/不调度，`clear()` 复位；补 `test_shutdown_rejects_new_tasks` 与 `test_lifespan_shutdown_cancels_running_tasks` |
| W2 `runExtract` 先 `setExtracting(false)` 再等 `loadProfileBaseline`，`retryExtract` 下 `busy` 已放开而基线加载无代次校验，迟到响应可能覆盖新一轮 `profileSelection`/错误状态（`use-resume-import.ts:231-249,344-354`） | 独立子 agent（WARNING） | 已修复：新增 `extractGenerationRef`（主抽取开始、卸载/切换用户时递增），`loadProfileBaseline(candidates, generation)` 在 `await getProfile` 返回后与 catch 分支均校验代次，`retryLoadProfileBaseline` 捕获当前代次 |
| W3 卸载/`userId` 切换 cleanup 只失效任务，未复位 `suggestionStatus/Error/StartedAt`；跨用户复用会残留旧用户分析中计时或失败态无绑定原文的重试按钮（`use-resume-import.ts:155-157,200-205`） | 独立子 agent（WARNING） | 已修复：cleanup 同时递增 `extractGenerationRef`、复位 `suggestionStatus=idle` 并清空错误与开始时间 |
| S1 非 `GatewayError` 异常日志使用 `llm_redact.redact(str(exc))`，不保证去除模型名或简历原文（`suggestion_tasks.py:131-136`） | 独立子 agent（SUGGESTION） | 已修复：日志只记录 `error_type=type(exc).__name__`，移除 `llm_redact` 导入；异常测试断言密钥、模型名、原文均不入日志 |
| S2 测试缺口：lifespan 关闭集成、版本变化按最新快照校验、关闭期并发 `create`；临时 `TestClient` 未使用上下文管理器（`test_resume_import_suggestion_tasks.py`） | 独立子 agent（SUGGESTION） | 已修复：新增 `test_shutdown_rejects_new_tasks`、`test_version_change_uses_latest_snapshot_expected_version`、`test_lifespan_shutdown_cancels_running_tasks`；401 断言改用已有 `live` client 无会话头发送，不再创建临时 `TestClient` |
| S3 `service.py` 模块 docstring 仍写 `extract_experience` 做 suggested-update validation（`service.py:5-6`） | 独立子 agent（SUGGESTION） | 已修复：更新 docstring 说明主抽取只做清洗匹配、建议由 `analyze_suggested_updates` 处理 |

审查结论：无 CRITICAL；3 条 WARNING 与 3 条 SUGGESTION 全部修复并重跑后端全量测试（`1513 passed, 1 skipped`）、前端 lint/tsc/build 与真浏览器 QA（`49 checks passed, 0 failed`）。

## QA

QA 环境：`%TEMP%\opencode\s62-qa\` 下的 `qa_backend.py` 启动隔离后端 18000（临时 `DATA_DIR`，OpenAI 兼容 stub LLM 19001，通过 `control.json` 控制延迟/成功/失败/空结果与按原文规则切换场景），`qa.py` 用 Playwright Chromium 真实浏览器驱动静态导出前端 3100（`NEXT_PUBLIC_API_URL=http://127.0.0.1:18000` 构建后复制到临时目录，仓库 `frontend/dist` 已还原 0 改动）。运行命令：

`$env:PYTHONIOENCODING="utf-8"; & backend\venv\Scripts\python.exe -X utf8 %TEMP%\opencode\s62-qa\qa.py`

结果：`49 checks passed, 0 failed`；所有流程 0 意外 pageerror/console error；后端与前端测试服务在结束后已停止，未触碰 3000/8000 既有服务与 `backend/data`。审查修复后按最终源码重新构建静态导出（`NEXT_PUBLIC_API_URL=http://127.0.0.1:18000`，输出复制到临时 web 目录并还原仓库 `frontend/dist`）重跑同一脚本，仍为 `49 checks passed, 0 failed`。

覆盖的实测路径与断言：
- **S1 主结果先出现 / 建议计时 / 分析中保存 / 保存后迟到忽略**：一次原文保存、一次主抽取、一次建议任务创建；主结果先出现且建议仍在分析时可编辑并「确认保存」可用；建议计时「已耗时 N 秒」首次出现并持续递增不清零；分析中编辑项目名后保存，commit 载荷 `updates=[]` 且含项目；保存成功后抽取结果清空、无建议卡片与错误；等待迟到建议返回后点库目标点保持 `line="负责后端接口开发"`、`version=1`，界面无迟到建议内容。截图：`s1-main-first.png`、`s1-suggestion-timing.png`、`s1-saved-before-suggestion.png`。
- **S2 建议成功追加默认不勾选与勾选保存**：两张建议卡片，确认更新默认均不勾选；勾选第一条后仅该条选中；commit 载荷仅含勾选的一条 `confirm=true`；写回目标点 `line` 以建议前缀开头、`version=2`、`source="ai_edited_by_human"`，未勾选点保持原内容、版本 1、来源 `ai`。截图：`s2-suggestions-success.png`。
- **S3 建议失败独立提示与重试**：失败时建议区域显示固定「AI 服务调用失败，请稍后重试」+「重试分析建议」，主结果与保存入口保留，页面不出现上游原文 `SECRET-UPSTREAM-DETAIL` 或模型信息；重试成功后显示更新卡片且只新增一次 `POST .../suggestion-tasks`，`extract-experience`/`source` 计数不变。截图：`s3-suggestion-failed.png`、`s3-suggestion-retried.png`。
- **S4 重新抽取丢弃旧任务迟到结果**：旧任务 6 秒延迟、新任务 0.3 秒，新任务建议先成功显示；等旧任务迟到返回后界面仍为新任务建议且不含旧任务建议，无失败提示，建议卡片数 1。截图：`s4-stale-ignored.png`。
- **S5 部分保存失败中断建议与重试**：两项目主结果，第一行改为「并入已有项目」缺 `existing_project_id` 后确认保存；显示「部分保存完成」+ 失败项、保留两行主结果；分析中的建议标为固定「建议分析已中断，请重试」并显示重试按钮；旧任务迟到结果不覆盖中断状态；重试后成功显示新建议卡片，且只新增一次 `suggestion-tasks` 请求，`extract-experience`/`source`/`commit` 计数不变。截图：`s5-before-partial-commit.png`、`s5-partial-interrupted.png`、`s5-retry-suggested.png`。
- **S6 commit 非 200 不失效建议**：抽取后删除已保存的快照再确认保存，显示「简历快照不存在」与「重试保存」；建议分析仍保持「正在分析现有点更新建议…」且无重试建议按钮；建议任务随后成功追加卡片，commit 错误仍保留可重试。截图：`s6-commit-failed-suggestion-ok.png`。
- **S7a AI 不可用路径**：拦截 `/api/ai/status` 返回 `llm_available=false`，不显示「AI 增强」标签与「添加附件」按钮，无前端错误。
- **S7b 附件路径回归**：AI 增强统一输入框「添加简历附件」上传 `.md`，自动进入完整导入并载入原文与文件名；不自动保存或抽取（`extract` 仅文件文本提取 1 次）；点击抽取后主结果与建议任务正常追加。截图：`s7-attachment-flow.png`。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| AC1 主抽取消息不含 `existing_points`，仍用本人点库标注，一次主抽取只一次 `resume_import` 调用 | `tests/test_resume_import_extract.py`（提示词与主抽取消息断言）、`tests/test_resume_import_flow.py`；QA S1 捕获一次 `extract-experience` 请求 | 通过 |
| AC2 主抽取响应保留 `projects`/`match`/`points`/`profile_candidates` 与空 `suggested_updates`，只读，既有输入/清洗/边界/错误分类回归 | `tests/test_resume_import_extract.py`、`tests/test_resume_import_cleaning.py`、全量 `pytest -q tests` `1513 passed, 1 skipped`；QA S1 保存与点库断言 | 通过 |
| AC3 主抽取成功后自动创建建议任务并轮询到终态；建议进行中主结果可编辑并可成功确认保存 | 独立审查确认 hook 实现；QA S1 主结果先出现可编辑、建议分析中确认保存成功；`tasks.md` 2.3 | 通过 |
| AC4 建议任务成功结果结构与资格/清洗规则一致，界面旧/新值且默认不勾选，勾选后可保存更新 | `tests/test_resume_import_suggestion_tasks.py`、`tests/test_resume_import_updates.py`；QA S2 勾选保存写入、未勾选不写入 | 通过 |
| AC5 建议失败只返回固定分类原因；界面独立中文错误与重试，主结果与保存入口不受影响；重试只新建建议任务，不重调主抽取/不新建快照 | `tests/test_resume_import_suggestion_tasks.py`（失败原因固定）；QA S3/S5 失败提示、重试只增加 `suggestion-tasks` 请求；QA S5 部分失败中断 | 通过 |
| AC6 `resume_import_suggestions` 默认值 `(instructor, 600, 3, 0.2)` 与环境变量覆盖；每次建议调用记一条用量行；`resume_import` 仍 240 秒且不传思考参数 | `tests/test_llm_purposes.py`、`tests/test_resume_import_suggestion_tasks.py`（用量行与禁用/跳过不调用）；全量回归 | 通过 |
| AC7 建议任务接口要求登录会话、仅本人；他人/不存在/过期按既有权限契约返回 403/404 且不泄露上游/密钥/提示词；状态只按约定生命周期变化 | `tests/test_resume_import_suggestion_tasks.py`（401/403/404、状态流转、边界清洗、日志/记录检查） | 通过 |
| AC8 重新抽取或确认保存后旧任务结果被忽略，不污染新状态或保存请求；保存冲突/失格仍按原契约进入 `failed_items` | QA S1（保存后迟到）、S4（重新抽取迟到）、S5（部分失败迟到）、S6（commit 非 200 保留）；`tests/test_resume_import_commit.py`/`updates.py`/`flow.py` | 通过 |
| AC9 前端 lint/tsc/build 通过；后端全量 pytest 通过（已知基线跳过除外）；API 文档与两份正式规格同步 | `npm run lint`/`npx tsc --noEmit`/`npm run build` 通过且 `frontend/dist` 0 改动；`pytest -q tests` `1513 passed, 1 skipped`；`backend/API.md` 7 用途表 + 10.3/10.4 + 单 worker 约束；`README.md` 与 `.viberigor/specs/{resume-import,llm-management}/spec.md` 已同步 | 通过 |
| AC10 实际浏览器 QA 走通：保存原文并抽取 → 主结果先出现并显示建议分析中 → 建议成功追加/失败单独提示并重试成功 → 确认保存/更新；记录脚本或截图证据 | `%TEMP%\opencode\s62-qa\qa.py` `49 checks passed, 0 failed`；12 张截图与脚本/控制文件保存于同目录；证据见「QA」 | 通过 |

## 未覆盖的范围

- 未连接真实 LLM 供应商验证思考模式长耗时下的真实返回时序；后端测试与 QA 使用 stub LLM 控制延迟/失败/空结果（网关既有测试覆盖超时/重试/用量语义，网关核心本次未改）。
- 未验证多 worker/多进程部署（本轮明确仅支持单 worker/单进程，约束已写入 `backend/API.md` 10.4 与设计）。
- 未测试并发多标签页对同一用户重复创建任务的后端配额（本轮不新增配额，前端分析中不显示重试按钮）。
- 未跑前端自动化单测框架（项目无该框架，按项目规则使用 lint/tsc/build + 真浏览器 QA）。
- 未推送、开 PR、合并或发布（用户只要求本地「一口气跑完」，这些步骤需当次明确同意）。

## 交付

变更说明：
- 完整简历导入主抽取只带简历原文，不再把现有点库送模；`extract-experience` 响应保留 `suggested_updates: []` 结构键但恒为空，项目/点与档案候选、去重标注、只读与错误分类行为不变。
- 新增后台现有点建议任务接口 `POST /api/import/{user_id}/suggestion-tasks`（202）与 `GET /api/import/{user_id}/suggestion-tasks/{task_id}`（200/404），状态只在当前后端进程内存（要求单 worker/单进程），终态保留 30 分钟，重启后按任务中断失败处理。
- 新增 LLM 用途 `resume_import_suggestions`（`INSTRUCTOR_MODEL`、600 秒、3 次尝试、温度 0.2，不传思考开关），`resume_import` 保持 240 秒；每次实际建议调用记一条用量行。
- 前端主结果先展示可编辑、可在建议分析中保存；建议区独立显示分析中计时/成功卡片（默认不勾选）/空结果/失败与重试；重新抽取、保存成功、重试、卸载后旧任务迟到结果被忽略；`commit` 非 200 不失效建议，部分失败中断分析中建议并保留已到结果。
- 升级注意：部署需保持后端单 worker/单进程；旧前端读取主抽取仍可用但不再得到建议；回退按 design.md 前后端顺序或整体回退到起点后一提交。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 完成 | `.viberigor/specs/resume-import/spec.md`（22 需求/109 场景，含本次 5 MODIFIED + 2 ADDED 与 Purpose 更新）、`.viberigor/specs/llm-management/spec.md`（11 需求/56 场景，含用途配置 MODIFIED 与新增 2 场景） |
| 本地提交 | 完成 | 阶段 1 提案 `979e5cc`、阶段 2 方案 `347544d`、阶段 3 规格与任务 `7e8b151`、阶段 4 后端 `c8bb460`、阶段 4 前端 `b0a5dc3`、审查修复 `b69ab15`；文档同步、归档、基线与执行记录见 `git log` |
| 变更目录归档 | 完成 | `.viberigor/changes/archive/2026-12-27-split-resume-import-suggestions/`（`change.yaml`、`proposal.md`、`design.md`、`tasks.md`、`verification.md`、`knowledge.md`、`specs/`） |
| 提交信息检查 | 完成 | `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range c46ee2d..HEAD` 退出码 0（含最终文档提交） |
| PR | 未做 | 用户只指示「一口气跑完」本地流程；推送/PR/合并/发布需当次明确同意 |
| 合并 | 未做 | 同上 |
| 发布 | 未做 | 同上 |
| 发布后验证 | 未做 | 同上 |

本任务记下的范围外问题：无（新发现缺陷均在本任务范围内；既有运行时产物未触碰）。
