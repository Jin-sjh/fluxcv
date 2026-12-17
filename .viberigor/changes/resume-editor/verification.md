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

## 规格一致性

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

## 交付

变更说明：

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：无。
