# Tasks

验证命令：后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`（PowerShell：`backend\venv\Scripts\python -m pytest -q tests`）；前端 `cd frontend && npx tsc --noEmit`、`npm run lint`；页面或构建变更再加 `cd frontend && npm run build`，之后按前端目录规则还原 `frontend/dist`。前端没有测试框架，界面行为由检查点 CP2 的检查与 4.1 的浏览器 QA 验证，不新增依赖。

## 1. 后端：源码、导出与 source 接口（CP1）

- [x] 1.1 新增源码纯函数模块：快照转源码、源码转纯文本、净化/转义/容错解析
  - Files: `backend/app/modules/resume_export/source.py`（新建）、`backend/tests/test_resume_source.py`（新建）
  - Steps: 先写失败测试，覆盖 `snapshot_to_source`（基本信息默认标签、`# 岗位`、模块默认标题省略与自定义标题、经历/教育/求职意向/自我评价/技能/证书/荣誉、块间空行与单个结尾换行、未知或坏形状模块跳过、点原文与字段净化转义）与 `source_to_text`（顶层/模块块结构、条目合并标题、一二级要点、`**` 清除、行首记号转义）+ 解析辅助（嵌套括号、`\(`/`\)`/`\\` 反转义、未闭合指令降级、`\` 行首转义、未知行保留）→ 实现 `source.py` 最小实现让测试通过 → 运行
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_source.py` 全部通过
- [x] 1.2 快照新增可选 `markup` 字段，导出改为新源码口径与黄金测试
  - Files: `backend/app/models/resume_snapshot.py`、`backend/app/modules/resume_export/render.py`、`backend/tests/test_resume_export.py`
  - Steps: 先把 `tests/test_resume_export.py` 改为新的黄金源码/黄金纯文本、保存过源码时原样导出、`markup` 字段默认 null、协议文本与纯文本结构断言（旧 front matter 测试删除）；运行确认失败 → `ResumeSnapshot` 增加 `markup: Optional[str] = None`；重写 `render.py`：`render_markup` 在 `snapshot.markup` 非 null 时原样返回、否则 `snapshot_to_source`，`render_text` 对同一份源码调用 `source_to_text`，删除旧 front matter 生成代码 → 运行
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_source.py tests/test_resume_export.py` 全部通过
  - Depends on: 1.1
- [x] 1.3 source 接口、草稿保存、同步清空源码、复制保留源码与接口文档
  - Files: `backend/app/models/resume_export.py`、`backend/app/models/__init__.py`、`backend/app/routes/resume_export.py`、`backend/app/modules/resume_snapshot/service.py`、`backend/API.md`、`backend/tests/test_resume_source_api.py`（新建）
  - Steps: 先写失败测试：GET source（未保存时生成、保存后原样返回、旧记录无 `markup` 字段可读、不写文件不改 `updated_at`、400/404/用户隔离、无令牌 401）；PUT source（保存成功且 `updated_at` 更新、`modules` 与点库档案不变、空字符串可保存、422 缺字段/多余字段/非字符串/超过 100000 字符、`submitted` 与 `archived` 返回 409 且 `details` 为 `{"status", "action": "source"}`、失败时快照文件不变）；同步清空 `markup`；复制保留 `markup`；PATCH 不改 `markup` → 增加 `ResumeSource`、`ResumeSourceUpdate`（`extra="forbid"`、`max_length=100000`）模型并导出 → `routes/resume_export.py` 增加 GET/PUT `/resumes/{user_id}/{resume_id}/source`（沿用受保护路由）→ `service.save_source` 用 `_transition(..., "source", ("draft",), change)` 保存 `markup`，`sync` 的 `change` 中清空 `markup`（`copy` 经 `model_copy` 已保留，加断言确认）→ 更新 `backend/API.md` 的 source 接口与导出口径 → 运行全量后端测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过（记录通过与跳过数，不低于改动前 983 passed/1 skipped）
  - Depends on: 1.2

## 2. 前端：类型、接口与源码文档模型

- [x] 2.1 类型与 api-client 增补源码读取/保存方法
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`
  - Steps: `ResumeSnapshot` 增加 `markup?: string | null`；新增 `ResumeSource`（`resume_id`、`content`）；新增 `getResumeSource(userId, resumeId)` 与 `saveResumeSource(userId, resumeId, content)`（PUT，body `{content}`），不改已有方法签名与路径；对照后端模型与路由核对
  - Verify: `cd frontend && npx tsc --noEmit` 0 错误；方法 URL 与 `backend/app/routes/resume_export.py` 一致
- [x] 2.2 `resume-source.ts`：AST、解析、序列化、默认标题与标签映射
  - Files: `frontend/src/lib/resume-source.ts`（新建）
  - Steps: 定义 `ResumeDocument`（`basicFields`、`headline`、`summary`、`sections`）、`ResumeSection`（`key`、`title`、`entries`、`blocks`）、`ResumeEntry`（`fields`、`blocks`）、文本块（段落/一级要点/二级要点）等类型；实现 `parseResumeSource`（与后端 `source.py` 同语法：多指令一行、嵌套括号与 `\` 转义、未闭合行降级段落、`\` 行首反转义、未知模块与行保留）与 `serializeResumeDocument`（规范化输出，块间空行、单个结尾换行）；导出 `DEFAULT_MODULE_TITLES`、`DEFAULT_BASIC_LABELS`、要点标签/粗体解析辅助
  - Verify: `cd frontend && npx tsc --noEmit`、`npm run lint` 均为 0 错误；同一组黄金源码在 4.1 QA 中与后端导出逐行对照
  - Depends on: 2.1

## 3. 前端：编辑页、双视图与预览（CP2）

- [x] 3.1 预览组件 `resume-preview.tsx`
  - Files: `frontend/src/components/resume-preview.tsx`（新建）
  - Steps: 按 AST 用 React 文本节点渲染（不使用 `dangerouslySetInnerHTML` 或 `react-markdown`）：白色 A4 单栏与页边距、姓名大号粗体、其余基本信息 `标签：值`、`#` 标题与简介、主题色粗体模块标题、首字徽标与粗体条目标题及内联 `— 时间`（教育 `学校 · 专业（学位） — 时间`，经历 `组织 · 项目 · 角色 — 时间`）、一二级圆点要点、`标签：` 与配对 `**粗体**`、空状态；通过 CSS 变量接收字体/字号/行距/主题色，默认主题色 `#2563EB`
  - Verify: `cd frontend && npx tsc --noEmit`、`npm run lint` 0 错误；4.1 QA 核对样式与审阅标注不出现
  - Depends on: 2.2
