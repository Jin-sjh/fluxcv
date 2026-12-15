# Design

## 目标与边界

在不调用 AI、不依赖 JD 的前提下，让用户能用前端完成：录入经历（写点库）、手动选点、创建快照、导出 Markdown 与纯文本。后端只做一处放宽：快照创建的 `jd` 可选。

## 现状（已核对）

- 点库：`POST /api/points/{user_id}/projects` 建项目（`ProjectCreate`：`name` 必填，`organization`、`role`、`time`、`type` 可选）；`POST /api/points/{user_id}` 建点（`PointCreate`：`project_id`、`line` 必填；`tags`、`metric` 可选；`status` 可为 `draft`、`confirmed`、`locked`）。
- 快照：`POST /api/resumes/{user_id}` 的请求体为 `{title?, scenario?, jd, selection}`，其中 `jd` 目前必填（`JDInput`，`text` 必须非空）。`selection` 为 `[{project_id, point_ids}]`。
- 快照服务：`service.create` 用 `request.jd.company`、`request.jd.position`、`request.jd.text` 写入快照（`jd` 为空时会访问 None，必须单独处理）；`default_title(company, position)` 在两者都空时返回“未命名简历”。
- 导出：`GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text`，响应为 `{resume_id, format, content}`。`markup` 为类 Markdown 协议文本，`text` 为纯文本。渲染已对空岗位做判断。
- 前端：`api-client.ts` 为旧版本，与页面用法对不上（I-009）；本变更新增的调用写在新的方法里，不改动已有方法的签名。

## 决策

1. **快照 `jd` 可选（后端）**：`ResumeCreateRequest.jd` 改为 `Optional[JDInput] = None`。省略时，`create` 显式传入 `company=""`、`position=""`、`text=""`（`SnapshotJD.text` 没有默认值，不能省略）。`jd` 提供时，规则不变（`text` 非空，其他字段的长度限制不变）。
   - 理由：JD 只在 AI 匹配选点时需要，核心功能不应依赖它（决定 E）。
2. **默认标题**：后端不改，无 JD 且未给标题时仍为“未命名简历”。前端在用户未填标题时生成“日期 + 序号”（决定 D）。理由：不为标题再改一条规格。
3. **录入写点库**：录入表单先选或新建项目（`POST .../projects`），再提交点（`POST /api/points/{user_id}`，`status: "confirmed"`，决定 C）。点的 `project_id` 不存在时返回 404（`_require_project`），所以必须先确保项目存在。不写旧的 profile、experience。
4. **旧档案迁移**：工作区提供“迁移旧档案”按钮，调用 `POST /api/points/{user_id}/migrate`，由用户手动触发（决定 B）。
5. **手动选点**：从 `GET /api/points/{user_id}/projects` 与 `GET /api/points/{user_id}` 取数据，按项目分组显示点，用户勾选后形成 `selection`。只有已确认或已锁定的点可以被选中（与快照规格一致，选中非可选状态的点由后端返回错误，前端不预先过滤以外的规则）。
6. **快照列表与详情**：`GET /api/resumes/{user_id}`（摘要列表）与 `GET /api/resumes/{user_id}/{resume_id}`（完整快照）。删除使用已有的删除接口。
7. **导出**：调用 `GET .../export?format=markup` 或 `format=text`，把响应里的 `content` 存为文件：`markup` 存为 `.md`，`text` 存为 `.txt`。Blob 下载沿用现有页面的做法。
8. **入口**：工作区为一个新页面，四个功能（录入、选点、快照、导出）各自有独立入口，无固定顺序。页面不渲染 AI 入口（变更 4 前不存在）。
9. **不删除旧页面与旧接口**（变更 4）。
10. **投递与 PATCH 的边界**：无 JD 的快照投递（submit）时，`company`、`position` 必须由请求给出，否则返回 422 `APPLICATION_INCOMPLETE`，所以投递界面要让用户填写。PATCH 不能把 `jd.text` 清空（保持现有规则）。

## 接口与数据影响

- 后端：仅 `POST /api/resumes/{user_id}` 的请求模型与服务的 JD 处理。响应结构不变。`jd` 省略时的快照，`jd.company`、`jd.position`、`jd.text` 为空字符串。
- 规格：`resume-snapshot` 的“保存简历”需求（主规格标题）改为 MODIFIED：请求体 schema 中 `jd` 可省略，`jd.text` 非空的规则只在提供 `jd` 时适用；其余陈述保持不变；新增一个“不带 JD 保存”的场景。MODIFIED 必须整段复制原需求，再改写这些句子。
- 数据：快照文件格式不变（JD 字段为空字符串即可）。点库格式不变。
- 前端类型：快照请求的 `jd` 改为可选；点库、快照、导出的类型以后端模型为准手工对照。

## 修改点（预计）

- `backend/app/models/resume_snapshot.py`：`ResumeCreateRequest.jd` 改为可选。
- `backend/app/modules/resume_snapshot/service.py`：`create` 处理 `jd` 为空的情况。
- `backend/tests/`：新增无 JD 创建快照的测试，带 JD 的原有测试保持不变。
- `backend/API.md`：快照接口说明中 `jd` 改为可选。
- `frontend/src/app/workspace/`（新页面，路径待定）：录入、选点、快照、导出四个功能。
- `frontend/src/lib/api-client.ts`：新增点库、快照、导出的方法；不改已有方法。
- `frontend/src/types/`：补充点库、快照、导出的类型。
- `.viberigor/changes/core-workspace/specs/resume-snapshot/spec.md`：MODIFIED 条目。

## 检查点

- **CP1（后端）**：快照可省略 `jd`，全部后端测试通过，原有 `jd` 规则的测试不变。
  - 验证：`cd backend && ./venv/Scripts/python -m pytest -q tests`。
- **CP2（前端骨架）**：工作区页面的四个入口可以独立打开；类型检查与 lint 无新增错误。
  - 验证：`npx tsc --noEmit`、`npm run lint`，比较改动文件的消息。
- **CP3（端到端）**：在演示数据副本上，录入 → 手动选点 → 创建快照（无 JD）→ 导出 Markdown 与纯文本，结果正确；`backend/data/` 未改动。
  - 验证：在副本上启动后端，前端指向该后端，逐步操作并记录到 `verification.md`。

## 回归范围

- 快照的投递、复制、同步、删除、列表筛选（已有测试覆盖，应保持通过）。
- 导出渲染的岗位行（岗位为空与非空两种情况）。
- 点库的创建与列表（不改，但工作区会调用）。

## 回退方式

- 后端：恢复 `ResumeCreateRequest.jd` 为必填并还原服务代码（一个提交）。
- 前端：删除工作区页面与新增的 api-client 方法（一个提交）。两者互不依赖，可分别回退。

## 待核对（实现前确认）

- 已核对：导出的 `format` 取值为 `markup`、`text`，响应字段为 `content`（已在上文修正）。`backend/API.md` 第 449 行已是 `markup|text`，无需改。
- `api-client.ts` 中 points、resumes、export 相关方法的签名与后端不一致时，以后端为准，新增方法独立实现。
- 演示数据副本的位置与启动方式（实现阶段确定，不改真实 `backend/data/`）。
