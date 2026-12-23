# Verification

## 任务验证

### 1.1 文件解析依赖与文本提取接口

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_extraction.py`
- 结果：18 passed (9.83s)
- 测试覆盖：
  - `.md`/`.txt` utf-8-sig/gb18030 解码
  - `.pdf` pypdf 逐页提取
  - `.docx` zipfile + ElementTree 段落/表格
  - 校验矩阵：UNSUPPORTED_FILE_TYPE / IMPORT_FILE_TOO_LARGE / EMPTY_FILE / PARSE_FAILED / NO_TEXT_EXTRACTED
  - 文件名路径穿越（basename 提取）
  - 401 未登录 / 403 跨用户
  - 日志不含原文
- 全量测试：其他测试文件存在既有超时问题（非本次引入），本任务定向测试全绿

### 1.2 原文存快照接口与路由级结构校验

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_source.py`
- 结果：17 passed (7.57s)
- 测试覆盖：
  - 显式 scenario 创建草稿快照，markup 逐字保留（含首尾空白、混合换行）
  - `GET /api/resumes/{uid}/{id}/source` 与 `GET .../export?format=markup` 逐字返回
  - 档案默认场景回退（未传 scenario 时用 `default_scenario`）
  - 标题去空白 >100 字 → 422，不建快照
  - 无 scenario 且无默认 → 400 SCENARIO_REQUIRED
  - 非法 scenario / 多余字段 / 类型错误 → 422 INVALID_IMPORT_INPUT（`_ImportRoute`）
  - 文本空 / 纯空白 / 超 100000 字 → 422
  - 失败前后 DATA_DIR 文件列表不变
  - 401 未登录 / 403 跨用户
- 1.1 + 1.2 合并：35 passed (16.64s)

### 2.1 抽取清洗与去重匹配纯函数

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_cleaning.py tests/test_resume_import_matching.py`
- 结果：32 passed (0.23s)
- 测试覆盖：
  - 清洗：控制字符/空白折叠、project name 空丢弃、非法 type 回退 other、tags 去空去重/单标签≤20/最多5、metric 空或>100→null、按 line 去重、20 项目/每项目 20 点上限、宽松顶层 null/非列表
  - 匹配：norm（去空白标点 casefold）、SequenceMatcher 相似度；项目 same_name/same_org_role_time→existing、similar_name≥0.75→possible_duplicate、候选按相似度降序≤3；点 existing（含归档）/possible_duplicate≥0.85/本次导入内重复
  - 建议更新资格：目标存在于快照、source=ai、非 locked/archived、至少一字段清洗后不同、new 仅变化字段、expected_version
- 1.1–2.1 合并：67 passed (15.07s)

### 2.2 注册 resume_import 用途并实现经历抽取接口

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_extract.py tests/test_llm_purposes.py`
- 结果：29 passed (9.06s)
- 测试覆盖：
  - 合法文本返回项目/点候选、去重标注与建议更新；只抽经历类段落
  - 抽取前后 `markup`/`modules`、点库文件、`GET /api/profile/{user_id}` 不变
  - 伪造 `DATA_BEGIN`/`DATA_END` 边界标记经清洗不出现在送模数据块外
  - `TEXT_TOO_LONG`（>30000 字）422 中文含「仍可保存快照」且不调模型
  - 空白/非法结构 422 `INVALID_IMPORT_INPUT` 且不调模型
  - 模型空经历段返回 200 空列表
  - 503 `LLM_NOT_CONFIGURED`；502 `LLM_FAILED` `details.reason`（timeout/upstream_error/invalid_output）
  - 错误与日志不含密钥、上游原文、模型名、输入原文
  - 401/403
  - `test_llm_purposes.py` 更新为六项用途并断言 `resume_import == ("instructor", 120, 3, 0.2)`
- 1.1–2.2 + 用途测试合并：96 passed (22.00s)；LLM 相关回归 100 passed

### 2.3 点库导入写入方法 add_import_points

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_point_library_import.py tests/test_point_library.py tests/test_point_api.py`
- 结果：95 passed (14.38s)；定向 8 passed
- 测试覆盖：
  - 新建点 `status=draft`、`source=ai`、`version=1`、`updated_by=human`，历史 `actor=human`/`action=import`
  - tags 走 `_normalize` 并记录待归位标签
  - 按 `(project_id, line_key)` 对全部状态（含归档）去重、同批次内去重
  - 不改动已有项目与点（内容、来源、状态、版本不变）
  - 项目不存在返回 404 `PROJECT_NOT_FOUND`
  - 空项/全跳过不写盘
- 现有 `point_library` 与 `point_api` 测试不变

### 2.4 确认保存接口 commit：新建、并入、跳过与重试对账

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_commit.py`
- 结果：17 passed (8.27s)
- 测试覆盖：
  - 请求结构非法（`action`/`type` 枚举、字段缺失/多余、类型错误）→ 422 `INVALID_IMPORT_INPUT` 固定中文、不回显输入值、整体不执行
  - `resume_id` 不存在/非本人 → 404 `RESUME_NOT_FOUND`
  - `projects` 与 `updates` 均空 → 200 空结果
  - 新建项目与点（`client_key`→`project_id`、`draft`+`ai` v1、历史 `actor=human`/`action=import`、草稿可见）
  - 并入项只向所选已有项目加点、不新建项目、已有项目字段不变
  - 跳过项不写入；重复描述（含同提交重复）进入 `skipped_points`
  - 逐项非法（名称空白、点内容空/超长、标签超限、量化超长、并入缺 ID/目标不存在/非本人）进入 `failed_items` 且其他项照常
  - 重试提交名称/组织/角色/时间归一全等的同一项目复用现有项目（`reused_existing=true`）不重复建
  - 401/403
