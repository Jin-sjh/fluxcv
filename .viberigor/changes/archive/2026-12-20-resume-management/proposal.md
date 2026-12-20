# Proposal

## Why

项目目前没有独立的简历管理入口。全部简历只能从编辑页右侧抽屉的「快照」标签看到，而这个标签同时承担「用选点创建快照」和「简历列表 / 查看 / 删除」，编辑页左上角的「我的简历」点下去也只是打开抽屉并切到「快照」，看起来像返回列表却仍停在当前简历编辑页。用户找不到统一管理全部简历（草稿、已投递、已淘汰）的地方，也无法在界面上完成重命名、标记已投递、标记已淘汰、复制等后端已经支持的操作。

## Classification

- **Type**: feature
- **Level**: L2（C2 前端单一模块内的页面新增与交互调整，不改后端；R2 不改接口契约与数据结构，全部走既有已测试接口，可回滚）

## What Changes

- 新增独立路由 `/resumes` 作为「我的简历」管理页：
  - 列表展示当前用户的全部简历（后端默认顺序，最新保存在前）：标题、状态徽标（草稿 / 已投递 / 已淘汰）、场景、JD 公司与岗位、创建与更新时间；已投递的行显示投递信息（公司、岗位、渠道、投递时间）。
  - 顶部操作：返回编辑（跳 `/workspace`）、新建简历（调用 `POST /api/resumes` 创建空白草稿，成功后直接进入 `/workspace?resume_id=<新 id>`）。
  - 每行按状态提供操作：
    - 草稿：编辑（跳 `/workspace?resume_id=<id>`）、重命名（弹窗改标题，调用 `PATCH /api/resumes/{user_id}/{resume_id}`）、标记已投递（弹窗填写公司、岗位、投递时间、渠道，默认带出 JD 公司与岗位和当前时间，调用 `POST .../submit`）、复制（`POST .../copy`）、删除（确认后 `DELETE`）。
    - 已投递：查看（跳只读编辑页）、复制、标记已淘汰（确认后 `POST .../archive`）、删除。
    - 已淘汰：查看、复制、删除。
  - 列表加载中、空列表、加载失败与重试、操作进行中禁用、操作失败错误提示；操作成功后刷新列表。
- 编辑页左上角「我的简历」从「打开抽屉的快照标签」改为跳转 `/resumes`；当前简历有未保存修改时先确认，取消则留在编辑页且修改不丢失。编辑页加载失败页的「我的简历」链接也改为 `/resumes`。
- 首页导航栏增加「我的简历」入口，链接 `/resumes`。
- 工作区右侧抽屉「快照」标签只保留「用当前手动选中的点创建快照」卡片，并增加「前往简历管理」入口；移除快照列表、查看详情和删除（这些能力迁到 `/resumes`）。抽屉「导出」标签仍使用快照列表。
- 前端 `api-client` 与类型补齐既有后端接口的调用方法与请求类型：`submitResumeSnapshot`（投递）、`archiveResumeSnapshot`（淘汰）、`copyResumeSnapshot`（复制）。
- 同步 `项目说明文档.md`、`README.md` 中的路由与入口说明。

## Existing Behavior To Preserve

- 编辑页 `/workspace` 与 `?resume_id=<id>` 的打开规则、自动创建空白草稿、`submitted`/`archived` 只读、源码与表单双向同步、保存、导出 `.md`、空白草稿改场景（依据：`.viberigor/specs/resume-editor/spec.md`、`frontend/src/app/workspace/page.tsx`、`resume-editor.tsx`）。
- 工作区抽屉四个入口（录入、手动选点、快照、导出）相互独立、`?tab=entry|select|snapshot|export` 展开并定位、收起保留面板状态、AI 增强区域与无 Key 可用（依据：`.viberigor/specs/core-workspace/spec.md`、`frontend/src/app/workspace/page.tsx`）。
- 抽屉「快照」用所选点创建快照：校验至少选一个点、默认标题 `YYYY-MM-DD #N`、可选场景、创建成功提示（依据：`frontend/src/app/workspace/snapshot-panel.tsx`、`core-workspace` 规格）。
- 抽屉「导出」标签的 Markdown 与纯文本导出（依据：`frontend/src/app/workspace/export-panel.tsx`、`resume-export` 规格）。
- 后端简历快照全部接口契约与行为不变（依据：`.viberigor/specs/resume-snapshot/spec.md`、`backend/tests/test_resume_snapshot.py`）。
- 管理令牌输入弹窗与 401/503 处理（依据：`frontend/src/components/admin-token-gate.tsx`）；首页原有内容与「进入工作区」入口；静态导出构建（`frontend/next.config.mjs` 的 `output: 'export'`）。

