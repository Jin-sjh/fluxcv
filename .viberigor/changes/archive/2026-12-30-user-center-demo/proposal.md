# Proposal

## Why

新用户注册或登录后默认直接进入空白的工作区，没有引导，也看不到积分、账号信息与入口清单，容易不知道从哪里开始；同时目前缺少一条零成本、零 AI 消耗的完整流程体验，让每个登录用户在真正消耗积分之前先熟悉从选点、快照、导出到 AI 增强的完整操作。

工作区当前的导出入口也分散且不完整：顶部按钮只能导出 Markdown（`.md`），「功能」弹窗里的「导出」页签才提供 Markdown、纯文本与打印另存 PDF，而且列表式界面与编辑页正在操作的这份简历脱节；用户需要更直接的导出（含图片 PNG），并由编辑页顶部统一承接。

## Classification

- **Type**: feature（用户中心落地页、独立演示模式、工作区导出入口调整）
- **Level**: L2（C3 跨 `/resumes`、`/login`、`/register`、新增 `/demo` 与 `/workspace` 多个前端页面与模块；R2 仅前端展示与交互变化，不改后端接口、数据结构、权限或生产数据，回退为还原前端提交。取较高 L2。）

## What Changes

1. **`/resumes` 原地升级为「用户中心」**
   - 路由 `/resumes` 不变，页面标题改为「用户中心」；现有简历列表保留为其中一个区块（全部现有操作不变）。
   - 新增账号信息区：显示当前登录用户名、积分余额（复用 `GET /api/credits/balance`），提供修改密码与登出入口。
   - 新增「演示使用」入口，点击进入 `/demo`。
2. **登录、注册默认跳转改为 `/resumes`**
   - 登录或注册成功且没有 `?next=` 时进入 `/resumes`；带同站 `?next=` 深链时仍优先跳原目标。
3. **新增独立演示页 `/demo`**
   - 纯前端预置数据（预置简历与用户人设），不发起真实 LLM 调用、不扣积分、不读写真实账号数据；后端不可用时仍可完整走通。
   - 采用步骤引导 + 高亮指定控件：页面显示「第 x / N 步」与当前操作说明，高亮当前唯一应点击的按钮或入口；输入框与编辑、删除等可自由修改的操作禁用；点对后展示该步预设结果并进入下一步；点错或点非高亮控件不推进流程；支持上一步、重新开始、退出演示回到 `/resumes`。
   - 步骤覆盖：我的简历列表 → 工作区信息库（浏览预置人设、项目、经历点并勾选）→ 生成/查看快照 → 导出（使用新的导出菜单）→ AI 增强全部功能（JD 匹配选点、经历补齐追问、导入简历预览、草稿审阅），每步响应均为预设内容。
   - 不演示注册登录、修改密码、积分与账号管理等页面；用户不能自由修改任何内容。
4. **工作区顶部导出按钮升级，移除功能区导出页签**
   - 顶部「导出 .md」改为「导出」下拉菜单，导出当前打开的这份简历，包含四种格式：
     - Markdown（`.md`，`format=markup`）
     - 纯文本（`.txt`，`format=text`）
     - PDF（沿用现有打印另存流程，`format=markup` 渲染 A4 打印视图）
     - PNG（新增：单张完整长图，A4 宽度、高度随内容，文件名与简历标题一致，纯前端生成，不新增后端接口或 `format` 枚举）
   - 删除「功能」弹窗中的「导出」页签及 `ExportPanel` 列表式导出界面；旧 `?tab=export` 按未知 tab 处理（模态框不展开）。
   - 同步更新正式规格中关于一级入口、`?tab=export`、顶部「导出 .md」与每份快照导出按钮的描述。

## Existing Behavior To Preserve

