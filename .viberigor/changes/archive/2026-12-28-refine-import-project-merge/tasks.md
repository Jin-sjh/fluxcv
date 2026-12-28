# Tasks

## 1. 后端匹配规则与测试

- [x] 1.1 新增匹配规则与排序测试
  - Files: `backend/tests/test_resume_import_matching.py`
  - Steps: 先写失败测试覆盖截图案例（`name_prefix` + `same_org_time`）、名称包含 `name_contains`、空时间不触发 `same_org_time`、2 字短名称不误命中、加权分排序（共享名称键候选排在普通相似候选前）
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_matching.py` 先失败后通过
- [x] 1.2 实现匹配原因与排序
  - Files: `backend/app/modules/resume_import/matching.py`
  - Steps: 增加 `PROJECT_NAME_KEY_MIN_CHARS = 4`、`_name_reasons`、`_project_reasons` 的 `same_org_time`、`_match_score` 与 `(priority, score)` 排序；保持 `existing` 判定、点匹配与最多 3 个候选不变
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_matching.py tests/test_resume_import_extract.py tests/test_resume_import_flow.py` 通过
- [x] 1.3 后端全量回归
  - Files: `backend/`（只读运行）
  - Steps: 运行全量 pytest，对照基线确认无新增失败
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests` 通过

## 2. 前端目标项目选择器

- [x] 2.1 新增搜索分组选择器组件
  - Files: `frontend/src/app/workspace/project-target-picker.tsx`
  - Steps: 导出 `REASON_LABELS` 与 `ProjectTargetPicker`；推荐匹配/全部项目分组、搜索（名称/类型/组织/角色/时间/点描述）、元信息与点数、无推荐与无结果/空库提示、键盘上下与 Esc 仅关下拉（window 捕获阶段）
  - Verify: `npx tsc --noEmit`、`npm run lint`
- [x] 2.2 面板替换与 props 传递
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`、`ai-panel.tsx`、`library-panel.tsx`
  - Steps: `ResumeImportPanel` 接收 `projects`/`points`；「并入已有项目」时渲染 `ProjectTargetPicker` 与 `MergeTargetSummary`，移除旧 `Select` 与本地原因文案；两个父面板传入已有 `projects`/`points`
  - Verify: `npx tsc --noEmit`、`npm run lint`
- [x] 2.3 前端静态检查与构建
  - Files: `frontend/`（只读构建）
  - Steps: 运行 lint、tsc、build，构建后还原 `frontend/dist`
  - Verify: lint 0 错误 0 警告、tsc 退出码 0、build 成功

## 3. 验证、文档与归档

- [x] 3.1 真浏览器 QA
  - Files: `%TEMP%\opencode\s64-qa\qa.py`（临时脚本与截图，不入库）
  - Steps: 登录 demo 工作区打开导入简历，拦截抽取/提交接口走截图场景（无候选 + 有推荐候选）；验证无推荐时列出全部 6 个项目、元信息与点数、按组织/点描述搜索、无结果提示、选择与对照摘要、推荐分组与去重、键盘上下、Esc 保留外层弹窗、提交请求携带 `existing_project_id`、无控制台/页面错误
  - Verify: `backend\venv\Scripts\python -X utf8 %TEMP%\opencode\s64-qa\qa.py` 全部断言通过
- [x] 3.2 规格、API 文档与变更归档
  - Files: `.viberigor/specs/resume-import/spec.md`、`backend/API.md`、`.viberigor/changes/refine-import-project-merge/**`、`.viberigor/changes/archive/2026-12-28-refine-import-project-merge/**`、`.viberigor/state/workflow-state.md`、`.viberigor/artifacts/project/context/baseline.md`
  - Steps: 合并规格 delta 到正式规格；API.md 10.3 补匹配原因；写 verification.md/knowledge.md；归档需求目录；更新执行记录与测试基线；本地提交并检查提交信息
  - Verify: `sh tools/check-commit-msg.sh --range 6a9cef0..HEAD` 通过；工作区仅剩既有运行时产物