## Acceptance Criteria

1. 打开 `/resumes`：显示当前用户的全部简历列表（最新在前），每行显示标题、状态、场景、JD 公司与岗位、创建与更新时间；已投递的行显示投递信息（公司、岗位、渠道、投递时间）；没有简历时显示空列表提示；加载失败显示错误与重试入口。
2. 编辑页左上角「我的简历」跳转到 `/resumes`（不再打开抽屉）；当前简历有未保存修改时先确认，取消则留在当前简历且修改没有丢失。
3. 首页导航栏出现「我的简历」链接，点击进入 `/resumes`。
4. 管理页点击「新建简历」：调用 `POST /api/resumes`（`selection: []`，默认标题与默认场景），成功后跳到 `/workspace?resume_id=<新 id>` 并显示编辑页。
5. 管理页草稿行：编辑跳 `/workspace?resume_id=<id>`；重命名弹窗修改标题后调用 `PATCH` 并刷新列表；标记已投递弹窗默认带出 JD 公司、岗位与当前时间，确认后调用 `POST .../submit`，状态变为已投递且列表显示投递信息；复制调用 `POST .../copy` 后列表出现新草稿「原标题（副本）」；删除确认后调用 `DELETE` 并从列表消失。
6. 管理页已投递行：查看跳只读编辑页；标记已淘汰确认后调用 `POST .../archive`，状态变为已淘汰；复制与删除可用。已淘汰行：查看、复制、删除可用，不显示编辑、投递与淘汰按钮。
7. 投递弹窗公司或岗位为空时阻止提交（或显示后端 422 `APPLICATION_INCOMPLETE` 错误），简历状态不变。
8. 工作区抽屉「快照」标签只显示创建快照卡片和「前往简历管理」入口，不再显示快照列表、查看详情和删除；用选点创建快照成功后仍显示成功提示。
9. 抽屉「导出」标签的 Markdown 与纯文本导出仍可用。
10. 前端 `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过且静态路由包含 `/resumes`（运行后按前端目录规则还原 `frontend/dist`）；后端 `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过。
11. 在隔离数据副本上用浏览器实测验收条件 1–9。

## Capabilities

### New Capabilities

- `resume-management`: 独立的「我的简历」管理页，列出全部简历，支持新建、打开、重命名、标记已投递、标记已淘汰、复制与删除。

### Modified Capabilities

- `core-workspace`: 「快照创建与管理」——抽屉快照标签只保留用所选点创建快照与前往简历管理入口，快照列表、查看与删除迁到管理页；相关场景改指管理页。
- `resume-editor`: 「编辑页与实时预览」「进入工作区时打开简历」——「我的简历」改为跳转 `/resumes` 并在有未保存修改时确认；原抽屉快照列表相关的场景改指管理页。

## Impact

- 前端：新增 `frontend/src/app/resumes/page.tsx`；修改 `frontend/src/app/workspace/resume-editor.tsx`、`frontend/src/app/workspace/page.tsx`、`frontend/src/app/workspace/snapshot-panel.tsx`、`frontend/src/app/page.tsx`、`frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`。
- 后端：无改动；复用既有 `/api/resumes` 列表、修改、投递、淘汰、复制与删除接口。
- 文档：`项目说明文档.md`、`README.md` 的路由与入口说明；规格同步更新 `.viberigor/specs/`。
- 存量数据：无迁移，现有简历文件照常读取。

## 假设

- 管理页路由为 `/resumes`。
- 管理页「返回编辑」链接为 `/workspace`，沿用现有打开规则（最近草稿，没有则新建空白草稿）。
- 列表不过滤、不分组，全部状态混排，顺序取后端列表默认顺序。
- 投递弹窗字段：公司（必填）、岗位（必填）、投递时间（必填，默认当前本地时间）、渠道（选填）；提交时投递时间转为 ISO 字符串。
- 重命名用弹窗输入框，去首尾空白后不能为空。
- 复制、删除、淘汰成功后留在管理页并刷新列表，不跳转。
- 已投递与已淘汰简历在管理页的「查看」进入只读编辑页，与现有只读规则一致。
