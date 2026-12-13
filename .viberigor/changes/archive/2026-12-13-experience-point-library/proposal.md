# Proposal

## Why

PRD 的核心机制是“经历点库 + 按 JD 检索拼接”，但现在系统里的最小单位是一整条 STAR 经历，没有可独立复用、可打标签、可追踪编辑状态的“点”。后续的选点、拼接、简历快照都要引用点，所以先把点模型和点库建起来。

## Classification

- **Type**: feature
- **Level**: L3。复杂度 C3：要加数据模型、存储、一组新接口和一次存量数据迁移。风险 R3：引入新的持久数据结构并迁移存量数据，`DELETE /api/profile` 的删除范围也要扩展（design 阶段改为独立的点库文件，不再写入已有的 `user_*.json`，风险有所下降，但仍定 L3，按检查点分段交付）。

## What Changes

- 新增**项目**（Project）记录：id、名称、组织（公司）、角色、时间、类型（internship/project/campus/other），一个点属于一个项目。PRD 的点只有 `project` 字符串，公司、角色、时间放在这里。
- 新增**经历点**（ExperiencePoint）：PRD 4.5 的字段（project、line、tags、metric、status、source、version、updated_by、updated_at），另加 PRD 没写但 4.7 要引用的 `id`。字段的落地形式（如 `project` 存项目 id）在 design 定。
- 点的编辑规则在后端强制执行：
  - **版本与回滚**：每次写入，version 加 1，并保留历史版本。可回滚到任意历史版本，回滚本身也算一次写入。
  - **人工优先**：AI 写入时不能覆盖 `source` 为 `human` 或 `ai_edited_by_human` 的点，也不能改写 `locked` 的点。人工修改 AI 写的点后，`source` 变为 `ai_edited_by_human`。
  - **AI 权限**：AI 不能删除或合并点；AI 新增的点初始为 `suggested`。
  - **归档**：`archived` 状态的点保留内容和历史，可恢复；归档后在默认查询里不出现。
- 新增点库接口（REST，按 `user_id` 区分用户，沿用现在的无登录方式）：
  - 项目的增删改查；
  - 点的增删改查，查询可按项目、状态、标签过滤；
  - 点的状态变更：确认、锁定、解锁、归档、恢复；
  - 点的版本历史查询和回滚。
- 点库存放在后端，沿用现有的按用户 JSON 文件存储（`DATA_DIR`）。存储层留出替换口，以后可以换成 Supabase；这次不接 Supabase。
- **存量迁移**：每条旧经历生成一个项目记录（公司、角色、时间、类型照搬），然后按行规则拆成点：
  - 有 `raw_input` 时，它的每个非空行各生成一个点；没有时，改用 `star.action` 和 `star.result`（CP3 试跑后改定，见 Source）；
  - 相同文本只保留一个；
  - 标签沿用旧经历的 `tags` 和 `star.tags`；
  - 迁移出的点状态为 `confirmed`，来源为 `human`，version 为 1。
  
  迁移不调用 LLM，可以重复执行：已经迁移过的旧经历不会再生成一遍。
- 标签这次存自由字符串。受控词表、别名归一、AI 映射留给后续变更。

## Existing Behavior To Preserve

以下对照 `architecture.md` 和代码核实，现有的特征测试 `backend/tests/test_characterization.py` 覆盖了其中大部分：

- `GET/POST/DELETE /api/experience/{user_id}...` 和 `POST /api/experience/structure` 的请求、响应和行为不变；对同一条经历第二次删除仍返回 404。
- `GET/POST /api/profile/{user_id}`：返回的 `experiences[]`（含 `star`）不变；用户不存在时仍返回空档案，不返回 404。
- 简历生成、匹配、能力缺口、优化会话继续读 `profile.experiences[].star`，行为不变。迁移只复制，不修改、也不删除用户文件里已有的 `user_profile` 内容。
- 现有的 `user_*.json` 不被写入，点库存为独立文件 `DATA_DIR/point_library/<user_id>.json`。
- `DELETE /api/profile/{user_id}` 的响应不变；删除范围扩大到该用户的点库文件，这是本次有意的行为扩展。
- 前端不改动。

## Acceptance Criteria

