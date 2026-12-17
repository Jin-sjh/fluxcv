# 验证记录：简历源码编辑与实时预览

任务起点提交：bb0588f

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_source.py` | 22 passed（0.62s）；首次运行 1 失败（纯文本顶层基本信息与 `#` 标题之间缺少空行），修正后全部通过 | 先写测试再实现 `source.py`；覆盖黄金源码/纯文本、默认标签与标题、模块顺序与未知模块跳过、净化转义、解析容错与括号反转义、行首记号 |
| 1.2 | 先运行新 `tests/test_resume_export.py`（旧实现 10 failed / 12 passed）；改模型与 `render.py` 后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_export.py tests/test_resume_source.py` | 44 passed（3.80s） | 新增 `ResumeSnapshot.markup: Optional[str] = None`；`render.py` 改为 `markup` 非 null 原样返回、否则 `snapshot_to_source`，`text` 从同一份源码剥离；旧 front matter 生成代码删除；覆盖导出黄金文本、保存源码原样导出、旧记录无字段兼容、空快照与 HTTP 导出错误码 |
| 1.3 | 先运行 `tests/test_resume_source_api.py`（旧实现 14 failed，均为 404）；实现后运行该文件 14 passed；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` 首次 959 passed / 1 failed / 1 skipped，失败为既有 `test_resume_snapshot.py::test_model_snapshot_shape` 未包含新增的 `markup` 键，更新断言后重跑全量 | 960 passed、1 skipped（101.59s） | 新增 `ResumeSource`/`ResumeSourceUpdate` 模型、GET/PUT `/source` 路由、`service.save_source`、同步清空 `markup`、复制保留 `markup`；更新 `backend/API.md` 第 5、6 节；更新 `test_resume_snapshot.py` 形状断言接受新增 `markup` 字段（提案允许的 additive 变更）。CP1 通过 |
| 2.1 | `cd frontend && npx tsc --noEmit`、`npm run lint` | tsc 0 错误；ESLint 无警告无错误 | `ResumeSnapshot` 增加 `markup?: string \| null`；新增 `ResumeSource`；`getResumeSource` / `saveResumeSource` URL 与 `backend/app/routes/resume_export.py` 的 GET/PUT `/api/resumes/{user_id}/{resume_id}/source` 一致 |
| 2.2 | `cd frontend && npx tsc --noEmit`、`npm run lint`；临时编译 `resume-source.ts` 用 node 抽查样例 | tsc 0 错误；ESLint 无警告无错误；样例解析出基本信息/标题/简介/模块/条目/一二级要点，序列化块间空行与单个结尾换行；嵌套括号、`\\(`/`\\)` 反转义、未闭合指令与 `::` 降级段落；`背景：` 与 `**15%**` 拆片正确，未配对 `**文字` 按普通文本 | 新建 `src/lib/resume-source.ts`，语法逻辑对照 `backend/app/modules/resume_export/source.py`；包含 `DEFAULT_MODULE_TITLES`、`DEFAULT_BASIC_LABELS`、`FIELD_LABELS`、`QUICK_MODULES` 与 `parseInlineSegments` |
| 3.1 | `cd frontend && npx tsc --noEmit`、`npm run lint` | tsc 0 错误；ESLint 无警告无错误 | 新建 `src/components/resume-preview.tsx`：React 文本节点渲染（无 HTML 注入）；210mm 白底 A4、16mm 边距；`name` 大号粗体、其余 `标签：值`、`#` 标题与简介；主题色模块标题；首字徽标 + 粗体标题 + 内联 `— 时间`；教育 `学校 · 专业（学位）`、经历 `组织 · 项目 · 角色`（空字段跳过、重复去重）；一二级圆点要点；`标签：` 与 `**粗体**`；空状态；字体/字号/行距/主题色通过 CSS 变量接收，默认 `#2563EB`；未渲染任何审阅标注 |
| 3.2 | `cd frontend && npx tsc --noEmit`、`npm run lint` | tsc 0 错误；ESLint 无警告无错误 | 新建 `src/components/resume-style-controls.tsx`：字体（系统默认/宋体/黑体）、字号、行距、主题色预设与自定义取色（默认 `#2563EB`）；只回调父组件 `onChange` 本地 state，不写源码、不调保存、不写 localStorage |
| 3.3 | `cd frontend && npx tsc --noEmit`、`npm run lint` | tsc 0 错误；ESLint 无警告无错误 | 新建 `src/components/resume-code-editor.tsx`：受控 textarea 即时回调；10 个模块快捷插入按钮（含自定义 `::custom 自定义模块`），光标处插入并保证独立成行，无焦点时追加到末尾，插入后恢复光标与焦点；只读时 textarea 只读且插入按钮禁用 |
| 3.4 | `cd frontend && npx tsc --noEmit`、`npm run lint` | tsc 0 错误；ESLint 无警告无错误 | 新建 `src/components/resume-form-editor.tsx`：基本信息项增删改（新增项标签匹配默认标签时自动取 `age` 等 key）、`#` 标题与简介段落增删改、模块标题修改/上移下移/删除/快捷追加、条目增删与字段增删改（教育/经历默认字段）、要点与段落增删及一级/二级切换、异常行作为段落块保留编辑；只读时全部控件禁用 |
| 3.5 | `cd frontend && npx tsc --noEmit`、`npm run lint` | tsc 0 错误；ESLint 无警告无错误 | 新建 `src/app/workspace/resume/page.tsx`：读取 `resume_id` 与本地当前用户，并行加载快照与源码；编辑模式/源码模式切换共享同一文档，源码输入即时解析刷新预览，表单修改序列化回源码；样式工具栏仅作用预览本地 state；显式保存草稿（成功显示 `已保存 HH:mm:ss`，失败显示后端错误，无改动/只读禁用）；`submitted`/`archived` 只读提示与禁用保存；顶部返回工作区、标题、状态与导出 `.md`；`useSearchParams` 包在 `Suspense` 内；`snapshot-panel.tsx` 每行新增「预览/编辑」链接并保留查看/删除 |
| 3.6 | `cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build`；构建后 `git restore --source=HEAD --staged --worktree -- frontend/dist`、`git clean -fd -- frontend/dist`；再次 `git status --short -- frontend/dist` | tsc 0 错误；ESLint 无警告无错误；构建成功，静态路由含 `/workspace/resume`（9.96 kB）；`git status --short -- frontend/dist` 无输出 | CP2 到达。`next lint` 会在 `frontend/dist/cache` 写缓存，已 `git clean -fd -- frontend/dist` 清理；未提交 dist |
| 4.1 | 隔离数据副本 `backend/.cache/validation-20261217` + 隔离后端（`FLUXCV_ENV_FILE=backend/.cache/validation.env`，临时 `FLUXCV_ADMIN_TOKEN`、`DATA_DIR` 指向副本、无 LLM Key，端口 8017）+ 以 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8017` 构建的静态前端（本地 3002 端口伺服）；用内置浏览器工具按验收条件 1–11 逐条操作，并用隔离后端请求核对接口；`cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_source.py tests/test_resume_export.py tests/test_resume_source_api.py tests/test_resume_snapshot.py tests/test_resume_structure.py tests/test_resume_profile.py tests/test_resume_selection.py tests/test_admin_auth.py`，再跑全量 `pytest -q tests`；`cd frontend && npx tsc --noEmit`、`npm run lint` | 验收 1–11 均有实际观察证据（见下方 QA 与验收条件）；resume 相关 389 passed；tsc 0 错误、ESLint 无警告无错误；全量 `pytest -q tests` 1089 passed、8 failed、1 skipped，8 个失败全部位于 `tests/test_llm_gateway.py`，该测试文件与 `backend/app/services/llm_gateway.py` 在本会话期间被并行执行段 26 修改（`git status` 显示 `M`，非本变更加入，详见回归验证） | QA 结束已停止隔离后端与静态伺服，还原 `frontend/dist`。QA 期间浏览器观察到：源码模式点击快捷插入按钮时焦点已移到按钮，按“无焦点则追加到末尾”规则插入并恢复焦点/光标；验收 4 允许光标/末尾 |
| 4.2 | `git restore --source=HEAD --staged --worktree -- frontend/dist`、`git clean -fd -- frontend/dist`；`git status --short -- frontend/dist`；`git diff --stat -- backend/data frontend/dist`；`git status --short` | `git status --short -- frontend/dist` 无输出；`git diff --stat -- backend/data frontend/dist` 无输出；`git status --short` 只剩并行执行段 26 的 `M backend/app/services/llm_gateway.py`、`M backend/tests/test_llm_gateway.py`（本变更未触碰） | 本变更未改动 `backend/data/` 与 `frontend/dist`；隔离副本位于被忽略的 `backend/.cache/` |

## 规格一致性

检查时间：2026-12-17　轮次：第 2 轮（复查）
改动范围：bb0588f..HEAD，本变更 23 个文件（区间内另含并行变更 llm-provider-abstraction 的提交，不属于本变更范围，未纳入核对）
检查方式：按规格一致性检查逐条对照 `tasks.md`、规格变更三份、`design.md` 与改动范围代码；前端按设计 D9 无自动化测试框架，场景行为以代码路径与阶段 5 浏览器 QA 记录核对
复查说明：第 1 轮发现 W1（模块快捷插入光标处不可达），与代码审查意见一并在阶段 5 修复（见审查表与 QA 修复复验）；本轮按同一清单复核，W1 记为符合。

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 13 | 13 | 0 | 0 | 0 |
| 需求（新增、修改） | 21 | 21 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 规格变更无 REMOVED 小节 | 0 |
| 需求（改名） | 0 | 0 | 0 | 规格变更无 RENAMED 小节 | 0 |
| 场景 | 88 | 88 | 0 | 0 | 0 |
| 设计决定 | 9 | 9 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

### CRITICAL

无。

### WARNING

无。

第 1 轮 W1 复查记录：已修复（提交 `8223a7e`），记为符合。`frontend/src/components/resume-code-editor.tsx` 快捷插入按钮增加 `onMouseDown={(event) => event.preventDefault()}` 保留 textarea 焦点与选区；浏览器复验：光标 42 点击「专业技能」后 `::skills 专业技能` 插入到索引 42（非末尾）、焦点回到 textarea，无焦点点击仍追加到末尾（见 QA 修复复验）。

### SUGGESTION

无。

### 未核实

无。

### 结论

没有 CRITICAL、WARNING、SUGGESTION；第 1 轮 W1 已修复并复验。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 0 错误；ESLint `✔ No ESLint warnings or errors` | 无 | 无 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_source.py tests/test_resume_export.py tests/test_resume_source_api.py tests/test_resume_snapshot.py tests/test_resume_structure.py tests/test_resume_profile.py tests/test_resume_selection.py tests/test_admin_auth.py` | 392 passed（61.49s，含阶段 5 新增 3 项回归测试） | 无 | 无 |
| 集成 | 隔离后端上的浏览器 QA（列表→编辑→源码/表单→样式→保存→导出→只读/409→复制/同步；阶段 5 修复后复验快捷插入光标/末尾、表单滚动与空状态） | 验收 1–11 覆盖，修复复验通过（见 QA） | 无 | 无 |
| 兼容性回归 | 全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 1139 passed、1 skipped（536.35s） | 无 | 无（阶段 4 QA 时并行执行段 26 未提交改动造成的 8 项失败，已在其后提交中修复；阶段 5 复跑全量通过） |
| 端到端 | 隔离数据副本静态导出页面 + 隔离后端，内置浏览器实际操作 | 验收 1–11 覆盖（见 QA） | 无 | 无 |
| 性能与安全 | 源码注入 `<script>window.__xss=1</script>`、`<img src=x onerror="window.__xss=2">`、坏指令 `@[broken(`、未知模块；GET/PUT source 权限与 422/409 | `window.__xss` 未定义；预览中 script/img 元素为 0、无 on* 属性；坏行按文本显示；无令牌 401、非法 user 400、缺失资源 404、只读 409、校验 422 | 无 | 无 |
| 提交信息 | commit-msg hook（每次提交自动校验）；`sh tools/check-commit-msg.sh --range bb0588f..HEAD` 等价格式检查（本环境无 `sh`，用 PowerShell 按同一正则逐条核对 `git log` 首行） | bb0588f..HEAD 全部提交首行符合格式；阶段 4/5 提交均经 commit-msg hook 放行 | 无 | 无 |

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|
| [WARNING][引入] `backend/app/modules/resume_export/source.py:417-424` 纯文本的条目标题拼装逻辑在通用分支（条目不含 `school`、`organization` 或 `project` 字段）没有排除 `time` 字段：该字段会先按 `标签：值` 放入正文，末尾又追加 `｜时间`，于是时间被重复输出（如只填 role 和 time 的经历条目，或只填 major 和 time 的教育条目，导出纯文本会得到 `角色：算法实习生 · 时间：2023｜2023`），并且这与预览的 `角色：算法实习生 — 2023` 不一致；用户可以在编辑模式中新增条目、跳过组织/学校字段，然后触发该问题。依据：spec resume-export / 纯文本（“其他字段按 `标签：值` 用 ` · ` 连接”）及产物未覆盖该输入组合 | 子 agent 第 1 轮 #1 | 成立，已修复：`_entry_heading` 统一跳过 `time` 字段再拼接标题，新增 `test_text_entry_without_school_or_organization_does_not_duplicate_time` 回归测试（392 passed / 全量 1139 passed） |
| [WARNING][引入] `frontend/src/components/resume-form-editor.tsx:268-277` 编辑模式下点击快捷插入模块时，代码只调用了 `onChange` 把模块追加到 `doc.sections` 末尾，没有实现“滚动到新模块”这一行为；快捷按钮位于表单底部、模块列表下方，因此新模块会渲染在当前视口之外，用户看不到这次改动的结果。依据：design.md D5 模块快捷插入（“编辑模式在 `doc.sections` 末尾追加并滚动到新模块”） | 子 agent 第 1 轮 #2 | 成立，已修复：`appendModule` 标记 `scrollToLastRef`，`useEffect` 在模块变化后对最后一个 `[data-resume-section]` 调用 `scrollIntoView({ block: "nearest" })`；tsc/lint 通过，浏览器复验 `scrollY 0→5258`、新卡片位于视口（见 QA 修复复验） |
| [WARNING][引入] `backend/tests/test_resume_source.py:210-220` 场景「行首记号」只断言了 `@[x](y)` 输出为 `\@[x](y)`，没有断言段落以 `::模块` 开头时源码必须输出 `\::模块`（`escape_line` 的 `::`、`# `、`- `、`\` 分支均无生成侧断言），导致该场景无法证明；`backend/tests/test_resume_source.py:310-326` 中纯文本非要点行只验证了 `#`、`-` 行首转义，没有验证 `+`、`*`、`>`、`\` 这四个行首（旧测试的参数化覆盖已经删除）。依据：spec resume-export / 场景「行首记号」「用户内容的净化」 | 子 agent 第 1 轮 #3 | 成立，已补测试：`::模块` 源码生成转义与回解析为段落，以及纯文本 `+`、`*`、`>`、`\`、顶层 `-` 行首转义（`test_text_escapes_all_marker_prefixes`）；后端测试通过 |
| [SUGGESTION][引入] `backend/app/modules/resume_export/source.py:327-329` `_profile_lines` 对 `self_evaluation` 直接把任意形状的 `content` 交给 `clean()`（内部用 `str()` 转换），当历史快照或异常记录中该字段的形状不符合预期（非字符串）时，输出的是 Python repr，而不是按规格跳过该模块。依据：spec resume-export / 档案模块的写法（“内容不是预期形状的模块跳过而不报错”）、design.md Risks 旧快照形状异常容错 | 子 agent 第 1 轮 #4 | 采纳，已修复：`self_evaluation` 非 `str` 时返回空（跳过模块），新增 `test_source_skips_profile_modules_with_unexpected_shapes` 回归测试 |
| [SUGGESTION][引入] `backend/tests/test_resume_snapshot.py:119` 修改了 `test_model_snapshot_shape` 的字段集合断言，以接受新增的 `markup`；但该文件不在 `tasks.md` 任务 1.2 或 1.3 的 `Files` 清单内（这项改动属于 1.2 快照新增可选 `markup` 字段的测试维护），因此文件范围超出了任务约定。依据：tasks.md 1.2、1.3 Files | 子 agent 第 1 轮 #5 | 不处理：这是接受新增 `markup` 字段对快照形状断言的必要维护，已在任务验证 1.3 备注；不改写历史任务的 Files 清单 |
| 第 2 轮复查：无新增 CRITICAL / WARNING / SUGGESTION；5 条处理的核实结果均成立（#5 合理不处理），W1 修复未引入新问题 | 子 agent 第 2 轮复查 | 复查通过，无需追加修复 |

