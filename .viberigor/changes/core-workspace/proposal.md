# Proposal

## Why

核心先行方案（`docs/ideas/fluxcv-core-first.md`）：求职者不配置任何 AI 也能录入经历、手动选点、创建快照并导出简历。JD 只在 AI 匹配选点时需要，核心功能不应依赖 JD。

当前问题：
- 前端主流程（`/resume`）全部依赖 AI 接口，不依赖 AI 的确定性接口（点库、快照、导出）在前端没有任何调用方。
- 录入（`/onboarding`）仍写旧的 profile、experience 结构，不写点库。
- 快照创建要求 `jd.text` 必填，没有 JD 就无法手动选点创建快照。这是后端契约的问题，本变更一并解决。

## Classification

- **Type**: feature（新的工作区页面，把已有后端能力接到前端；放宽快照的 JD 要求）
- **Level**: L3。C3：新页面，录入改为写点库，涉及点库、快照、导出三组接口。R3：写入用户的点库与快照（含个人信息）；修改快照的请求契约。

## What Changes

- 新增核心工作区页面，四个功能各自有独立入口，没有固定顺序：
  - **录入**：新增经历或项目描述，写入点库（`POST /api/points/{user_id}`，已有接口）。
  - **手动选点**：按项目分组列出点库中的点，用户勾选；不依赖 JD，不依赖 AI。
  - **快照**：用所选点创建草稿（`POST /api/resumes/{user_id}`），列出、查看、删除（已有接口）。
  - **导出**：Markdown 与纯文本，调用 `GET /api/resumes/{user_id}/{resume_id}/export?format=...`（已有接口）。导出文件名的扩展名与内容一致：`.md` 或 `.txt`。
- **后端（小改动）**：`POST /api/resumes/{user_id}` 的 `jd` 改为可选。省略时快照的 `company`、`position`、`text` 均为空字符串。`jd` 提供时，规则与现在相同（`jd.text` 非空）。这需要 `resume-snapshot` 规格的 MODIFIED 条目。
- **标题**：后端的默认标题保持不变（无 JD 时为“未命名简历”）。前端在用户未填标题时生成“日期 + 序号”（决定 D），不改后端规格。

## Existing Behavior To Preserve

- 点库接口、导出接口不变。
- 快照接口只放宽 `jd` 为可选，请求体其他字段、响应结构、其他规则（投递、复制、同步、删除）不变。
- 导出渲染已对空岗位做判断（岗位为空时不输出 `target` 与“目标岗位”行），不需要改。
- 旧的 `/onboarding`、`/resume`、`/chat` 页面和对应的后端接口在本变更中不删除，留给变更 4。
- 演示数据（`backend/data/`）不被修改：验证只在副本上进行。

## Acceptance Criteria

1. 未配置任何 Key、未填写任何 JD 时，录入 → 手动选点 → 创建快照 → 导出 Markdown 与纯文本可以完整走通（在演示数据副本上验证）。
2. 工作区的每个功能都能直接进入，不要求先完成其他步骤。
3. 录入的经历写入点库，点的状态与点库规格一致；旧档案结构不被修改。
4. 手动选点的结果原样冻结进快照；未勾选的点不出现在导出结果中。
5. Markdown 与纯文本分别调用对应的 `format`，下载文件的扩展名分别为 `.md` 和 `.txt`，内容与接口返回一致。
6. 快照请求不带 `jd` 时返回 201，`jd.company`、`jd.position`、`jd.text` 为空；带 `jd` 时，原有的 422 规则不变。
7. 工作区在没有 Key 时正常工作，不显示 AI 入口，也不报错。
8. 后端测试全部通过，并新增“无 JD 创建快照”和“带 JD 规则不变”的测试；执行时以实际基线为准。
9. 前端 `tsc --noEmit` 为 0 个错误；`npm run lint` 对改动文件无新消息。
10. 在演示数据副本上完成一次端到端试跑，并在 `verification.md` 中记录。

## Decisions Confirmed

- **A. 录入入口**：在工作区内新建录入表单，写点库；旧 `/onboarding` 保留到变更 4。
- **B. 旧档案迁移**：工作区提供“迁移旧档案”按钮，由用户手动触发，不自动执行。
- **C. 手动录入的点的初始状态**：`confirmed`。
- **D. 快照标题**：用户未填时，前端生成“日期 + 序号”，用户可修改。
- **E. 快照允许无 JD**：后端 `jd` 改为可选（用户确认）。

## Capabilities

### New Capabilities
- `core-workspace`：核心工作区的入口、录入、手动选点、快照与导出的用户行为。

### Modified Capabilities
- `resume-snapshot`：`POST /api/resumes/{user_id}` 的 `jd` 改为可选，省略时岗位与 JD 文本为空。其他需求不变。

## Impact

- **前端**：新增工作区页面（路由待定）；调用点库、快照、导出接口；默认标题生成。
- **api-client 风险**：`frontend/src/lib/api-client.ts` 是从旧构建恢复的旧版本，与页面用法对不上（前端目录规则，I-009）。动它之前先核对 points、resumes 相关方法的签名，并与 `backend/app/models/` 对照。
- **类型**：前端类型（`frontend/src/types/`）需与点库、快照、导出的模型一致；快照请求的 `jd` 在类型中改为可选。
- **后端**：`app/models/resume_snapshot.py` 的 `ResumeCreateRequest.jd` 改为可选；`app/modules/resume_snapshot/service.py` 的创建逻辑处理空 JD；测试；`backend/API.md` 更新快照接口说明。
- **数据**：验证只在演示数据副本上进行；真实 `backend/data/` 不改。
- **不包含**：AI 增强（JD 匹配选点、导入抽取、缺口追问，变更 4）；模型配置（变更 3）；旧页面与旧接口的删除（变更 4）。
