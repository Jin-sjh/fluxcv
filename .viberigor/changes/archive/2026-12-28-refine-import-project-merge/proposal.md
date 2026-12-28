# Proposal

## Why

完整简历导入时，把抽取项目切到「并入已有项目」后目标项目下拉为空：界面只渲染后端 `match.candidates`，而截图案例抽取名称「香港钱包前端基础设施、AI Coding 研发提效」与点库「香港钱包（WeChat Pay HK）」名称相似度仅约 0.27，虽然组织同为腾讯科技（深圳）有限公司、时间同为 2026.05–2026.09，但角色不同（前端开发工程师 vs 前端开发实习生），后端只给出 `match.kind = new`、`candidates = []`，下拉里没有任何可选项目。

即使有少量候选，下拉也只显示项目名，无法看到组织、角色、时间、项目类型、经历点数量，也无法搜索或在点库全部项目中手动选择同一个项目的不同版本描述。

## Classification

- **Type**: bugfix / ux
- **Level**: L2（C2 跨前后端局部改动：后端匹配规则元数据 + 前端选择器组件与传参；R2 仅去重标注与界面交互，不写数据、不改保存契约）

## What Changes

1. 后端确定性匹配（`backend/app/modules/resume_import/matching.py`）增强 `possible_duplicate` 原因：
   - 名称归一后较短名称至少 4 个字符且被另一名称包含 → `name_contains`；
   - 名称归一后共同前缀至少 4 个字符 → `name_prefix`；
   - 组织与时间非空且归一后全等、角色不同 → `same_org_time`；
   - `existing` 仍仅由 `same_name` 或 `same_org_role_time` 触发；
   - 候选排序改为 `existing` 优先，再按加权匹配分降序（相似度 + `name_contains` 0.5 + `name_prefix` 0.25 + `same_org_time` 0.6），最多返回 3 个。
2. 前端新增可搜索分组目标项目选择器 `ProjectTargetPicker`：
   - 顶部「推荐匹配」显示后端候选与中文匹配原因；下面「全部项目」始终列出点库全部项目并可搜索；
   - 无推荐候选时给出提示并列出全部项目，不再出现空下拉；
   - 选项显示项目类型、组织、角色、时间与经历点数量；支持按名称、组织、角色、时间、类型、经历点描述搜索；
   - 选择后显示并入对照摘要（目标项目、已有经历点数量、抽取项目及元信息）；
   - 支持键盘上下键与 Esc，Esc 只关闭下拉并保留外层「工作区功能」弹窗。
3. `ai-panel.tsx` 与 `library-panel.tsx` 把已有的 `projects`、`points` 传给 `ResumeImportPanel`，替换原 `Select`。
4. 同步 `resume-import` 正式规格与 `backend/API.md` 的匹配原因说明；补后端测试与浏览器 QA。

## Existing Behavior To Preserve

- `match.kind` 取值与 `existing` 判定（`same_name` / `same_org_role_time`）不变；最多 3 个候选。
- 点重复标注（含归档点与本次导入内去重）、默认决策「命中跳过、未命中新建/导入」、确认保存前不写点库的策略不变。
- `POST /api/import/{user_id}/commit` 的请求/响应结构、写入语义与校验不变；不自动合并或覆盖已有数据。
- 前端统一输入框、单条导入、AI 不可用路径及档案合并行为不变。
- 不修改前后端数据结构与持久化数据。

## Acceptance Criteria

1. 截图案例（香港钱包同名不同版本描述、同组织同时间不同角色）返回 `possible_duplicate`，候选含 `name_prefix` 与 `same_org_time`，不再为 `new`/空候选。
2. 名称包含（短名称 ≥4 归一字符）、名称前缀、仅组织+时间命中均有测试断言；短名称不误命中；`existing` 候选优先且加权分排序符合预期。
3. 切到「并入已有项目」后，无论有无推荐候选，选择器均能打开并列出点库全部项目；无推荐时显示提示。
4. 选择器支持搜索项目名/组织/角色/时间/类型/经历点描述、展示精细元信息与点数、选择后显示并入对照摘要、空库/无结果有明确提示；Esc 只关下拉不关外层弹窗。
5. 选择目标项目后「确认保存」请求携带 `action = "merge"` 与 `existing_project_id`、所选点按原逻辑提交。
6. 前端 `npm run lint`（0 错误 0 警告）、`npx tsc --noEmit`、`npm run build` 通过并还原 `frontend/dist`；后端全量 `pytest -q tests` 通过；规格与 API 文档同步。

## Capabilities

### Modified Capabilities

- `resume-import`：修改「去重标注与逐项选择」中的项目匹配原因、候选排序与并入目标项目选择交互。

## Impact

- 后端：`backend/app/modules/resume_import/matching.py`、`backend/tests/test_resume_import_matching.py`、`backend/API.md`。
- 前端：`frontend/src/app/workspace/project-target-picker.tsx`（新增）、`resume-import-panel.tsx`、`ai-panel.tsx`、`library-panel.tsx`。
- 规格：`.viberigor/specs/resume-import/spec.md`。
- 数据与外部调用：无结构变化、无新增接口、无持久化数据变化。
