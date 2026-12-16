---
modules: [backend/resume_snapshot, frontend/workspace, frontend/api-client, workflow/spec-sync]
tags: [核心工作区, 快照, 可选jd, 无JD, 导出, 端到端, 前端测试缺口, 规格一致性, 正式规格Purpose]
problem_type: 功能
---

# 经验记录：核心工作区（core-workspace）

## 现象

1. 阶段 1 曾判断“无 JD 也能创建快照”，阶段 2 核对发现 `ResumeCreateRequest.jd` 必填且 `JDInput.text` 非空，改为允许无 JD（决定 E）后才落地。
2. 前端没有自动化测试框架：规格一致性检查发现“项目不存在”“当天已有 2 份快照 → #3”“删除快照”三个前端场景没有仓库内自动化断言（W1）；设计决定 10“投递界面让用户填写”不在提案范围（W2）；页面实际提供默认场景 `campus_recruit` 和录入附加字段，但规格变更未记录（W3）。
3. 阶段 5 独立审查的唯一 WARNING 声称 FastAPI 422 的 `detail` 数组会导致 React 渲染崩溃；实测 `new Error([{msg:"bad"}]).message` 是字符串 `[object Object]`，不会崩溃，但显示不可读属实，根因是既有 `toAPIError`，记范围外问题 I-016。
4. 新建正式规格 `core-workspace` 时规格变更没有写 Purpose，阶段 6 只能先以 `TBD` 占位，待用户确认文案后才补齐。

## 根因

1. 只改请求模型的字段声明不够：`SnapshotJD.text` 没有默认值，服务层构造快照时会直接访问 `request.jd.company/position/text`，必须在省略时显式传入空字符串。
2. 项目没有前端测试基线，设计检查点只安排了 `tsc`、lint 与副本端到端记录；规格场景和页面实际字段也没有在阶段 3 对齐。
3. 审查意见未先做最小复现就按“崩溃风险”描述；JS 的 `Error` 构造会把数组强制转成字符串。
4. 规格变更模板未强制新能力提供 Purpose，阶段 3 只写了 Requirements。

## 失败的尝试

- 首次写无 JD 快照测试时，请求体缺少合法 `selection` 与场景准备，实际返回 400 而非预期的 201；补齐前置条件后，测试才在旧实现上因服务层访问空 `jd` 而失败、在新实现上通过。

## 有效的方案

1. **契约先写失败测试**：`ResumeCreateRequest.jd` 改为 `Optional[JDInput] = None`，`service.create` 在省略时显式传入空 `company`/`position`/`text`；新增 3 条无 JD 测试，带 `jd` 的原有 422 规则测试保持不变。
2. **入口独立、边界明确**：`/workspace` 四个入口可直达且有空状态；录入先建/选项目再提交 `confirmed` 点；旧档案迁移只在点击按钮时调用；选点仅允许 `confirmed`/`locked`；快照无 JD 创建、前端生成 `YYYY-MM-DD #N` 标题；导出 `markup`→`.md`、`text`→`.txt`，内容取响应 `content`。
3. **演示数据副本端到端验证**：`DATA_DIR` 指向 `backend/.cache/core-workspace-e2e-data`，无 Key 环境用无头 Chrome 走通录入 → 选点 → 无 JD 快照 → 导出；对比副本演示 JSON 的 sha256，并用 `git status` 确认 `backend/data` 与 `frontend/dist` 未被改动。
4. **阶段 5 独立只读审查并逐条核实**：审查结论中属于本任务且影响验收的问题按复现证据处理；存量缺陷不影响验收时记入问题清单，不在本任务顺手修。

## 验证证据

- 后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`：828 passed、0 失败（快照测试文件 100 条，原 97 + 新增 3）。
- 前端 `npx tsc --noEmit` 0 错误；`npm run lint` 0 错误、2 个既有警告（改动文件无消息）；`npm run build` 通过并生成含 `/workspace` 的 10 个静态页。
- `verification.md` 验收条件 1–10 均有证据且全部通过；PR #18 以 Merge commit 合并为 `33656ec`。
- 独立审查：CRITICAL 0、WARNING 1（核实后部分成立，记 I-016，后提交为 Issue #19）、SUGGESTION 9。

## 预防

- **改请求契约前读完模型到服务的校验链**：可选字段除改声明外，要检查服务层直接解引用与冻结模型必填字段，先写“省略/带值”两条测试。
- **新页面没有测试框架时，在规格一致性环节明确列出缺自动化断言的前端场景**，决定补基础设施还是接受并记录缺口，不用单次端到端记录代替关键分支断言。
- **新能力的规格变更补上 Purpose，或在阶段 6 前请用户确认文案**，避免正式规格残留 `TBD`。
- **审查意见先做最小复现再定性**，崩溃/安全类指控即使部分不成立，也要在“审查”表留下证据。
- **本项目 `distDir: dist`，构建/开发/lint 可能改动或写入 `frontend/dist`**：每次验证后检查并还原清理，提交前确认 `backend/data` 与 `frontend/dist` 无本任务改动。