## QA

### 环境

- 隔离数据副本：`backend/.cache/validation-20261217`（从 `backend/data/` 复制，`backend/.cache/` 被 `.gitignore` 忽略；未改动 `backend/data/`）。
- 隔离配置：`backend/.cache/validation.env`（被 `.gitignore` 忽略），仅含临时管理令牌与指向 `backend/.cache/validation-20261217` 的 `DATA_DIR`；经 `FLUXCV_ENV_FILE` 指向它启动后端，未加载 `backend/.env` 的 LLM Key。
- 隔离后端：`backend\venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8017`（cwd `backend`）。启动日志 `API Key configured: False`；`GET /api/config` 返回 `has_api_key: false`。
- 预置旧格式数据：脚本 `backend/.cache/seed_validation.py` 写入 `resumes/<uid>.json` 一份无 `markup` 字段的草稿快照 `resume-draft-001`（`basic_info`/`education`/`internship_experience`/`skills`/`honors`，JD 岗位「算法工程师」），并复制档案到动态生成的本地用户 id；另在隔离副本中写入一份同结构旧记录 `resume-old-002` 供导出接口核对。
- 前端：`cd frontend && $env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8017"; npm run build` 通过；静态产物由临时脚本 `backend/.cache/validation_static_server.py` 在 `http://localhost:3002` 伺服（默认 CORS 允许 `localhost:3000-3005`）。浏览器通过内置浏览器工具（`browser_navigate`/`browser_snapshot`/`browser_click`/`browser_fill`/`browser_press_key`/`browser_evaluate`/`browser_take_screenshot`）操作。
- QA 结束：停止隔离后端与静态伺服；`frontend/dist` 已还原。
- 接口核对脚本：`backend/.cache/qa_api_checks.py`，结果写入 `backend/.cache/qa-api-results.json`。

