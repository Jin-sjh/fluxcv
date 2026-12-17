# Design

## Context

- 现状：`ResumeSnapshot` 只有 `modules`（`backend/app/models/resume_snapshot.py`），导出由 `backend/app/modules/resume_export/render.py` 纯函数从 `modules` 生成旧版 front matter 协议文本或纯文本；前端 `/workspace` 只有录入/手动选点/快照/导出四个 Tab（`frontend/src/app/workspace/page.tsx`），没有解析、预览或编辑组件；`frontend/package.json` 虽有 `react-markdown`/`remark-gfm`，但 `frontend/src` 无引用。
- 用户参考界面：左侧「编辑模式 / 源码模式」，源码使用 `@[key](标签: 值)`、`::module` 等指令；右侧为实时 A4 简历预览与样式工具栏（字体、字号、行距、主题色），截图不涉及同步滚动之外的其他功能；用户已确认：保存进草稿快照、导出统一新源码、首版包含样式工具栏 + 模块快捷插入 + 编辑模式表单、独立编辑页。用户随后补充了两张「最终简历渲染样式参考」图（单栏密集排版、蓝色模块标题、条目首字徽标、内联时间、粗体标签与要点），图中的红框、黄色高亮、手写批注和水印是审阅标注，不作为渲染内容或样式。
- 归档经验：`resume-markup knowledge.md`（用户内容会伪造协议记号、净化清单要按消费者逐项推、固定黄金文本 + 解析回同样结构测试）；`resume-snapshot knowledge.md`（快照冻结语义、同步点库只刷新指定内容）；`core-workspace knowledge.md`（无前端测试框架，关键前端场景只能靠浏览器 QA 记录；`frontend/dist` 会被 `dev`/`build` 改写，验证后必须还原）；`api-access-control` 与 `llm-management`（`/api` 默认要求管理令牌，新接口自动受保护，不扩大开放面）。

## Goals / Non-Goals

**Goals:**

- 提供可往返的简历源码语法：快照 `modules` → 源码、源码 → 前端文档模型（AST）→ 实时预览；未知/错误行降级为文本而不是报错。
- 源码模式与编辑模式表单共享同一份文档模型，任一视图的修改都同步到另一视图与预览。
- 草稿快照可保存源码；导出 Markdown / 纯文本与编辑器使用同一份源码口径。
- 预览与表单纯前端渲染，不新增运行时依赖，不调用 LLM；无 Key 环境完整可用。

**Non-Goals:**

- 不实现上传头像、智能纠错、翻译、分享、PDF/Word 导出、多套模板、源码与预览同步滚动。
- 不抓取第三方公司 Logo（条目标题前用首字徽标代替），不渲染参考图中的红框、黄色高亮、手写批注、水印等审阅标注。
- 不实现 PRD 4.6 的覆盖层、回流点库、版本 diff/回滚；源码编辑只保存在当前快照的 `markup` 字段，不修改点库与档案。
- 不新增前端测试框架；不新增第三方依赖。
- 不改变快照创建、选点、投递、淘汰的状态机与既有接口语义。

## Impact Analysis

- **Direct changes**:
  - 后端新增源码模块（建议 `backend/app/modules/resume_export/source.py` 或独立 `modules/resume_source/`）：`snapshot_to_source(snapshot)`、`source_to_text(content)`、净化/转义。
  - 后端 `models/resume_snapshot.py`：`ResumeSnapshot` 增加 `markup: Optional[str] = None`；`models/resume_export.py` 增加 `ResumeSource` 请求/响应模型。
  - 后端 `routes/resume_export.py`：新增 `GET/PUT /api/resumes/{user_id}/{resume_id}/source`；`GET /export` 改用新源码口径。
  - 后端 `modules/resume_snapshot/service.py`：保存源码（仅草稿）、同步清空 `markup`；`freeze.py` 不需改冻结逻辑。
  - 前端 `src/lib/resume-source.ts`：parse / serialize / AST 类型与默认标题映射；`src/components/resume-preview.tsx`、`resume-form-editor.tsx`、`resume-code-editor.tsx`、`resume-style-controls.tsx`；`src/app/workspace/resume/page.tsx` 独立编辑页；`snapshot-panel.tsx` 增加「预览/编辑」入口；`types/index.ts`、`api-client.ts` 增补。
  - 文档与测试：`backend/tests/` 更新与新增；`backend/API.md`；规格变更阶段再写。