1. 现有的 11 个后端测试全部通过，`git diff` 显示 `backend/tests/test_characterization.py` 未被修改。
2. 通过接口能创建项目，并在项目下新增、修改、查询点。每修改一次，version 加 1，历史接口能看到每一个旧版本。
3. 能回滚到任意历史版本：回滚后内容等于那个版本，version 继续递增，历史不丢。
4. 对 `locked` 的点，或来源为人工的点（`human`、`ai_edited_by_human`），以 AI 身份写入时被拒绝并返回明确的错误码，点的内容不变。以 AI 身份删除点被拒绝。
5. AI 新增的点状态为 `suggested`。人工修改 AI 写的点后，`source` 变为 `ai_edited_by_human`。
6. 归档后的点不出现在默认查询结果中，按 `archived` 状态过滤能查到，恢复后回到归档前的状态，内容和历史完整。
7. 对一个含旧经历的用户（测试内嵌的、仿照演示数据 `user_demo_001` 结构的固定数据）执行迁移：
   - 每条旧经历对应一个项目。
   - 只用 `raw_input`；它一行都没拆出来时改用 `action`、`result`。按行拆分，每行先去掉行首的列表序号，再丢掉这几类：空行、以冒号结尾的小标题行、与公司名或角色名互相包含的 `raw_input` 首行。剩下的行按去空白后的文本去重，每行生成一个点。
   - 以上都没有时，用 `description` 生成一个点。
   - 点的标签沿用旧经历的标签，状态为 `confirmed`，来源为 `human`。
   - 该用户的 `user_*.json` 前后逐字节相同。
   - 测试按这套规则写出期望的点数。
8. 对同一用户第二次执行迁移，项目和点的数量不变。
9. 重启后端（重新加载数据文件）后，点、项目和历史版本都还在。
10. 以上行为都由新的 pytest 测试覆盖，运行时不需要 LLM Key。

## Capabilities

### New Capabilities
- `experience-point-library`: 经历点和项目的数据模型、增删改查、编辑状态、来源与版本规则、归档与回滚、从旧经历迁移。
- `user-profile`: 只写被本次改到的“删除用户”行为：现有行为照代码补记，并加上连带删除点库数据。

### Modified Capabilities

无。现有能力都还没有正式规格。`user-profile` 的删除用户需求中，除“连带删除点库”外均是对现状的补记，以代码和特征测试为准。

## Source

- **Document**: `source/PRD · FluxCV（千面 CV）.md`。原件是用户提供的 Markdown，原文件以此为准。本变更只覆盖其中的 4.5 节，以及 5.2 页面 0 里“已确认点”的定义。
- **Date or version**: 文件修改时间 2026-12-11 21:42，md5 `a997187130426eeca4b060c5dde9da36`。
- **Added by clarification**（2026-12-12，用户确认）：
  - **范围**：只做点模型、点库 API 和迁移。标签词表、AI 建议流程、Agent B 选点、前端页面都留给后续变更。
  - **数据源**：点库以后端 JSON 文件为准，这次不接 Supabase。
  - **兼容**：旧数据和旧接口保留不动，迁移只复制。
  - **迁移方式**：按行规则拆点，另加项目记录，不调用 LLM。阶段 2 用户确认了拆分细则（去序号、去小标题、跳过项目标题、description 兜底），已写入验收 7。CP3 在演示数据副本上试跑后，用户决定：有原始输入时不再用 STAR 的 action/result（它们是原始输入的压缩复述，会产生近似重复的点），已改验收 7。
- **存储**：阶段 2 确认点库用独立文件；`DELETE /api/profile` 连带删除点库文件。
  - **PRD 未写、在此补上**：点的 `id` 字段；项目上的公司、角色、时间放在哪里。

## Impact

- **后端新增**：点和项目的模型（`app/models/`）、点库服务（`app/modules/` 下新模块）、路由（`app/routes/`）、存储读写（`app/database.py` 或独立的存储模块），以及测试。
- **数据文件**：新增 `DATA_DIR/point_library/`。现有的 `user_*.json` 不变。仓库里的演示数据不预先迁移。
- **不涉及**：前端、LLM 调用、依赖变更。
- **相关已知问题**：I-009（前端旧 storage），这次不处理。
