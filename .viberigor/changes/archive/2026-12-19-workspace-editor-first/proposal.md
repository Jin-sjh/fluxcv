# Proposal

## Why

进入 `/workspace` 看到的是「核心工作区」四个 tab 页面，简历编辑页被藏在 `/workspace/resume?resume_id=…` 里，只有从快照列表点「预览/编辑」才进得去。用户要的是进来就编辑简历，录入、选点、快照、导出这些功能收在侧边抽屉里随用随开。现在打开工作区看不到简历，编辑页改了布局也看不到。

## Classification

- **Type**: feature
- **Level**: L3（C3 跨前后端页面、路由与快照接口；R3 改动 `POST /api/resumes` 的选择下限、`PATCH` 的可改字段并删除编辑页路由，属公共契约与核心链路）

## What Changes

- `/workspace` 主体改为简历编辑页：顶栏（标题、状态、保存、导出 .md）+ 左侧编辑 / 右侧 A4 预览，沿用提交 `f6bfd3f` 的布局。
- 打开规则：带 `?resume_id=<id>` 打开该快照；不带参数时打开最近一份草稿；一份草稿都没有时立即创建空白草稿并落盘，然后打开它。
- 录入、手动选点、快照、导出与 AI 增强收进 `/workspace` 的侧边可展开抽屉。
- `?tab=entry|select|snapshot|export` 保留，语义改为「进入后自动展开抽屉并定位到该功能」；不带 `tab` 时抽屉收起。
- **BREAKING** 后端 `POST /api/resumes/{user_id}` 的 `selection` 下限由 1 项放宽为 0 项，用于创建空白草稿。
- **BREAKING** 后端 `PATCH /api/resumes/{user_id}/{resume_id}` 新增可选字段 `scenario`，只有空白草稿可以改。
- **BREAKING** 删除独立编辑页路由 `/workspace/resume`；快照列表「预览/编辑」改指 `/workspace?resume_id=<id>`，旧链接 404。
- 空白草稿在编辑页可以改场景；场景决定左栏模块快捷插入按钮的顺序，按钮集合不变。

## Existing Behavior To Preserve

- 四个功能各自独立可用、不规定操作顺序（`.viberigor/specs/core-workspace/spec.md`），搬进抽屉后仍然可以直达，不要求先做别的功能。
- 编辑页行为（`.viberigor/specs/resume-editor/spec.md`）：编辑模式与源码模式双向同步、模块快捷插入（源码模式在光标处、无焦点时追加末尾；编辑模式追加到末尾）、样式工具栏只影响预览且不持久化、`submitted`/`archived` 只读、源码保存、空状态、无法识别的行按普通文本且不执行脚本。
- 快照行为（`.viberigor/specs/resume-snapshot/spec.md`）：默认标题 `YYYY-MM-DD #N`、可不带 JD 创建、列表/查看/删除、导出 `.md` 与 `.txt` 内容与接口 `content` 一致、状态机与既有错误码不变。
- 点库行为：录入写入点库、旧档案迁移只在点击按钮时执行、选点只允许 `confirmed` 与 `locked`。
- AI 增强只在 `GET /api/config` 的 `config.llm_available=true` 时出现，不改变四个核心功能；无 Key 时工作区完整可用、不显示 AI 入口或报错。
- 后端：读取快照只读快照文件、不读点库和档案；写文件失败不落盘；非草稿的写操作仍返回 409 `RESUME_STATUS_CONFLICT`；缺管理令牌仍返回 401。
- 首页指向 `/workspace` 的链接不变；无管理令牌时的令牌输入弹窗不变。

## Acceptance Criteria

1. 打开 `/workspace`（不带参数）且已有草稿：主区是最近一份草稿的编辑页（顶栏标题与状态、左侧编辑、右侧预览），抽屉收起。
2. 打开 `/workspace`（不带参数）且没有草稿：自动创建一份空白草稿（`POST /api/resumes` 返回 201），主区显示它的编辑页；刷新后打开的还是同一份，不会再建一份。
3. `POST /api/resumes/{user_id}` 传 `selection: []` 返回 201，快照 `modules` 只含档案模块；请求体缺 `selection` 仍返回 422；某一项的 `point_ids` 为空仍返回 422。
4. 打开 `/workspace?tab=entry|select|snapshot|export`：抽屉自动展开并显示对应功能；在抽屉里切换功能或收起抽屉时，地址栏的 `tab` 参数同步变化。
5. 快照列表的「预览/编辑」打开 `/workspace?resume_id=<id>` 并显示该快照；`/workspace/resume` 不再是可用页面（静态导出产物里没有它）。
6. 空白草稿在编辑页改场景：`PATCH` 返回 200，`scenario` 更新，`modules`、`markup` 与点库、档案文件不变；左栏快捷插入按钮顺序随场景变化，集合不变。
7. 非空白草稿或非草稿改场景：`PATCH` 返回 409，快照文件不变；这两种情况下编辑页不显示场景选择器。
8. `?resume_id=` 指向不存在或别人的快照：沿用现有错误提示与「重试」入口，不自动改开别的简历。
9. 抽屉里的录入、手动选点、快照创建与删除、导出 `.md`/`.txt` 仍可用；`llm_available=true` 时抽屉里有 AI 增强，`false` 时没有。
10. `?resume_id=` 指向 `submitted` 或 `archived` 快照：编辑页只读，保存按钮禁用并有只读提示。
11. 后端 `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过；前端 `npm run lint` 0 错误 0 警告、`npx tsc --noEmit` 0 错误、`npm run build` 通过。
12. 在隔离数据副本上用浏览器实测验收 1、2、4、5、6、9、10。

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `core-workspace`: 四个入口改为抽屉、`?tab=` 语义、空白草稿自动创建、快照列表「预览/编辑」改指 `/workspace?resume_id=<id>`
- `resume-editor`: 编辑页改为 `/workspace` 主体、删除独立编辑页路由、空白草稿的场景选择与按场景排序的快捷插入
- `resume-snapshot`: 保存简历的 `selection` 允许 0 项；修改简历新增 `scenario` 字段且只限空白草稿

## Impact

- 前端：`frontend/src/app/workspace/page.tsx`（重写）、新增 `frontend/src/app/workspace/resume-editor.tsx`、删除 `frontend/src/app/workspace/resume/page.tsx`、`snapshot-panel.tsx` 的链接、`src/lib/api-client.ts` 与 `src/types/index.ts` 增补。
- 后端：`backend/app/models/resume_snapshot.py`、`backend/app/modules/resume_snapshot/service.py`、`backend/tests/test_resume_snapshot.py`。
- 文档：`README.md`、`项目说明文档.md` 里 `/workspace/resume` 的说明，`backend/API.md` 的保存与修改契约。
- 存量数据：不需要迁移，旧快照照常读取；旧的 `/workspace/resume` 链接失效。

## 假设

- 空白草稿不能追加选点（不新增接口）；要把点库内容放进简历，仍在抽屉「快照」里新建快照。
- 只有空白草稿可改场景；已选点的草稿不提供切换。
- 抽屉里的导出与编辑页顶栏「导出 .md」并存。