- [x] 3.2 样式工具栏 `resume-style-controls.tsx`
  - Files: `frontend/src/components/resume-style-controls.tsx`（新建）
  - Steps: 字体（系统默认/宋体/黑体）、字号、行距、主题色（默认 `#2563EB`，预设与自定义取色）；只回调父组件本地 state，不写源码、不调用保存、不写 localStorage
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误；4.1 QA 确认切换只改预览
  - Depends on: 3.1
- [x] 3.3 源码模式编辑与模块快捷插入 `resume-code-editor.tsx`
  - Files: `frontend/src/components/resume-code-editor.tsx`（新建）
  - Steps: 受控 textarea 修改即时回调解析；模块快捷插入按钮（教育经历、实习经历、工作经历、项目经历、专业技能、荣誉奖项、证书与语言、自我评价、其他经历、自定义模块）在光标处插入 `::key 标题`（无焦点在末尾，自定义为 `::custom 自定义模块`），插入后恢复光标；只读时禁用输入与插入
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误；4.1 QA 确认即时预览与插入位置
  - Depends on: 3.1
- [x] 3.4 编辑模式表单 `resume-form-editor.tsx`
  - Files: `frontend/src/components/resume-form-editor.tsx`（新建）
  - Steps: 基本信息项增删改（标签/值）、`#` 标题与简介段落编辑、模块标题与上下移动/删除/新增、条目字段增删改与条目增删、要点增删与一级/二级切换、段落块保留与编辑（含异常行）、模块快捷插入在末尾追加；只读时全部禁用
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误；4.1 QA 确认双视图一致与内容不丢
  - Depends on: 2.2
- [x] 3.5 独立编辑页 `/workspace/resume`、保存与只读、快照列表入口
  - Files: `frontend/src/app/workspace/resume/page.tsx`（新建）、`frontend/src/app/workspace/snapshot-panel.tsx`
  - Steps: 页面读取 `resume_id` 查询参数与本地当前用户，加载 `getResumeSnapshot` 与 `getResumeSource`；左侧编辑模式/源码模式切换与快捷插入，右侧样式工具栏与预览；显式保存按钮（草稿且有改动时可用，成功显示"已保存 HH:mm:ss"，失败显示后端错误）；`submitted`/`archived` 只读提示与保存禁用；顶部返回工作区、标题与导出 `.md`（复用导出方法）；`useSearchParams` 包在 Suspense 内以兼容静态导出；快照列表每行增加「预览/编辑」链接，保留原查看/删除
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误；4.1 QA 覆盖加载、实时预览、保存重开、只读与导出
  - Depends on: 3.2、3.3、3.4
- [x] 3.6 CP2：前端静态检查、构建与还原
  - Files: 无
  - Steps: 运行类型检查、Lint、构建；构建后用 `git restore --source=HEAD --staged --worktree -- frontend/dist` 与 `git clean -fd -- frontend/dist` 还原
  - Verify: `cd frontend && npx tsc --noEmit` 0 错误；`cd frontend && npm run lint` 0 错误且无警告；`cd frontend && npm run build` 通过；`git status --short -- frontend/dist` 无残留改动
  - Depends on: 3.1–3.5

## 4. 端到端验收（CP3）

- [ ] 4.1 隔离数据副本浏览器 QA 覆盖验收条件 1–11，结果记入 `verification.md`
  - Files: `.viberigor/changes/resume-editor/verification.md`（新建）
  - Steps: 把 `backend/data/` 复制到临时目录（如 `backend/.cache/validation-<日期>`），用临时 `FLUXCV_ADMIN_TOKEN` 与 `DATA_DIR` 副本启动隔离后端（不配 LLM Key）；前端指向隔离后端；按验收条件逐条操作：从列表进入、A4 预览与样式、源码编辑即时更新、异常行与脚本不执行、表单双视图增删改、快捷插入、样式切换不影响源码与保存、保存后重开一致、已投递只读与 409、source 错误码、导出 markup/text 内容与下载、无 Key 可用；记录每条实际观察与命令输出，结束后停止隔离后端
  - Verify: 验收 1–11 每条有证据；`cd backend && ./venv/Scripts/python -m pytest -q tests` 通过
  - Depends on: 1.3、3.6
- [ ] 4.2 确认 `backend/data/` 与 `frontend/dist` 未被本变更改动
  - Files: 无
  - Verify: `git status --short` 与 `git diff --stat -- backend/data frontend/dist` 中没有本变更产生的条目
  - Depends on: 4.1
