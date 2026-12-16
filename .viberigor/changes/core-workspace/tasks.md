# Tasks

验证命令：后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`（PowerShell：`backend\venv\Scripts\python -m pytest -q tests`）；前端 `cd frontend && npx tsc --noEmit`、`npm run lint`（对改动文件比较消息）。

## 1. 后端：快照允许无 JD（CP1）

- [x] 1.1 写失败测试：快照请求不带 `jd` 时返回 201，`jd.company`、`jd.position`、`jd.text` 为空字符串；带 `jd` 时原有 422 规则的测试保持不变
  - Files: `backend/tests/test_resume_snapshot.py`
  - Steps: 新增一个不带 `jd` 的保存测试；确认 `jd.text` 为空白时的既有测试仍在
  - Verify: 新测试失败（红），原有测试通过
  - Depends on: 无
- [x] 1.2 `ResumeCreateRequest.jd` 改为 `Optional[JDInput] = None`
  - Files: `backend/app/models/resume_snapshot.py`
  - Steps: 只改该字段的类型与默认值，不改 `JDInput` 本身的校验
  - Verify: 1.1 的测试走到服务层（仍因服务层报错而失败）
  - Depends on: 1.1
- [x] 1.3 `service.create` 处理 `request.jd is None`：显式传入 `company=""`、`position=""`、`text=""`；标题保持 `default_title` 的既有结果
  - Files: `backend/app/modules/resume_snapshot/service.py`
  - Steps: 在构造 `SnapshotJD` 前分支；不改 `default_title`
  - Verify: 1.1 的测试通过；带 `jd` 的快照结果与改动前一致
  - Depends on: 1.2
- [x] 1.4 更新快照接口说明：`jd` 可省略，省略时字段为空
  - Files: `backend/API.md`（快照接口章节）
  - Steps: 只改 `jd` 相关的描述与示例
  - Verify: `grep -n "jd" backend/API.md` 在快照章节中体现可选
  - Depends on: 1.3
- [x] 1.5 全量后端测试通过（CP1）
  - Files: 无
  - Verify: 后端全量 pytest 通过；通过数不低于改动前的基线（执行时记录实际数字）
  - Depends on: 1.4

## 2. 前端：类型与接口

- [x] 2.1 类型：快照请求的 `jd` 改为可选；点库（`ProjectCreate`、`PointCreate`）、快照、导出（`ResumeExport`）的类型与后端模型对照
  - Files: `frontend/src/types/`
  - Steps: 以 `backend/app/models/` 为准手工对照，不做生成
  - Verify: `npx tsc --noEmit` 无新增错误
  - Depends on: 1.2
- [x] 2.2 在 api-client 新增点库、快照、导出的方法，不改已有方法的签名
  - Files: `frontend/src/lib/api-client.ts`
  - Steps: 新方法独立实现；导出方法读取响应的 `content`；`format` 取值为 `markup` 或 `text`
  - Verify: `npx tsc --noEmit` 无新增错误；新方法的 URL 与后端路由一致（`routes/point_library.py`、`routes/resume_snapshot.py`、`routes/resume_export.py`）
  - Depends on: 2.1

## 3. 前端：工作区页面（CP2）

- [x] 3.1 页面骨架：新路由，四个入口（录入、手动选点、快照、导出）各自可直接打开；不渲染 AI 入口
  - Files: `frontend/src/app/workspace/page.tsx`（路径实现时确认）
  - Steps: 入口之间没有前置条件；空状态正常显示
  - Verify: 页面可以打开；`npm run lint` 对新文件无消息
  - Depends on: 2.2
- [ ] 3.2 录入：选择或新建项目，提交点（`status` 为 `confirmed`）
  - Files: 工作区页面的录入组件（同目录）
  - Steps: 先确保项目存在；提交失败时显示后端返回的错误
  - Verify: 录入后点库新增对应记录（在副本上验证，见 4.1）
  - Depends on: 3.1
- [ ] 3.3 “迁移旧档案”按钮：仅在用户点击时调用 `POST /api/points/{user_id}/migrate`
  - Files: 工作区页面
  - Steps: 不在挂载时调用；显示迁移结果计数
  - Verify: 打开页面不产生请求（浏览器网络记录确认）
  - Depends on: 3.1
- [ ] 3.4 手动选点：按项目分组列出点，只允许勾选 `confirmed` 与 `locked` 的点
  - Files: 工作区页面的选点组件
  - Steps: 草稿与归档的点不可勾选；形成 `selection`，不包含 JD
  - Verify: 不填写 JD 也能提交选择
  - Depends on: 3.1
- [ ] 3.5 快照：用选择创建快照（无 JD；标题为空时按规格生成 `YYYY-MM-DD #N`），列表，删除
  - Files: 工作区页面的快照组件
  - Steps: 标题序号按当天已有快照数加一；删除后刷新列表
  - Verify: 创建无 JD 快照返回 201；标题格式符合规格
  - Depends on: 2.2、3.4
- [ ] 3.6 导出：`markup` 存为 `.md`，`text` 存为 `.txt`，文件内容为响应的 `content`
  - Files: 工作区页面的快照或导出组件
  - Steps: 使用 Blob 下载；不提供 PDF 或 Word
  - Verify: 下载文件扩展名与内容正确（在副本上验证，见 4.1）
  - Depends on: 2.2、3.5
- [ ] 3.7 CP2：类型检查与 lint 通过
  - Files: 无
  - Verify: `npx tsc --noEmit` 0 个错误；`npm run lint` 对改动文件无新消息
  - Depends on: 3.1–3.6

## 4. 端到端与收尾（CP3）

- [ ] 4.1 在演示数据副本上启动后端，走通：录入 → 手动选点 → 创建快照（无 JD）→ 导出 Markdown 与纯文本；把结果记入 `verification.md`
  - Files: `verification.md`（本变更目录）
  - Steps: 副本位置在实现时确定；前端指向副本后端
  - Verify: 每一步有记录；导出内容与接口响应一致
  - Depends on: 3.7、1.5
- [ ] 4.2 确认 `backend/data/` 与 `frontend/dist` 未被本变更改动
  - Files: 无
  - Verify: `git status` 中这两处没有本次改动产生的新条目
  - Depends on: 4.1
- [ ] 4.3 验收 1–10 逐条取证，写入 `verification.md`
  - Files: `verification.md`
  - Verify: 每条验收有对应的证据（测试名、命令输出或试跑记录）
  - Depends on: 4.1、4.2