- **Upstream / downstream and interfaces**:
  - `GET /api/resumes/{user_id}/{resume_id}/export`：路径、响应结构和错误码不变，`format=markup` 的 `content` 变为新源码格式，`format=text` 的 `content` 变为从新源码剥离记号的结果。工作区导出面板无需改调用方式，仅下载内容变化。
  - `GET /api/resumes/{user_id}/{resume_id}` 返回的快照多一个可空 `markup` 字段（additive）。
  - 新增 `/source` 两个受保护接口，沿用用户 id 校验、`RESUME_NOT_FOUND`、`RESUME_STATUS_CONFLICT` 错误格式。
  - 不受影响：点库、档案、场景模板、选点/补点/导入抽取、管理令牌、模型配置接口。
- **Existing data and state**:
  - `DATA_DIR/resumes/<user_id>.json` 中旧快照没有 `markup` 字段，Pydantic 默认 `None`，读取时由 `modules` 实时生成源码，不写回、不迁移。
  - 已有快照文件的 `schema_version` 不变；保存源码后的快照多一个键。
  - 前端样式（字体、字号、行距、主题色）只保存在页面本地 state，不写入快照或 localStorage。

## Decisions

### D1 源码作为快照的可选字段，而不是替换 `modules`

在 `ResumeSnapshot` 上增加 `markup: Optional[str] = None`：未设置时源码由 `modules` 现场生成；保存后源码覆盖显示与导出。被放弃的方案：① 用源码替换 `modules` 作为唯一存储（会破坏现有快照结构、点库同步语义与所有读取方）；② 只在浏览器 localStorage 保存（换设备/清缓存即丢）。`markup` 不参与快照冻结内容、不写入点库。

### D2 源码语法（v1）

按截图风格采用行级指令语法：

```text
@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@pku.edu.cn)
@[age](年龄: 23)

# 算法工程师 | 推荐系统方向

个人概述段落……

::education 教育背景
@[school](北京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2021.09-2024.06)
- GPA：3.9/4.0

::internship_experience
@[organization](阿里巴巴) @[project](推荐系统优化) @[role](算法实习生) @[time](2023.06-2023.09)
- 参与召回模型优化，召回率提升 15%

::skills
- Python
- PyTorch
```

