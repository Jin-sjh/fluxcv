# Proposal

## Why

当前核心工作区只能按四个 Tab 录入、手动选点、创建快照并下载 `.md` / `.txt`，用户看不到简历排版效果，也不能修改生成的文本；PRD 4.6 的「源码可编辑的中间稿 + 渲染预览」一直未实现。需要提供参考界面那样的编辑体验：左侧按截图语法编辑源码或填写表单，右侧实时看到 A4 简历效果，并能把修改保存进草稿快照。

## Classification

- **Type**: feature
- **Level**: L3（C3：跨前后端新页面、源码解析与序列化、表单与预览；R3：修改 `resume-export` 公共导出格式并写入快照数据，影响核心工作区与已有契约）

## What Changes

- 新增截图风格的源码格式：顶部 `@[key](标签: 值)` 基本信息、`# 标题`、`::模块` 分节、条目 `@[字段](值)` 指令、`- ` 要点（支持二级缩进与 `**粗体**` 行内强调），段落/要点开头的 `标签：` 自动加粗。
- 新增独立编辑页 `/workspace/resume?resume_id=...`：左侧「编辑模式 / 源码模式」双视图、模块快捷插入按钮；右侧样式工具栏（字体、字号、行距、主题色）与实时 A4 预览；从快照列表「预览/编辑」进入。预览默认采用用户提供的最终渲染样式参考：单栏密集排版、蓝色强调色模块标题、条目标题前首字徽标与内联 `— 时间`、粗体 `背景：/我的职责：` 等标签；参考图中的红框、黄色高亮、手写批注与小红书水印是审阅标注，不进入渲染样式。
- **BREAKING** `GET /api/resumes/{user_id}/{resume_id}/export?format=markup` 改为输出新源码格式；`format=text` 改为从同一份源码剥离记号。未编辑过的快照由后端按新语法从 `modules` 生成。
- 快照新增可选 `markup` 字段保存用户源码；新增 `GET/PUT /api/resumes/{user_id}/{resume_id}/source`，PUT 仅草稿可用，已投递/已淘汰只读。
- 草稿「同步点库最新」清空已保存源码，重新由最新模块生成；复制快照保留源码。
- 不修改点库和档案；旧快照无需迁移，读取时按需生成源码。
- 不包含：上传头像、智能纠错、翻译、分享、PDF/Word 导出、多套模板、覆盖层/回流点库、源码与预览同步滚动。

## Existing Behavior To Preserve

- 核心工作区四个入口（录入、手动选点、快照、导出）与 `?tab=` 行为不变；无 Key 时可用，不显示 AI 入口或 AI 报错。
- 快照状态机与冻结语义不变：草稿可改标题/JD、同步、投递、淘汰、复制、删除；已投递冻结；任何状态可导出；列表/读取/删除/复制行为不变。
- 导出接口路径、`{resume_id, format, content}` 响应结构、422/400/404 错误码不变；导出不调用 LLM、不写文件、不改快照 `updated_at`。
- 不恢复已清理的旧路由 `/resume`、`/warehouse` 等；新编辑页使用 `/workspace/resume`。
- 后端既有测试（983 passed、1 skipped）不新增失败；本变更不提交 `frontend/dist`。

## Acceptance Criteria

1. 从快照列表进入编辑页，右侧立即显示 A4 预览；未编辑过的快照由后端按新语法从 `modules` 生成源码，旧快照无需迁移即可打开。
2. 源码模式修改基本信息指令、`#` 标题、`::` 模块、条目指令与 `- ` 要点后，右侧预览随输入立即更新；未知或格式错误的行按普通文本展示，界面不崩溃、不执行 HTML 或脚本。
3. 编辑模式（表单）与源码模式双向同步：表单可编辑基本信息（含新增信息项）、标题与简介、各模块标题/条目/要点，可增删模块与条目；切到源码模式看到等价源码，切回表单内容不丢。
4. 模块快捷插入按钮在源码模式把对应 `::模块` 插入到光标/末尾，在编辑模式向文档末尾追加对应模块。
5. 样式工具栏的字体、字号、行距、主题色只改变预览外观，不写入源码，也不写入快照。
6. 草稿可以保存源码：保存后重新打开编辑页或调用 source 接口得到保存内容，快照 `updated_at` 更新，点库和档案不变；已投递/已淘汰快照编辑器只读、保存禁用，`PUT source` 返回 409 `RESUME_STATUS_CONFLICT`。
7. `GET /api/resumes/{user_id}/{resume_id}/source` 返回 `{resume_id, content}`；用户 id 非法返回 400 `INVALID_USER_ID`，简历不存在返回 404 `RESUME_NOT_FOUND`；未保存过源码时返回由快照生成的源码。
8. 导出统一为新源码：未保存源码的快照 `format=markup` 返回新源码，`format=text` 返回不带记号的纯文本；保存过源码的快照导出反映保存内容；纯文本不含 `#` 开头行、`---` 行与 `<!--`。
9. 草稿同步点库最新后保存的源码被清空，source 接口重新返回由最新模块生成的源码；复制快照保留源码。
10. 后端 `pytest -q tests` 无新增失败；前端 `npx tsc --noEmit`、`npm run lint` 0 错误，`npm run build` 通过并还原 `frontend/dist`；隔离数据副本上的浏览器 QA 覆盖预览、源码编辑、表单编辑、模块插入、样式切换、保存、只读状态与导出。
11. 预览按最终渲染样式参考呈现：白底单栏 A4、默认蓝色模块标题、条目标题前首字徽标与内联 `— 时间`、紧凑行距与要点列表、`标签：` 与 `**粗体**` 强调生效；参考图中的审阅标注（红框、黄色高亮、手写文字、水印）不渲染。

## Capabilities

### New Capabilities
- `resume-editor`: 简历源码格式、源码读取与保存接口、源码/表单双视图编辑、实时 A4 预览与样式工具栏。

### Modified Capabilities
- `resume-export`: 导出接口、协议文本整体结构、经历/档案模块写法、纯文本与用户内容净化改为新源码语法及导出口径。
- `resume-snapshot`: 快照新增可选 `markup` 字段；修改草稿、同步点库最新、复制为新简历与读取/冻结内容的需求补充源码的处理。

## Impact

- 后端：`backend/app/models/resume_snapshot.py`、`backend/app/models/resume_export.py`、`backend/app/modules/resume_export/render.py`（新增源码模块或重构）、`backend/app/routes/resume_export.py`、新增 source 路由、`backend/app/modules/resume_snapshot/service.py`、`backend/API.md`、`backend/tests/`。
- 前端：`frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、新增 `frontend/src/lib/resume-source.ts`、`frontend/src/components/resume-preview.tsx`（及编辑器组件）、`frontend/src/app/workspace/resume/page.tsx`、`frontend/src/app/workspace/snapshot-panel.tsx` 入口按钮。
- 规格：新增 `.viberigor/specs/resume-editor/spec.md`，修改 `resume-export`、`resume-snapshot`。
- 调用方：工作区导出面板与任何依赖 `export` 内容的调用方；导出文件内容会变为新源码语法。