- **`/resumes` 简历管理行为**：读取当前用户全部简历并按默认顺序展示标题/状态/场景/JD/时间/投递信息，新建空白草稿并打开 `/workspace?resume_id=<id>`，草稿提供编辑、重命名、标记已投递，已投递提供标记已淘汰，任意状态可复制与删除，加载/空列表/错误与重试、操作中禁用与错误保留输入，以及会话失效跳登录后回到 `/resumes`（依据 `.viberigor/specs/resume-management/spec.md`、`frontend/src/app/resumes/page.tsx`）。
- **登录/注册与深链**：`?next=` 只接受同站绝对路径并优先于默认跳转；登录/注册错误内联展示、429 保留输入；`SessionGate` 未登录跳 `/login?next=<当前路径>` 与会话过期重定向（依据 `frontend/src/app/login/page.tsx:21-29`、`frontend/src/app/register/page.tsx:23-28`、`frontend/src/components/session-gate.tsx`、`user-auth` 规格）。
- **工作区其余入口与状态**：模态框「简历信息库」「AI 增强」（仅 `llm_available=true` 时）、「快照」的行为，`?tab=overview|profile|entry|ai|select|snapshot` 展开与定位、`?tab=ai` 无 AI 时显示信息库并保留 `tab`、各面板常驻挂载/切换与收起再展开保留输入、展开态与滚动位置、Esc/遮罩/关闭按钮与 `tab` 同步（依据 `core-workspace`、`resume-library`、`workspace-ai` 规格与 `frontend/src/app/workspace/page.tsx`）。
- **工作区编辑与保存**：`/workspace?resume_id=<id>` 打开、无 id 时打开最新草稿或新建、顶部返回「我的简历」在未保存修改时确认、只读状态（已投递/已淘汰）不能修改与保存、保存与未保存状态提示、实时预览、场景/参考案例/样式工具栏（依据 `resume-editor` 规格、`frontend/src/app/workspace/resume-editor.tsx`）。
- **导出接口与内容规则**：`GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text` 的请求/响应/错误码、协议文本与纯文本的生成与净化规则、只读冻结、任意状态可导出均不变；浏览器打印另存 PDF 的打印视图只显示简历内容、打印标题不进入正文、取消打印不改状态；导出失败显示可读错误（依据 `resume-export` 规格）。
- **账号与积分**：登录会话、修改密码后旧会话失效并回登录页、登出清本地会话回登录页、积分余额接口与工作区余额展示刷新行为、演示账号免扣；后端接口、数据库与部署配置不变。

## Acceptance Criteria

1. 未带 `?next=` 登录或注册成功后落在 `/resumes` 并显示「用户中心」；带 `?next=/workspace?resume_id=xxx` 时仍跳到该深链。
2. `/resumes` 页面显示「用户中心」标题、账号信息区（当前用户名、积分余额、修改密码、登出）与「演示使用」入口；现有简历列表全部操作场景回归通过。
3. 点击「演示使用」进入 `/demo`；页面显示步骤引导面板（第 x / N 步 + 当前操作说明）并高亮当前应点击的控件；输入框与编辑、删除等自由修改操作被禁用；点错或点非高亮控件不推进流程。
4. 按引导可走完覆盖范围内的全部步骤（含信息库选点、快照、导出菜单与 AI 增强四项），每步展示预置内容与预设结果；支持上一步、重新开始、退出演示回到 `/resumes`。
5. 演示全程不发起真实 LLM 调用与积分扣费，不写入真实账号数据（无业务 `/api` 请求）；退出演示后真实账号的简历与积分不变；后端不可用时演示页仍能完整走通。
6. 工作区顶部「导出」菜单四项均能导出当前简历：`.md` 内容与 `format=markup` 一致、`.txt` 与 `format=text` 一致、PDF 进入打印视图并触发 `window.print()`、PNG 下载一张完整长图（内容完整无截断、A4 宽度、文件名同简历标题）；任一接口失败时显示可读错误。
7. 「功能」弹窗不再出现「导出」页签，一级入口只剩「简历信息库」「AI 增强」（AI 可用时）「快照」；`?tab=export` 打开时模态框不展开；其余 `?tab=` 键与面板状态保留行为回归通过。
8. 未登录访问 `/demo` 跳转登录页，登录成功后回到 `/demo`；未登录访问 `/resumes` 仍按既有行为跳登录并在登录后回到 `/resumes`。
9. 前端 `npm run lint`、`npx tsc --noEmit`、`npm run build` 通过，静态导出新增 `/demo` 路由；既有页面不回归，无后端或数据库改动。

