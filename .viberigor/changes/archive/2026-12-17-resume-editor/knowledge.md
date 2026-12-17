---
modules: [backend/resume_export, backend/resume_snapshot, frontend/resume-editor, frontend/tests, workflow/browser-qa]
tags: [简历源码, source接口, 导出统一, 净化转义, 纯文本, 快捷插入, 表单滚动, 旧快照兼容, 隔离QA, 并行会话]
problem_type: 功能
---

# 经验记录：简历源码编辑与实时预览（resume-editor）

## 现象

1. 阶段 5 独立审查发现 `backend/app/modules/resume_export/source.py` 的三处边界问题：纯文本条目标题的通用分支未排除 `time` 字段，只有角色/专业与时间的条目会输出类似 `角色：算法实习生 · 时间：2023｜2023` 的重复时间；`self_evaluation` 的 `content` 形状异常时直接交给 `str()` 会输出 Python repr；生成侧与纯文本测试缺少 `\::模块` 及 `+`、`*`、`>`、`\` 行首转义的断言。
2. 阶段 5 规格一致性发现 W1：源码模式点击快捷插入按钮时，按钮默认先夺走 textarea 焦点，导致光标处在中间也会按“无焦点追加到末尾”的规则插入；表单模式点击快捷插入模块只追加到 `doc.sections`，新模块在当前视口之外看不到。
3. 浏览器 QA 需要在隔离数据副本、临时管理令牌与无 LLM Key 的隔离后端上完成验收 1–11；同时验证记录容易误把临时令牌值和本机绝对路径写进仓库。
4. 阶段 4 全量 `pytest` 出现 8 项失败，全部位于并行执行段 26 正在修改但未提交的 `tests/test_llm_gateway.py`，与本变更无关；阶段 5 复跑后恢复通过。交付时并行执行段的 LLM 提交与共享 `workflow-state.md` 与本题提交交错，无法直接在 `main` 上开只含本任务的 PR。

## 根因

1. 纯文本条目标题按“有专有字段 / 通用字段”两个分支拼装，专用分支显式处理了 `time`，通用分支只做 `标签：值` 拼接后又统一追加 `｜时间`，字段集合与排除条件没有对齐；异常形状字段没有按规格“跳过该模块”处理，而是依赖 `str()` 容错；转义测试只覆盖了部分记号。
2. 快捷插入逻辑按“按钮点击时 textarea 仍保留焦点与选区”编写，但浏览器默认 `mousedown` 会使 textarea 失焦；表单新增模块后没有滚动逻辑，也没有在纯函数测试之外验证真实交互。
3. 验证使用本地临时文件与本机路径，脱敏只在提交 PR 前才做；全量测试在多会话共享工作树中运行，未先按失败文件归属判断并行改动。
4. 并行的执行段 26 在同一 `main` 分支上提交，提交历史交错；本任务交付时直接推送 `main` 会把无关任务一并带入 PR。

## 失败的尝试

- 设计阶段未采用 Markdown/react-markdown 或 `dangerouslySetInnerHTML` 渲染预览：自定义行级语法与 Markdown 不匹配，且需要主动规避 HTML/脚本注入；改为前端 AST + React 文本节点渲染。
- 未继续保留旧 front matter 协议作为导出格式，也未为旧快照做数据迁移或批量回填 `markup`：导出统一新源码，快照新增可选 `markup`，旧记录读取/导出时按 `modules` 生成，写入只发生在草稿保存源码时。
- 未修改任务历史范围或为 `test_resume_snapshot.py` 的形状断言追加文件清单，而是在审查记录中说明这是新增可选字段的必要测试维护。
- 未临时引入前端测试框架：沿用设计 D9 的取舍，交互与样式由隔离浏览器 QA 覆盖，后端纯函数与接口用 pytest 覆盖。
- 未在含并行改动的 `main` 上直接开 PR，也未把并行 LLM 提交与 `workflow-state.md` 一起带入；在独立克隆中基于 `origin/main` 重放本任务提交到 `feat/resume-editor`。

## 有效的方案

1. **同一源码口径**：快照 `markup` 非 null 时 `render_markup` 原样返回，否则由 `modules` 生成新源码；`render_text` 对同一份源码调用 `source_to_text` 剥离记号。`source.py` 的 `_entry_heading` 在通用分支统一跳过 `time` 后再追加时间；形状不符或非字符串的模块字段按规格跳过；生成、解析、纯文本与转义共用一套清洗/转义规则。
2. **交互修复**：`resume-code-editor.tsx` 的快捷插入按钮加 `onMouseDown={(event) => event.preventDefault()}` 保留 textarea 焦点与选区，插入后恢复光标；`resume-form-editor.tsx` 追加模块时置 `scrollToLastRef`，在 `useEffect` 中对最后一个 `[data-resume-section]` 调用 `scrollIntoView({ block: "nearest" })`。浏览器复验：光标索引 42 点击「专业技能」插入到索引 42，无焦点时仍追加末尾，表单新卡片滚动到可见视口。
3. **隔离 QA 与脱敏**：复制 `backend/data/` 到被忽略的 `backend/.cache/validation-20261217`，用 `FLUXCV_ENV_FILE` 指向只含临时管理令牌和副本 `DATA_DIR` 的 `validation.env`，不加载 `backend/.env` 的 LLM Key；静态前端指向隔离后端，逐条核对验收 1–11，结束后停止服务并还原 `frontend/dist`。PR 前将验证记录中的临时令牌值与绝对路径改为变量名和相对路径，并扫描 diff 确认无本机路径与凭证。
4. **并行会话边界**：全量测试失败先按失败文件核对 `git log`/`git status` 判断归属，不在本任务内修改并行文件；交付时在独立克隆基于 `origin/main` 重放本任务提交到 `feat/resume-editor`，排除并行 LLM 提交与共享 `workflow-state.md`，在新分支上重新运行后端全量测试、resume 相关测试、类型检查与 Lint 后再推送开 PR。

## 验证证据

- 后端分支验证（`feat/resume-editor`，代码提交 `6935dcb`）：全量 `pytest -q tests` 为 957 passed、1 skipped（116.37s）；resume 相关 8 文件（`test_resume_source.py`、`test_resume_export.py`、`test_resume_source_api.py`、`test_resume_snapshot.py`、`test_resume_structure.py`、`test_resume_profile.py`、`test_resume_selection.py`、`test_admin_auth.py`）392 passed（48.87s）。
- 前端：`npx tsc --noEmit` 退出码 0；`npm run lint` 输出 `✔ No ESLint warnings or errors`；阶段 5 `npm run build` 通过并还原 `frontend/dist`。
- 阶段 5 审查修复后的回归：全量 1139 passed、1 skipped（含并行执行段 26 变更的任务树）；规格一致性第 2 轮全符合，独立审查复查无新增问题。
- 隔离浏览器 QA：验收 1–11 全部有观察证据（预览 210mm×297mm、脚本/图片未执行、双视图同步、保存重开、已投递/已淘汰只读与 PUT `/source` 409、导出 `markup`/`text`、复制保留源码、`POST /sync` 清空 `markup`、无 LLM Key 可用）；`git diff --stat -- backend/data frontend/dist` 与 `git status --short -- frontend/dist` 无本变更改动。
- 交付：PR #26（`feat/resume-editor`，base `main`）已合并，merge commit `89722a1`；`git fetch origin && git merge-base --is-ancestor ba09dab origin/main` 输出 `merged`。

## 预防

- 文本/源码的双向转换与多格式导出要声明统一的字段集合和中间表示：每个输出分支对 `time` 等特殊字段的排除条件必须一致；异常形状按规格跳过而不是交给 `str()` 兜底；行首记号与嵌套括号转义要在生成侧和回解析侧都写断言。
- 文本域旁的操作按钮（插入片段、格式化等）用 `onMouseDown` 的 `preventDefault()` 保留选区，并在插入后恢复焦点与光标；向列表/表单末尾追加可交互内容后必须显式滚动到新元素，不能假设浏览器会把新节点带进视口。
- 自定义标记语言或用户文本的预览使用 React 文本节点渲染，禁用 `dangerouslySetInnerHTML`；至少用 `<script>`、`<img onerror>`、未闭合指令和未知模块做安全回归。
- 验证记录只写变量名和相对路径，不写临时令牌值或本机绝对路径；提交 PR 前扫描 diff 中的盘符路径与 token 形态，发现后先脱敏再推送。
- 多会话并行时先核对失败文件的提交来源，避免把并行任务的失败算到本任务；交付时用独立分支重放本任务提交并排除共享状态文件，在隔离分支重跑全部检查再开 PR。
- 上述经验只涉及本模块与本次交付，没有需要提给用户审核后写进项目规则的全局规则变更。