- **顶级基本信息**：第一个 `::模块` 之前的 `@[key](内容)` 行为基本信息。`内容` 按第一个 `:` 或 `：` 拆成 `标签: 值`；没有冒号时标签取默认映射（`name→姓名`、`phone→电话`、`email→邮箱`、`age→年龄`、`political_status→政治面貌`、`native_place→籍贯`、`target→求职意向` 等），值取整段内容。`name` 字段渲染为大标题，其余字段按源文顺序显示为 `标签：值`。
- **标题与简介**：顶级 `# 文本` 为标题（求职意向/个人定位），顶级普通行是简介段落。
- **模块**：`::key` 或 `::key 自定义标题` 开启模块，`key` 复用现有 `ModuleKey`（`education`、`internship_experience`、`work_experience`、`project_experience`、`campus_experience`、`research_experience`、`other_experience`、`skills`、`certificates`、`honors`、`job_intention`、`self_evaluation` 等），未知 key 也允许并按通用模块渲染。缺省标题映射：`education→教育经历`、`internship_experience→实习经历`、`work_experience→工作经历`、`project_experience→项目经历`、`campus_experience→校园经历`、`research_experience→研究经历`、`other_experience→其他经历`、`skills→专业技能`、`honors→荣誉奖项`、`certificates→证书与语言`、`self_evaluation→自我评价`、`job_intention→求职意向`。
- **条目**：模块内以 `@[` 开头的行是一个条目，解析为字段列表；教育条目常用 `school/major/degree/time`，经历条目常用 `organization/project/role/time`；后续 `- 文本` 是条目要点，普通行是条目段落，直到下一个条目或模块。其它模块（技能、荣誉等）可以没有条目，直接使用 `- ` 或普通行。
- **要点层级与行内强调**：要点支持二级缩进（行首两个空格 + `- 文本` 为第二级）；要点和段落文本支持 `**文本**` 行内粗体；以 `标签：` 开头（最多前 8 个字符内出现全角冒号）的段落/要点默认把标签渲染为粗体，与参考图的 `背景：`、`我的职责：`、`数据与效益：` 一致。`**` 不配对时按普通文本显示，不报错。
- **转义与净化**：指令值支持嵌套配对的 ASCII 括号，`\` 转义 `\(`、`\)`、`\\`；未闭合的指令整行降级为普通文本。普通文本行若以 `@[`、`::`、`# `、`- ` 开头，生成侧加一个行首 `\` 转义，解析侧去掉一个 `\`；来自快照的换行折叠为空格、`<!--`/`-->` 净化，沿用 `resume_export` 现有净化原则（不可逆、只保证结构安全）。生成侧对标签值写 `标签: 值`，值中出现换行等由净化处理。
- **容错**：解析器按行分类，不认识的模块/字段/未闭合指令都作为普通文本块保留，永不抛错；保留原始行以便表单无法编辑的行不丢失。

### D3 同步与复制语义

- `PUT /source` 只允许 `draft`（与 `PATCH` 一致）；已投递/已淘汰返回 409 `RESUME_STATUS_CONFLICT`，`details.action` 为 `"source"`。
- `POST .../sync` 成功后把 `markup` 置为 `None`：源码是快照上的人工覆盖，点库同步的目标是刷新快照内容，若保留旧源码会看不到同步结果。被放弃的方案：同步时尝试将新模块合并进源码（需要整套结构化合并，超出范围）。
- `POST .../copy` 复制整个快照（含 `markup`）；标题仍按现有规则加「（副本）」。
- `source` 接口响应 `{resume_id, content}`；PUT 请求体 `{"content": str}`，`extra="forbid"`，长度上限 100000 字符，超限或类型不对返回 422；成功写入 `markup` 并更新 `updated_at`，不触碰 `modules`、点库、档案。GET 不写文件、不改 `updated_at`。

### D4 导出口径统一为新源码

- `snapshot_to_source(snapshot)`：基本信息的非空字段生成 `@[key](标签: 值)`；`jd.position` 非空生成 `# 岗位`；各模块按快照顺序生成 `::key`（标题与默认不同则写标题）；教育每条生成 `@[school]...` 字段指令与 GPA/排名/主修课程要点；经历每个项目生成 `@[organization]`（与项目名相同则只写一个）、`@[project]`、`@[role]`、`@[time]` 与逐点 `- ` 要点，不输出 `metric` 与标签注释；技能/荣誉/证书/求职意向/自我评价按现有内容生成要点或段落；不认识的模块跳过；结尾恰好一个换行。
- `format=markup`：`snapshot.markup` 存在则原样返回，否则返回 `snapshot_to_source(snapshot)`。
- `format=text`：对同一份源码（已保存或现生成）用后端 Python 解析规则剥离记号得到纯文本；沿用现有净化对输出行的限制（无 `#` 开头行、`---` 行、`<!--`/`-->`），条目保留 `- ` 前缀。导出仍不写快照、不改 `updated_at`。
- 被放弃的方案：保留旧 front matter 协议只给导出用、编辑器另用新语法（两套格式不相同，用户下载到的 `.md` 与编辑页不一致，后续维护两套解析）。

### D5 前端单一文档模型，源码与表单双向同步

- `frontend/src/lib/resume-source.ts` 定义 `ResumeDocument` AST（`basicFields`、`headline`、`summary`、`sections`，section 含 `key/title/entries/blocks`，entry 含 `fields` 与 `blocks`）及 `parseResumeSource` / `serializeResumeDocument` / 默认标题映射。
- 源码模式：`textarea` 值变化 → 解析 AST → 更新 `doc` 与预览；保留原始文本直到用户切入表单改动。
- 编辑模式：表单绑定 `doc`；任何表单修改更新 `doc` → 用 `serializeResumeDocument` 重生成源码文本 → 更新预览。切回源码模式看到规范化后的源码。
- 规范化会统一空行数量与指令书写格式；未识别的行被保留为段落块，表单中作为只读/原始文本行展示，避免编辑丢内容。往返测试/QA 覆盖「从快照生成的源码 → 编辑模式改一个字段 → 源码模式 → 预览」。
- 表单范围：基本信息字段（标签/值，增删信息项）、`#` 标题与简介、模块卡片（标题可改、可删除、上移/下移、添加条目/要点；教育条目有 school/major/degree/time，经历条目有 organization/project/role/time；列表类模块为逐行要点/段落；未知模块按通用文本行编辑）。
- 模块快捷插入：按钮列表 `+ 教育背景`、`+ 工作经历`、`+ 项目经历`、`+ 专业技能`、`+ 荣誉证书`、`+ 自我评价`、`+ 其他经历`、`+ 自定义模块` 等；源码模式在光标处（或末尾）插入 `::key` 与默认标题，编辑模式在 `doc.sections` 末尾追加并滚动到新模块。快捷插入无 AI 要求。

### D6 预览与样式（按最终渲染参考）

- 预览由 React 组件按 AST 渲染，视觉规范对齐用户提供的最终样式参考（审阅标注不参与渲染）：
  - **页面**：白色 A4 单栏，页边距约 16mm（预览宽度 210mm，按 96dpi 约 794px）；内容左对齐；模块之间用留白分隔，不使用大面积装饰或阴影（卡片外侧可有轻微阴影用于区分页面）。
  - **字体与正文**：默认无衬线中文栈（`-apple-system, "PingFang SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif`）；正文约 10.5pt（14px），行高约 1.5，正文色 `#1F2937`，次要文字 `#6B7280`；紧凑但保留段间距。
  - **顶部**：基本信息中 `name` 渲染为大号粗体姓名；其余字段按源文顺序显示为 `标签：值`，同一行内用间距/分隔符排布；`#` 标题为求职意向/个人定位，简介段落紧随其后。
  - **模块标题**：文字约 15px、粗体、使用主题色（默认蓝色 `#2563EB`，与 PRD 主色一致）；上下留白分明，不加粗描边或花哨装饰。
  - **条目标题行**：左侧约 18×18px 圆角首字徽标（取 `organization`/`school` 首字，浅色底 + 主题色文字；不抓取第三方 Logo），随后为粗体标题；`@[time]` 以常规字重内联显示，前面加 `— `（如 `抖音电商·营销&互动玩法 — 2025.5–2025.9`）；`@[role]`/`@[project]` 等非空字段以 ` | ` 连接。教育条目同样使用 `学校 · 专业（学位）— 时间` 的内联写法，不再右对齐时间。
  - **条目内容**：要点使用圆点列表，一级要点左侧圆点、二级缩进约 18px；段落/要点开头的 `标签：` 自动加粗，支持 `**文本**` 行内粗体；文字自动换行，长 URL 可断行；不自动识别链接跳转，不渲染 HTML。
- 预览全程使用 React 文本节点，不使用 `dangerouslySetInnerHTML`，不解析原始 HTML；不新增依赖（不使用已有的 `react-markdown`/`remark-gfm`，因为语法是自定义指令而非标准 Markdown）。
- 样式工具栏：模板风格仅「简约」一项；字体（系统默认 / 宋体 / 黑体）、字号（预览基准）、行距、主题色（默认蓝色 `#2563EB`，提供几组低饱和预设与自定义取色）。通过 CSS 变量作用在预览容器，不写入源码或快照；A4 纸张宽度，页内滚动，不做分页。
- 空源码或解析为空时显示空状态提示，不报错。
- 表单编辑器的要点行提供「缩进级别」切换以支持二级要点；源码模式直接通过行首两个空格表示。

### D7 页面与入口

- 新增静态页面 `frontend/src/app/workspace/resume/page.tsx`，读取查询参数 `resume_id`，从 `localStorage` 当前用户读取 `user_id`（`lib/storage`），调用 `GET /api/resumes/{user_id}` 与 `GET .../source` 加载。
- 独立页面使用现有管理令牌机制（`api-client` 自动附带，401/503 由 `AdminTokenGate` 处理）；不新增 PUBLIC 接口。
- 顶部栏：返回工作区、快照标题、保存状态（已保存时间/未保存修改/只读）、导出按钮（对应 `format=markup` 的 `.md`），并可沿用现有导出函数逻辑下载。
- 快照列表每行新增「预览/编辑」按钮（链接到 `/workspace/resume?resume_id=...`）；原「查看 / 删除」保留。
- 已投递/已淘汰：页面可打开、可切换预览和源码查看，表单和源码输入只读、保存按钮禁用，展示只读提示。
- 保存：显式「保存」按钮（草稿且内容有改动时可用），保存成功显示「已保存 HH:mm:ss」，失败显示后端错误；不做自动保存，避免编辑过程中频繁写快照。

### D8 安全与校验

- 源码内容来自用户，长度上限 100000 字符由 Pydantic 校验；纯文本剥离只按行处理，不执行脚本；React 渲染文本节点；用户内容同样经净化避免伪造分段/注释。
- 新接口在受保护路由下（沿用现有挂载方式），不加入 `PUBLIC_REQUESTS`；错误返回格式沿用 `FluxCVException`（400/404/409/422），不回显敏感信息。

### D9 测试与验证策略

- 后端 pytest：黄金源码文本（固定快照 ↔ 固定源码）、往返解析、转义/坏输入、各模块生成、保存/只读/错误码、导出 markup/text、同步清空、复制保留、旧快照无 `markup` 兼容、电源接口（用户隔离）。
- 前端不新增测试框架（沿用 `core-workspace` 决定）：`npx tsc --noEmit`、`npm run lint`、`npm run build` 并还原 `frontend/dist`；在演示数据副本上做浏览器 QA，逐条覆盖验收条件的可见行为；源码解析的极端输入同时在后端测试与 QA 中核对。

## Compatibility

- 旧快照（无 `markup`）：读取/导出按新源码从 `modules` 生成，能正常打开和导出；不批量改写文件。
- 既有 API 路径和错误码保持；`GET` 快照响应新增可空字段，旧前端忽略额外字段不受影响；`export` 响应结构不变但文本语法变化（已在提案标 **BREAKING**，同步更新 `resume-export` 规格与黄金测试）。
- `PATCH`、投递、淘汰、删除、列表、选点、点库接口不受影响；`/workspace` 四个 Tab 与 `?tab=` 保持不变，旧 `/resume` 等已删路由不恢复。
- 样式不持久化，刷新恢复默认；源码书写空白会被表单编辑规范化，不影响语义内容。

## Regression Scope

- 核心工作区：`/workspace` 四个入口、`?tab=`、无 Key 可用、AI 区域出现条件、导出面板下载（`format=markup|text` 的内容与文件名）。
- 快照：创建（含无 JD）、列表/读取/删除/复制/同步/投递/淘汰及其 409/404/400/422 错误码；点库与档案文件在源码保存、同步、导出后不被改动。
- 前端静态检查与构建；`frontend/dist` 还原；`backend/data/` 不被测试改动。
- 后端全量测试与提交信息检查。

## Rollback

- 本变更全部是新增与可回退改动：撤回代码后旧版本可读取带 `markup` 字段的快照文件（Pydantic 忽略额外字段），旧版本按 `modules` 继续导出旧格式；无需数据迁移。
- 需要保留已编辑源码时，可在回滚前用 `GET /source` 导出文本留档；回滚后编辑器页面与 source 路由消失，但快照的 `modules` 仍完整。

## Checkpoints

- **CP1（后端完成）**：源码生成/解析、`markup` 字段、source 路由、导出改写与后端测试全部通过（`pytest -q tests`），停下确认后进入前端。
- **CP2（前端完成）**：编辑页、源码/表单双视图、实时预览、样式工具栏、入口按钮完成；`npx tsc --noEmit`、`npm run lint` 0 错误，`npm run build` 通过并已还原 `frontend/dist`，停下确认后做浏览器 QA。
- **CP3（端到端）**：隔离数据副本浏览器 QA 覆盖验收条件 1–10，确认 `backend/data` 与 `frontend/dist` 未被本变更改动，停下确认后进入阶段 5。

## Risks / Trade-offs

- **双端解析规则不一致**（前端 TS 解析预览，后端 Python 剥离纯文本） → 语法保持行级简单；同一组黄金源码用例写入后端测试，并在浏览器 QA 对照预览与导出文本；后续若发现偏差以同一语法文档为准同步修。
- **表单编辑重新序列化改变用户写的空白/格式** → 在界面提示保存的是规范化源码；未知/异常行按段落块保留；编辑模式只改字段不丢行。
- **旧快照 `modules` 形状异常导致生成报错** → `snapshot_to_source` 沿用旧导出的容错思路，异常模块跳过不使导出/打开失败，并写测试。
- **导出格式变化影响已有调用方或测试** → 同步更新 `resume-export` 规格与黄金测试；项目内唯一调用方是工作区导出面板，QA 覆盖下载内容。
- **前端没有自动化测试** → 浏览器 QA 逐条记录验收证据；源码解析边界（未闭合指令、转义、未知模块、含括号/换行/`-->` 的输入）同时写后端测试与 QA 脚本/步骤。
- **`frontend/dist` 被 dev/build 改写** → 验证后按前端目录规则还原清理，提交前确认无本变更改动。

## Open Questions

None