- 导入相关测试合并：121 passed (40.76s)

### 2.5 commit 建议更新写入与冲突/资格校验

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_updates.py`
- 结果：10 passed (4.87s)
- 测试覆盖：
  - `confirm=false` 不写入
  - `confirm=true` 且版本未变时复用 `update_point`（actor `human`），只写变化字段并带 `expected_version`，version+1、版本历史、来源 `ai`→`ai_edited_by_human`、`metric: null` 清空生效，`updated_points` 返回更新后的 `ExperiencePoint`
  - 版本已变 → `failed_items` 原因 `conflict` 不写入
  - 目标点不存在/来源变人工/被锁定/归档 → `failed_items` 原因 `ineligible` 不写入
  - 与新建/并入项混合时各项独立、部分失败不影响其它项
  - `updates` 结构非法 → 422 `INVALID_IMPORT_INPUT` 且整体不执行
- 2.4 + 2.5 合并：27 passed (12.89s)

### 2.6 后端端到端走查与文档同步

- 测试命令：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_flow.py`
- 结果：3 passed (2.24s)
- 测试覆盖：
  - `.md` 上传 `extract` → `source` → `extract-experience` → `commit`（新建 2 点）→ 断言 `GET source` 与 `export?format=markup` 逐字一致、抽取未改 `markup`、`GET /api/profile/{user_id}` 不变、`GET /api/points?status=draft` 可见 `draft`+`ai` 点、重复提交跳过不重复
  - 失败路径（不支持类型/解析失败）不留快照与点
  - 回归确认既有同步会清空导入快照 `markup`（已知限制，不改 `sync`）
- 文档同步：`backend/API.md` 新增第 10 节（4 端点、5 MB 与支持类型、会话与归属校验、错误码、无公开文件访问地址、已知限制）；`README.md`「导入抽取」相关描述改为「完整简历导入」并说明单条经历导入保留
- 导入相关测试合并：134 passed (43.34s)
- 全量后端测试：`cd backend && ./venv/Scripts/python -m pytest -q tests` → 1476 passed, 1 skipped (267.43s)；此前 120s/180s 超时系全量耗时约 4.5 分钟所致，非测试挂起

### 3.1–3.4 前端：API 客户端、共享 hook、导入界面与两入口

- 验证命令：`cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build`，均通过（退出码 0，eslint 无警告/错误）；构建后按规则还原 `frontend/dist` 且 `git status --short -- frontend/dist` 为空
- 3.1：`types/index.ts` 补齐 D7 契约类型；`api-client.ts` 新增 `extractImportFile`（raw fetch + FormData，仅 `sessionHeaders()`）、`saveImportSource`、`extractImportExperience`、`commitImport`
- 3.2：`use-resume-import.ts` 共享 hook（读一次 `getProfile` 取 `default_scenario`，401/404 时初始未选；文本/标题/场景/文件名状态；上传提取、保存原文、有 AI 时保存后抽取、抽取失败保留快照并可重新抽取；`aiAvailable=false` 不发 `extract-experience`）；`resume-import-panel.tsx` 模式标签「完整简历导入」（默认）与「单条经历导入」（渲染既有 `import-panel.tsx`）
- 3.3：预览区项目卡片可编辑、匹配 Badge 与候选/原因、跳过/并入/新建选择、点重复 Badge 与跳过/导入、建议更新旧/新值与默认不勾选的确认复选框、确认保存与结果区、部分失败保留未完成项与 `client_key→project_id` 映射及「重试保存剩余项」、成功提示与刷新点库
- 3.4：`page.tsx` 一次 `useResumeImport` 共享状态传给 `LibraryPanel` 与 `AiPanel`；`library-panel.tsx` 摘要条「新建项目」旁常驻「导入简历」（`FileUp`），内联展开不改 URL；`ai-panel.tsx` 标签「导入抽取」→「完整简历导入」并渲染共享面板；`git grep -n "导入抽取" -- frontend/src` 无残留
- 行为验收由 4.1 隔离浏览器走查覆盖（前端无自动化测试框架）
