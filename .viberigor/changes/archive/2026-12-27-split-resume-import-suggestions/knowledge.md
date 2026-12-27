---
modules: [backend/resume-import, frontend/resume-import, workflow/browser-qa]
tags: [完整简历导入, 建议任务, 后台任务, 进程内任务, TTL, 轮询, 陈旧结果防护, 用途配置, 思考模式, stub LLM, Playwright QA]
problem_type: 性能
---

# 完整简历导入：现有点建议拆为后台任务（split-resume-import-suggestions）

## 现象

完整简历导入使用思考模式，单次 `resume_import` 调用同时做「抽取经历/档案候选」和「对本人现有点提改写建议」。用户点库有 41 条现有点时，请求达到 16837 tokens（`existing_points` 约 11797 字符、占约 70%；简历原文 3555 字），多次在 240 秒总预算处被取消；成功那次也要 229.5 秒。把总超时从 180 秒放宽到 240 秒（`a1faa45`）仍会超时。

## 根因

- 主抽取与附加的建议分析耦合在同一次长耗时思考调用里，点库增长会持续抬高 prompt 体积与推理时间。
- 现有点建议即使超时/失败也会拖垮主抽取，用户在主结果可用前只能干等。
- 240 秒是用途级总预算，不是模型单次响应速度问题；不拆调用只调超时无法根治。

## 失败的尝试

- 将 `resume_import` 总超时从 180 秒提高到 240 秒（`a1faa45`）：仍出现两次 16837 tokens 在 240 秒处被取消，且思考模式下 reasoning 占输出 60%–79%，不可持续。
- 不采用：正则抽取、相似度预筛点库、关闭思考模式、把任务状态持久化到磁盘/数据库（页面刷新本就丢主结果，持久化会引入存储格式与迁移）。

## 有效的方案

- **主抽取精简**：`build_messages(text)` 的用户消息数据块只放 `{"text": safe_text}`，不发送现有点；`extract_experience` 仍读本人点库快照但只用于确定性去重/已有项目匹配标注；只调用一次 `resume_import`，响应固定 `suggested_updates: []`，`LLMResumeImport` 只留 `projects`/`profile`（模型多余字段忽略）。
- **独立建议任务**：新增用途 `resume_import_suggestions`（`INSTRUCTOR_MODEL`、600 秒、3 次尝试、温度 0.2，不传思考开关）；建议提示只输出 `suggested_updates`，只送可建议点（`source=ai` 且 `draft`/`suggested`/`confirmed`）的精简字段 `point_id`/`line`/`tags`/`metric`，点字段同样清洗边界标记；无合格点直接成功空列表、不调模型、不记用量。返回后按最新快照逐条 `eligible_suggested_update` 校验，避免长耗时期间点被改/删/锁后返回过期建议。
- **进程内任务管理器**：`POST /api/import/{user_id}/suggestion-tasks`（202）与 `GET .../{task_id}`（200 `response_model_exclude_unset=True`，404 固定 `SUGGESTION_TASK_NOT_FOUND`）；记录不存原文/prompt/上游错误；终态 TTL 1800 秒机会清理；`shutdown()` 先 cancel 再 `gather` 收尾后清空，取消任务删除记录不留悬挂状态；`main.py` lifespan 启动清空与退出收尾；**明确单 worker/单进程部署约束**并写入 `backend/API.md`。
- **前端独立状态机与陈旧防护**：主结果先展示可编辑可保存；建议任务自动创建并 2 秒递归 `setTimeout` 轮询；用 `runGenerationRef` + `activeTaskIdRef` 校验每次 POST/GET 响应；`activeSuggestionTextRef` 绑定本次抽取原文供建议/重试使用；`commit` 返回 200 后在任何其他 `await` 前立即 `invalidateSuggestionRun()`，分析中建议标为固定「建议分析已中断，请重试」，全成功清空、部分失败保留已到结果；`commit` 非 200 不失效；失败文案统一从 `ai-errors.ts` 导出，不泄露上游信息。

## 验证证据

- 后端全量 `backend\venv\Scripts\python -m pytest -q tests` → `1513 passed, 1 skipped in 292.22s`（审查修复 `b69ab15` 后重跑；1 skipped 为 Windows 权限位既有跳过）；新增 `test_resume_import_suggestion_tasks.py` 覆盖任务生命周期、权限 401/403/404、输入校验、只读与用量、TTL/关闭/取消、关闭中拒绝新建、lifespan 取消收尾、版本变化按最新快照校验、异常日志只记类型、消息不含现有点。
- 前端 `npm run lint` 0 错 0 警告、`npx tsc --noEmit` 退出码 0、`npm run build` 成功；构建后 `frontend/dist` 已还原 0 改动。
- 真浏览器 QA（隔离后端 18000 + stub LLM 19001 + 静态导出前端 3100，脚本 `%TEMP%\opencode\s62-qa\qa.py`）`49 checks passed, 0 failed`、0 意外 pageerror/console error；审查修复后按最终源码重建静态导出重跑仍全部通过；覆盖主结果先出与建议计时、分析中保存、建议成功默认不勾选并勾选写入、失败重试只新建任务、重新抽取/部分失败后迟到忽略、`commit` 非 200 不失效、AI 不可用与附件路径，12 张截图留证。
- 独立代码审查无 CRITICAL、3 WARNING + 3 SUGGESTION 全部修复并复测（`shutdown()` 先置关闭中并拒绝新建、基线加载代次校验、卸载/切换用户复位建议状态、异常日志只记异常类型、补充测试与 docstring 对齐）。

## 预防

- 调用大模型做「核心结果 + 附加增强」时，把附加项拆成独立用途与独立状态机；不要让附加产物共享核心超时预算与失败路径。
- 异步后台任务必须同时定义：有界生命周期（TTL + 网关超时）、关闭取消收尾、取消后不留悬挂记录、记录不含敏感原文、单进程约束写入接口文档；`shutdown()` 必须在第一次 `await` 前置关闭标志并拒绝新建，否则收尾窗口内新建的任务会逃过取消。非预期异常日志只记异常类型，不要把 `str(exc)` 当安全文本写日志（可能带简历原文、模型名或密钥）。
- 前端轮询任务要用「代次 + task_id」双校验并在保存成功后的第一个同步点立即失效旧任务；重试绑定本次原文，不读取可能已变的输入框。
- 集成测试后台任务：FastAPI `TestClient` 必须用 `with TestClient(app) as client:` 共享事件循环，并用 autouse fixture 重置进程内单例，否则 `create_task` 跨请求可能丢失。
- 浏览器 QA 用 stub LLM 按提示词系统消息区分主抽取/建议调用，用控制文件调节延迟/失败/空结果，才能稳定复现「建议迟到」与「旧任务串扰」场景；截图与脚本放在临时目录，不改仓库存量构建产物。
