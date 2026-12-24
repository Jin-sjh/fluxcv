# Design

## Context

`frontend/src/app/workspace/resume-editor.tsx:204-212` 把 `GET /api/resumes/{user_id}/{resume_id}/source` 的返回一律交给 `parseResumeSource`；`.viberigor/specs/resume-import/spec.md:83` 要求导入原文逐字写入并逐字返回 `markup`，故真正由完整简历导入（含 PDF/DOCX 提取）产生的快照 `markup` 是纯文本，不含 `::` / `@[` 记号。已核实的样本 `backend/data/resumes/user_1798036151206_c5n1pm.json`（2434 字符、69 行）显示：中文模块标题、PDF 折行、栏位错位的基本信息块（第 32–34 行夹在正文中间）、`·` 分隔的教育/项目抬头与 `· ` 要点行。当前 `parseResumeSource` 将全部 69 行塞入 `doc.summary`，编辑模式退化为「一行一个边框输入框」，保存即压平。

相关归档经验：
- `.viberigor/changes/archive/2026-12-24-resume-form-semantic-fields/knowledge.md`：`SEMANTIC_TEMPLATES` 已按 `education` 与六类经历模块定义「学校/专业/学历/时间」「组织/项目/角色/时间」，`entrySummary` 用非空字段「 · 」拼接抬头；只要转换产出对应 `@[key](值)` 与 `::模块`，无需改表单组件即可呈现语义表单。
- `.viberigor/changes/archive/2026-12-23-full-resume-import/knowledge.md`：PDF 提取带兼容汉字与 NUL 字节、折行与错位栏位；导入侧逐字保存契约不可改，QA 需用 `page.on("request")` 捕获真实请求体核对是否保存。

## Goals / Non-Goals

**Goals:**

- 纯文本 `markup` 在编辑器加载时内存转换为源码格式，编辑模式直接呈现结构化语义表单，源码模式与预览显示转换后的等价源码。
- 转换只发生在内存，未点「保存」前不改后端 `markup`、不发 `PUT`；点「保存」后写回转换后的源码，刷新页面仍结构化。
- 不丢原文文字内容：归一化与折行合并后，所有非空白文字都保留在转换结果中。

**Non-Goals:**

- 不做通用 PDF/DOCX 重解析或 LLM 结构化抽取；不推断原文没有的字段值。
- 不改后端接口、`markup` 契约、`resume-source.ts` 语法与 `resume-form-editor.tsx` 语义模板（`resume-source.ts` 仅导出既有的 `escapeDirective`/`escapeLine` 供转义复用，行为不变）。
- 不自动迁移存量纯文本快照；只处理用户打开并保存的简历。
- 不保证把「专业技能」段落下的获奖列表自动改成 `::honors`（不做内容重分类，只按标题映射模块）。

## Impact Analysis

- **Direct changes**: 新增 `frontend/src/lib/plain-text-to-source.ts` 与 `frontend/src/lib/plain-text-to-source.test.ts`；修改 `frontend/src/app/workspace/resume-editor.tsx` 加载分支；`frontend/src/lib/resume-source.ts` 仅新增导出 `escapeDirective`/`escapeLine`（解析/序列化逻辑零改动）；`frontend/tsconfig.json` 增加 `allowImportingTsExtensions: true`（测试与转换器的 `.ts` 扩展名导入）；规格变更 `.viberigor/changes/plain-text-to-resume-source/specs/resume-editor/spec.md`。
- **Upstream / downstream and interfaces**: `ResumeCodeEditor`、`ResumeFormEditor`、`ResumePreview` 与 `apiClient` 的 props/handle/接口均不变；`parseResumeSource` / `serializeResumeDocument` 行为不变。调用 `convertPlainTextToResumeSource` 的只有 `resume-editor.tsx` 的加载路径。
- **Existing data and state**: 已存纯文本 `markup` 在用户点保存前逐字不变；源码格式简历走原分支（转换函数识别到源码记号即原样返回），空简历原样返回。只读快照（`submitted`/`archived`）同样只在内存转换展示，保存按钮仍禁用。

## Decisions