### 操作与观察

1. **列表进入与初始预览**：`/workspace?tab=snapshot` 显示旧格式快照「张明-算法工程师-草稿 草稿 校招 字节跳动 · 算法工程师」，点击「预览/编辑」进入 `/workspace/resume?resume_id=resume-draft-001`；页面立即显示编辑表单与右侧预览，内容含 张明、电话/邮箱、算法工程师、教育经历、实习经历、专业技能、荣誉奖项。预览容器与样式实测：`width=793.7px`（210mm）、`height=1122.5px`（297mm）、`backgroundColor=rgb(255, 255, 255)`、字体为系统栈、`fontSize=14px`、`lineHeight=21px`、主题色变量 `#2563EB`；4 个模块标题 `color=rgb(37, 99, 235)`。旧快照无 `markup` 字段直接打开成功。
2. **源码编辑与即时预览、安全**：切到「源码模式」，将源码替换为含基本信息/`#` 标题/简介/`::education`/`::internship_experience`/未知 `::unknown_mod 未知模块`/多指令条目/一二级要点/`**粗体**` 与异常行（`<script>window.__xss=1</script>`、`<img src=x onerror="window.__xss=2">`、`@[broken(`）的内容。预览即时更新为「李明、电话/年龄、高级算法工程师、个人简介第一段，重点突出…」；`window.__xss` 未定义（`null`）；预览内 `script=0`、`img=0`、无任何 `on*` 属性；两行脚本按字面文本显示；未知模块成为「未知模块」分区，`@[foo](bar)` 显示为 `foo：bar`，未闭合的 `@[broken(` 作为段落显示并被序列化为 `\@[broken(`；`**重点**` 与 `**背景：**` 渲染为 `<strong>`。保存按钮变为可用并显示「有未保存的修改」。
3. **样式工具栏只改预览**：依次选择主题色墨绿、字体宋体、字号 16px、行距 1.8；预览实测 `fontFamily="SimSun", "Songti SC", "Noto Serif CJK SC", serif`、`fontSize=16px`、`lineHeight=28.8px`、主题变量 `#0F766E`、模块标题 `rgb(15, 118, 110)`；源码长度保持 446、内容前缀不变；`localStorage` 仅有 `fluxcv_admin_token`、`fluxcv_current_user`，无样式键。保存后再次切到主题色玫红，预览模块标题变为 `rgb(190, 18, 60)`，源码长度仍 653、保存按钮仍禁用、无未保存提示；接口核对快照 `updated_at` 仍为 `2026-12-17T02:57:46.158758Z`、`markup` SHA256 不变（`98eb9a9…129df1`）；隔离后端日志中样式切换期间没有 PUT 请求。
4. **表单与源码双视图**：切到「编辑模式」，修改姓名「李明」→「王芳」、新增基本信息项「政治面貌：中共党员」（源码 key `political_status`）、标题改为「资深后端工程师」、简介追加文字、模块标题「教育经历」→「教育背景」；在教育背景新增一条要点并切换为二级（源码 `  - 教育背景要点：专业排名前 5%`）；在实习经历新增条目（`美团 · 外卖推荐 · 算法实习生 — 2024.01-2024.03`）；点击快捷插入「工作经历」在文档末尾追加 `::work_experience`。切到源码模式看到等价源码（含上述所有改动及保留的异常行/未知模块），切回编辑模式实测输入值仍含 王芳、中共党员、资深后端工程师、教育背景、美团、工作经历；预览同步显示「政治面貌：中共党员」等新增内容。
5. **模块快捷插入**：源码模式点击「荣誉奖项」→ 末尾出现 `::honors 荣誉奖项`；点击「证书与语言」→ 末尾出现 `::certificates 证书与语言`；点击「自定义模块」→ 末尾出现 `::custom 自定义模块`；预览分别出现对应标题。点击按钮时焦点先离开 textarea，按“无焦点则追加到源码末尾”规则插入，插入后焦点与光标恢复到插入点；编辑模式点击「工作经历」在文档末尾追加模块（见上）。
6. **保存、重开与只读**：点击保存出现「已保存 10:57:46」且保存按钮禁用；接口核对 `updated_at` 从 `02:54:34.539477Z` 变为 `02:57:46.158758Z`、`markup` 长度 653、`GET source` 返回 `{resume_id, content}` 且与 `markup` 完全一致（含保存的编辑内容）；刷新编辑页后表单/预览/源码仍为保存内容（源码长度 653）。保存前后档案文件 SHA256 一致（`0d773abd…f02dfa`，文件 `LastWriteTime` 仍为保存前的 10:54:34），点库文件为空，未写点库和档案。用 API 复制出 `submitted` 和 `archived` 快照后在编辑器打开：横幅分别显示「当前快照状态为“已投递”，内容只读…」「当前快照状态为“已淘汰”，内容只读…」；保存按钮禁用；表单 53/54 输入禁用/只读（剩余 1 个为预览样式取色器）；源码 textarea `readOnly=true`；10 个快捷插入按钮全部禁用；`PUT /source` 两者均返回 409，`code=RESUME_STATUS_CONFLICT`，`details={"status":"submitted"/"archived","action":"source"}`，且快照 `markup` 不变。
7. **source 接口错误码**：`GET /api/resumes/bad%20user!/resume-draft-001/source` → 400 `INVALID_USER_ID`；`GET /api/resumes/<uid>/no-such-resume/source` → 404 `RESUME_NOT_FOUND`（`details.resume_id=no-such-resume`）；不带管理令牌 `GET source` → 401 `UNAUTHORIZED`。另核对 `PUT source` 缺 `content`、带多余字段、`content` 长度 100001 均为 422。
8. **导出**：保存过源码的快照 `GET export?format=markup` 内容与 `GET source` 完全一致；`format=text` 无 `#` 开头行、无 `---`、无 `<!--`，含「王芳」「政治面貌：中共党员」「资深后端工程师」「复旦大学 · 软件工程（硕士）｜2020-2023」等纯文本。旧记录 `resume-old-002`（无 `markup`）`GET source` 200 且以 `@[name](姓名: 张明)` 生成，`format=markup` 与该生成源码一致，`format=text` 不含 `#` 行/`---`/`<!--`。界面：编辑页「导出 .md」显示「已导出“张明-算法工程师-草稿（副本）.md”」；工作区导出 Tab 对草稿分别导出 Markdown 与纯文本，显示「已导出“张明-算法工程师-草稿.md”」「已导出“张明-算法工程师-草稿.txt”」，无错误提示。
9. **同步清空源码与复制保留**：复制已保存源码的草稿 → 201、新快照为 `draft`，`markup` 与保存源码相同，`GET source` 等于保存内容；对该副本 `POST /sync` → 200，快照 `markup` 变为 `null`，`GET source` 重新由模块生成（207 字符，以 `# 算法工程师` 开头，含刷新后的实习经历，不再包含保存的「王芳」编辑内容）。另核对已投递/已淘汰副本的 409（见第 6 条）。
10. **无 LLM Key**：隔离后端启动日志 `API Key configured: False`，`GET /api/config` `has_api_key=false`；上述全部列表、编辑、预览、保存、导出、只读、复制、同步操作均成功，无 AI 报错或 AI 入口依赖。
11. **预览视觉**：截图核对与 DOM 实测：白底单栏 A4（210mm×297mm）、默认蓝色 `#2563EB` 模块标题、条目标题前首字徽标（复/腾/美）与粗体标题及内联 `— 2022.06-2022.09`、紧凑行距与一二级圆点要点、`标签：` 与 `**粗体**` 生效；预览文本和 DOM 中无「批注/水印/小红书/红框/高亮」等审阅标注，无 img/script 元素。