## Capabilities

### New Capabilities

- `demo-mode`: 独立的预置演示页：预置简历与用户人设、步骤引导与高亮指定控件、禁止自由修改、每步预设响应、零真实 AI/积分/账号数据副作用。

### Modified Capabilities

- `resume-management`: 修改「管理页列表与入口」（页面升级为「用户中心」，新增账号信息区与「演示使用」入口，保留列表与全部操作行为）。
- `user-auth`: 修改「前端登录、注册页与会话门」（登录/注册默认跳转 `/workspace` 改为 `/resumes`，`/demo` 纳入会话门）。
- `resume-export`: 修改「浏览器打印另存 PDF」（导出入口改为工作区顶部四项菜单、仅当前简历；移除每份快照导出列表；新增 PNG 完整长图导出）。
- `core-workspace`: 修改「工作区入口相互独立」「导出为 Markdown 与纯文本」「无 Key 时工作区可用」（去掉模态框「导出」入口与 `?tab=export`；导出改由编辑页顶部菜单承接并支持 PNG）。
- `resume-library`: 修改「功能区两部分切换」「简历信息库入口与地址栏定位」（一级入口与 `?tab=` 去掉 `export`，入口数量随 AI 可用性为两或三个）。
- `resume-editor`: 修改「编辑页与实时预览」（顶部「导出 .md」改为「导出」四格式菜单）。
- `workspace-ai`: 修改「AI 增强入口按 Key 显示」「意图确认与窗口状态冻结」（一级入口清单去掉「导出」，其余 AI 行为与 `?tab=` 规则不变）。

## Impact

- **前端页面与组件**：`frontend/src/app/resumes/page.tsx`（升级为「用户中心」：账号信息区、修改密码、登出、演示入口）；新增 `frontend/src/app/demo/`（演示页、预设数据、步骤引导与预设响应）及其组件；`frontend/src/app/login/page.tsx`、`frontend/src/app/register/page.tsx`（默认落地 `/resumes`）；`frontend/src/app/workspace/page.tsx`（移除导出页签与 `ExportPanel`、顶部导出菜单与打印根节点调整）；`frontend/src/app/workspace/resume-editor.tsx`（顶部导出菜单）；`frontend/src/components/change-password.tsx`、`credits-balance.tsx`、`session-gate.tsx` 复用或小幅调整。
- **前端依赖与构建**：PNG 完整长图渲染可能在方案阶段引入纯前端渲染依赖（如 html2canvas 一类）或采用不新增依赖的画布/序列化渲染；静态导出路由由 7 条增加到 8 条（新增 `/demo`）。需同步锁文件与依赖审计。
- **规格与文档**：新增正式规格 `demo-mode`；同步修改 `resume-management`、`user-auth`、`resume-export`、`core-workspace`、`resume-library`、`resume-editor`、`workspace-ai` 七份正式规格；阶段 6 同步更新 `README.md` 等描述当前页面与导出能力的文档。
- **后端与运维**：无改动；不新增接口、数据库迁移、环境变量或部署配置；导出仍走既有 `/api/resumes/{user_id}/{resume_id}/export` 与登录会话，演示页不访问后端业务接口。
- **兼容性**：旧 `?tab=export` 链接不再展开模态框（按未知 tab 处理）；其余 `?tab=` 键与既有页面路径（`/`、`/login`、`/register`、`/resumes`、`/workspace`、`/admin/accounts`）保持可用。