1. **只在编辑器加载时前端内存转换，不自动保存**（放弃：后端改写 `markup` / 加载即 PUT）。理由：后端 `GET .../source` 逐字返回是已验收契约，且自动保存会静默改写用户原文；内存转换既可立即呈现结构化表单，又把写回决定权留给用户点「保存」。
2. **新增独立纯函数 `convertPlainTextToResumeSource`，不修改 `parseResumeSource`**（放弃：给解析器加容错启发式）。理由：解析器已被源码模式、预览、双向同步和后端同源语法共同依赖，改它会污染所有源码简历；独立纯函数只在「不是源码格式」时介入，可单独测试和回退。
3. **检测规则**：内容含 `^::[A-Za-z0-9_]+`、`^@\[[A-Za-z0-9_]+\]\(` 或 `^# ` 任一行即视为源码格式，原样返回；空/纯空白原样返回。理由：兼容已有源码快照与转义行，避免把 `#` 标题误当纯文本转换。
4. **归一化与保真**：去 NUL/控制字符、`normalize("NFKC")`（兼容汉字 `⼤`→`大`、全角括号→半角）、统一换行；再做错位基本信息归位、PDF 折行合并、标题映射、条目抬头拆字段、要点转 `- `。原文每个非空白 token 都在输出中保留（仅允许空白与源码记号差异）。
5. **基本信息归位**：识别「独立 2–4 字中文姓名行」且邻近（±3 行）含手机号/邮箱/`年龄:`/`政治面貌:`/`籍贯:` 等基本信息的行，或本身含手机号与邮箱的行；提取 `name`/`phone`/`email`/`age`/`political_status`/`native_place` 及 `标签: 值` 形式的基本信息项，按 `@[key](标签: 值)` 放到文档最前面，并从原位置移除。
6. **模块标题映射**：按 `DEFAULT_MODULE_TITLES` 的中文标题精确映射（`教育经历`→`education`、`实习经历`→`internship_experience`、`工作经历`→`work_experience`、`项目经历`→`project_experience`、`校园经历`/`实践经历`/`社会实践`→`campus_experience`、`研究经历`→`research_experience`、`其他经历`→`other_experience`、`专业技能`→`skills`、`荣誉奖项`/`获奖经历`→`honors`、`证书与语言`→`certificates`、`求职意向`→`job_intention`、`自我评价`→`self_evaluation`）；未知短标题（≤12 字、无句末标点）输出 `::custom <标题>`，否则保留为段落。
7. **条目抬头拆字段**：教育模块按 `·`/`｜`/空格拆出 `school`/`major`/`degree`/`time`（识别 `博士|硕士|本科|大专|学士|研究生` 与日期范围）；经历模块先剥离尾部时间范围得 `time`，再按 `｜`/`|`/`·` 拆 `organization`/`role`/`project`，无分隔符时整段作为 `project`。字段值用 `escapeDirective` 口径转义 `()\` 后再写 `@[key](值)`。
8. **正文行**：`· `/`• `/`- `/`* `/`数字. ` 开头转为 `- ` 一级要点（缩进≥2 空格转二级）；其余行作为段落块保留；PDF 折行（当前行长≥40 且不以句末标点结尾、下一非空行非标题/条目/要点/基本信息）合并为一行。

## Compatibility

- 源码格式简历与空简历的转换函数为恒等映射，加载路径行为与改动前完全一致；`resume-editor` 其余交互、只读快照、快捷插入、参考案例、样式工具栏、A4 预览与导出不变。
- 导入侧逐字保存/逐字返回契约（`resume-import/spec.md:83`）与 `markup` 数据结构不变；未打开/未保存的纯文本快照不受影响。

## Regression Scope

- 源码简历（含 `@[`、`::`、`# `）加载、编辑模式双向同步、源码模式切换、保存、预览、只读快照。
- 纯文本简历未保存不发 `PUT`，保存后 `GET .../source` 与 `export?format=markup` 返回转换后源码。
- NFKC 归一化、含括号/反斜杠的字段值往返、PDF 折行与错位基本信息归位、无模块纯文本（仅简介）不丢内容。
- 前端 `npx tsc --noEmit`、`npm run lint`、`npm run build`（后按前端目录规则还原 `frontend/dist`）。

## Rollback

还原 `frontend/src/app/workspace/resume-editor.tsx` 与删除 `frontend/src/lib/plain-text-to-source.ts`、其测试及规格变更；已由用户点保存写回的转换后源码若需回退，需用户确认后按快照备份恢复（本任务不自动改写存量数据）。

## Risks / Trade-offs

- 启发式拆字段可能把特殊排版的抬头拆错 → 应对：只识别明确时间范围/分隔符/学历词，不确定时保留为段落块或 `project` 字段，绝不丢字；提供转换纯函数单测覆盖两份真实样本。
- 转换后 `dirty` 为 true 显示「有未保存的修改」→ 应对：如实提示转换尚未写回，用户可点保存固化或继续编辑；不自动保存。
- 括号/反斜杠在 `@[key](值)` 中需转义 → 应对：复用 `resume-source.ts` 相同的 `escapeDirective` 规则并做往返测试。

## Open Questions

None（按用户确认的 A/A 方案，所有影响验收的决策均已定）。