### 阶段 5 修复复验

环境同上：用 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8017 npm run build` 重新构建前端并在 3002 静态伺服、8017 隔离后端，浏览器操作后停止并还原 `frontend/dist`。

- **W1 光标处插入**：源码模式将光标置于索引 42 后点击「专业技能」，源码长度 653→667，`::skills 专业技能` 出现在索引 42（非末尾，片段 `[phone](电话: 13900000000)\n::skills 专业技能\n@[age](年龄: 25)`），焦点回到 textarea。
- **无焦点仍在末尾**：切换编辑模式再切回源码模式使 textarea 无焦点后点击「荣誉奖项」，源码长度 667→681 且以 `::honors 荣誉奖项` 结尾。
- **表单快捷插入滚动**：编辑模式点击「项目经历」后模块卡片由 8 变 9，页面 `scrollY` 0→5258，新卡片 `getBoundingClientRect` top=124.67、bottom=376.50（视口高 410，可见），标题为「项目经历」。
- **空状态**：源码模式输入空白字符后预览显示「暂无内容，请在左侧输入源码或编辑表单，右侧会实时显示预览。」，无 `[role=alert]` 错误。
- **静态检查**：`npx tsc --noEmit` exit=0；`npm run lint` `✔ No ESLint warnings or errors`；`npm run build` 通过，之后已还原 `frontend/dist`。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 列表进入编辑页、立即显示 A4 预览、旧快照生成源码 | 浏览器：列表「预览/编辑」→ `/workspace/resume?resume_id=resume-draft-001`，预览 `793.7×1122.5px`、含全部模块；`resume-draft-001` 与 `resume-old-002` 均无 `markup` 字段，`GET source` 200 且以 `@[name](姓名: 张明)` 生成；浏览器直接打开无报错 | 通过 |
| 2. 源码编辑即时更新预览；未知/错误行按文本，不崩溃、不执行 HTML/脚本 | 浏览器替换源码后预览即时显示新姓名/标题/模块/要点/粗体；`window.__xss` 未定义，预览 `script=0`/`img=0`、无 `on*` 属性；`<script>`、`<img …>`、`@[broken(` 按字面文本显示；未知模块成为分区 | 通过 |
| 3. 表单与源码双向同步、增删改不丢 | 浏览器表单修改姓名/新增信息项/标题/简介/模块标题/新增要点并切二级/新增条目/新增模块 → 源码等价（`political_status`、`  - 教育背景要点…`、美团条目、`::work_experience`）→ 切回表单值保留，预览一致；异常行与未知模块保留 | 通过 |
| 4. 模块快捷插入：源码模式插入 `::模块`，编辑模式末尾追加 | 源码模式点击荣誉奖项/证书与语言/自定义模块得到 `::honors 荣誉奖项`、`::certificates 证书与语言`、`::custom 自定义模块`；编辑模式点击工作经历得到 `::work_experience` 及预览「工作经历」；阶段 5 修复复验：光标索引 42 点击「专业技能」插入到索引 42（非末尾），无焦点点击仍追加末尾，编辑模式新模块滚动到视口 | 通过 |
| 5. 样式工具栏只改预览，不写源码与快照 | 主题墨绿/宋体/16px/1.8 后预览计算样式变化而源码长度/内容不变；localStorage 无样式键；保存后切玫红源码长度仍 653、保存禁用、接口 `updated_at` 与 `markup` 哈希不变，后端无 PUT | 通过 |
| 6. 草稿保存源码、重开一致、`updated_at` 更新、点库档案不变；已投递/已淘汰只读且 PUT 409 | 「已保存 10:57:46」；`updated_at` 02:54:34→02:57:46；`GET source` 等于 `markup`（653 字符）；刷新后内容保留；档案 SHA256 与 mtime 未变、点库为空；已投递/已淘汰编辑页只读、保存禁用、快捷插入禁用、textarea readOnly；PUT 均 409 `RESUME_STATUS_CONFLICT` 且 `details={status, action:"source"}`、`markup` 未变 | 通过 |
| 7. `GET source` 返回 `{resume_id, content}`；400 `INVALID_USER_ID`、404 `RESUME_NOT_FOUND`；未保存时返回生成源码 | `qa-api-results.json`：`keys=["content","resume_id"]`；非法 user → 400 `INVALID_USER_ID`；不存在简历 → 404 `RESUME_NOT_FOUND`；无令牌 401；旧记录无 `markup` 返回生成源码 | 通过 |
| 8. 导出统一新源码、纯文本无 `#`/`---`/`<!--`；保存过源码的导出反映保存内容 | `export?format=markup` 等于保存源码/生成源码；`format=text` 的 `lines_starting_hash=[]`、`has_triple_dash=false`、`has_html_comment=false`，含纯文本断言项；编辑页与工作区导出 UI 均提示导出成功 | 通过 |
| 9. 同步后保存源码清空并重新生成；复制保留源码 | 复制 201 `copy_markup_equals_saved=true`、`copy_source_equals_saved=true`；同步后 `markup=null`、`GET source` 重新生成（207 字符、以 `# 算法工程师` 开头、不含保存编辑） | 通过 |
| 10. 后端 pytest 无新增失败；前端 tsc/lint/build；隔离浏览器 QA | 本变更相关测试 392 passed（含 3 项阶段 5 新增回归测试）；阶段 5 全量 `pytest -q tests` 1139 passed、1 skipped；tsc 0 错误、lint 0 警告/错误、build 通过并还原 dist；浏览器 QA 覆盖 1–11 与修复复验 | 通过 |
| 11. 预览按最终样式参考呈现且无审阅标注 | 截图与 DOM：白底单栏 A4、蓝色模块标题 `rgb(37, 99, 235)`、首字徽标 复/腾/美、粗体标题内联 `— 时间`、紧凑行距与圆点要点、`标签：`/`**粗体**` 生效；无批注/水印/红框/高亮文本或元素，无 img/script | 通过 |

## 未覆盖的范围

- 未使用真实 LLM 验证 AI 入口：本变更不调用 LLM，且验收要求无 Key 可用，已在无 Key 隔离后端覆盖。
- 未在移动端小视口、Safari/Firefox 等其他浏览器或并发多用户下测试。
- 阶段 4 QA 时全量测试的 8 项 LLM 失败已由并行执行段 26 在其提交中修复；阶段 5 复跑全量为 1139 passed、1 skipped。

## 交付

### 规格同步报告（阶段 6）

- 变更：`resume-editor`；处理能力：`resume-editor`（新建）、`resume-export`（合并）、`resume-snapshot`（合并）。
- 阻塞：无；新建后 Purpose 为 TBD：无；退役：无。
- 明细：
  - `.viberigor/specs/resume-editor/spec.md`：新建，8 条需求（简历源码语法、源码读取、草稿保存源码、编辑页与实时预览、表单与源码双向同步、模块快捷插入、样式工具栏、预览渲染样式），35 个场景。
  - `.viberigor/specs/resume-export/spec.md`：合并，修改 6 条需求（协议文本的整体结构、经历模块的写法、档案模块的写法、纯文本、用户内容的净化、只读与冻结），共 7 条需求、26 个场景；新增/删除/改名：无。
  - `.viberigor/specs/resume-snapshot/spec.md`：合并，修改 7 条需求（保存简历、冻结的内容、列表与读取、修改草稿、同步点库最新、复制为新简历、写入安全与不触及其他数据），共 12 条需求、44 个场景；新增/删除/改名：无。
- 自检：无 `ADDED/MODIFIED/REMOVED/RENAMED` 标题；每条需求有 SHALL/MUST 与至少一个场景；场景有 WHEN/GIVEN 与 THEN；无重名需求；未提及内容与顺序未变；三份正式规格与规格变更逐条一致。实际交付范围、正式规格与 `tasks.md` 三者一致。

### 变更说明

- 新增独立简历编辑页 `/workspace/resume?resume_id=...`（从工作区快照列表「预览/编辑」进入）：左侧「编辑模式 / 源码模式」双视图与模块快捷插入，右侧字体、字号、行距、主题色工具栏与 A4 实时预览；预览呈现首字徽标、内联时间、一二级要点与 `标签：`/`**粗体**` 强调，不渲染审阅标注。样式切换只影响预览，不改源码与快照。
- 新增简历源码语法：顶部 `@[key](标签: 值)` 基本信息、`# 标题`、`::模块` 分节、`@[字段](值)` 条目指令、`- ` 要点（行首两空格为二级）；格式错误或无法识别的行按普通文本显示，不执行 HTML/脚本。
- 新增 `GET/PUT /api/resumes/{user_id}/{resume_id}/source`（返回 `{resume_id, content}`）；PUT 仅草稿可用，已投递/已淘汰返回 409 `RESUME_STATUS_CONFLICT`。快照新增可选 `markup` 字段保存源码；旧快照读取时按新语法从 `modules` 生成源码，无需迁移。
- 导出格式统一为新源码：`GET .../export?format=markup` 输出源码稿（保存过源码时原样输出），`format=text` 从同一份源码剥离记号；依赖旧 front matter 格式的调用方需要适配。
- 草稿同步点库最新会清空已保存源码并由最新模块重新生成；复制快照保留源码；点库与档案不受影响。未配置 LLM Key 时编辑、预览与导出全部可用。
- 升级注意：无数据迁移；已保存的旧快照保持可读，首次读取源码/导出时按新语法生成。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/resume-editor/spec.md`（新建）、`.viberigor/specs/resume-export/spec.md`、`.viberigor/specs/resume-snapshot/spec.md`；本阶段提交 `docs(resume-editor): 同步正式规格并补充变更说明` |
| PR | 已完成 | [#26](https://github.com/SinanHammer/fluxcv/pull/26)（base `main`，head `feat/resume-editor`）；独立分支基于 `origin/main`（`c2aab7d`）重放本任务 18 个提交，排除并行执行段 26 改动与共享 `workflow-state.md`；分支验证：后端全量 `957 passed, 1 skipped`、resume 相关 8 文件 `392 passed`、`npx tsc --noEmit` 0 错误、`npm run lint` 无警告无错误 |
| 合并 | 已完成 | PR #26 已合并（merge commit `89722a1`，2026-12-17T05:37:48Z）；已用 `git fetch origin && git merge-base --is-ancestor ba09dab origin/main` 验证输出 `merged` |
| 发布 | 未做 | 本项目当前无固定生产发布流程，本次为本地功能交付 |
| 发布后验证 | 未做 | 同上 |

本任务记下的范围外问题：无。
