# Spec Delta

## ADDED Requirements

### Requirement: 编辑页前往简历管理
编辑页顶栏左上角 SHALL 提供「我的简历」入口，点击后打开 `/resumes` 管理页，MUST NOT 再打开工作区抽屉。当前简历有未保存的修改时，点击「我的简历」SHALL 先向用户确认；用户取消时 MUST 留在当前简历且修改不丢失。编辑页加载失败页的「我的简历」链接 SHALL 指向 `/resumes`。

#### Scenario: 点击我的简历进入管理页
- **WHEN** 用户在编辑页点击「我的简历」
- **THEN** 打开 `/resumes` 管理页，抽屉不打开

#### Scenario: 有未保存修改时确认
- **WHEN** 当前简历有未保存的修改，用户点击「我的简历」并在确认框取消
- **THEN** 仍停在当前简历的编辑页，修改没有丢失

#### Scenario: 加载失败页的我的简历链接
- **WHEN** 编辑页因简历不存在而显示加载失败
- **THEN** 页面上的「我的简历」链接指向 `/resumes`

## MODIFIED Requirements

### Requirement: 编辑页与实时预览
前端 SHALL 以 `/workspace` 作为简历编辑页：带 `?resume_id=<id>` 时读取该快照与源码，不带时按「进入工作区时打开简历」的要求决定打开哪一份。页面顶部是标题、状态、保存与「导出 .md」，左侧为「编辑模式 / 源码模式」切换，右侧为实时 A4 预览与样式工具栏；源码修改后预览 MUST 即时更新，未识别或格式错误的行按普通文本展示，界面不崩溃、不把内容作为 HTML 或脚本执行。内容为空时显示空状态提示。`submitted` 与 `archived` 快照 MUST 以只读方式打开：可查看和切换预览与源码，不能修改，保存按钮禁用并有只读提示。页面在未配置 LLM Key 时 MUST 完整可用，不显示 AI 入口或 AI 报错。系统 MUST NOT 再提供独立的 `/workspace/resume` 页面。

#### Scenario: 从管理页进入编辑页
- **WHEN** 用户在「我的简历」管理页点击某份简历的「编辑」或「查看」
- **THEN** 打开 `/workspace?resume_id=<id>`，主区立即显示该简历的 A4 预览

#### Scenario: 源码修改即时更新预览
- **WHEN** 在源码模式把 `@[name](姓名: 张明)` 改为 `@[name](姓名: 李雷)`
- **THEN** 预览中的姓名立即变为"李雷"

#### Scenario: 容错与脚本不执行
- **WHEN** 源码含 `@[unclosed`、`<script>window.__x=1</script>`、`<img src=x onerror=window.__y=1>`
- **THEN** 这些文本按普通文字显示，页面没有 script 或 img 元素，`window.__x` 与 `window.__y` 均未定义

#### Scenario: 空状态
- **WHEN** 源码为空或只含空白
- **THEN** 预览显示空状态提示，页面不报错

#### Scenario: 只读快照
- **WHEN** 打开状态为 `submitted` 或 `archived` 的快照
- **THEN** 源码输入和表单均为只读，保存按钮禁用，页面显示只读提示；预览和模式切换可用

#### Scenario: 无 Key 可用
- **WHEN** 服务端未配置 LLM Key 时打开编辑页
- **THEN** 加载、编辑、预览和保存都成功，页面没有 AI 入口或 AI 报错

#### Scenario: 旧编辑页链接失效
- **WHEN** 打开 `/workspace/resume?resume_id=<id>`
- **THEN** 不显示简历编辑页

### Requirement: 进入工作区时打开简历
打开 `/workspace` 且不带 `resume_id`（或 `resume_id` 为空串）时，前端 SHALL 打开该用户最近保存的一份草稿快照；只有快照列表读取成功且没有草稿时，才 SHALL 立即创建一份空白草稿（`POST /api/resumes/{user_id}`，`selection` 为空数组）并打开它。创建成功后 MUST 把 `resume_id` 写进地址栏，刷新页面时 MUST 打开同一份而不是再建一份。列表或创建失败时 MUST 显示错误并提供重试入口，不创建草稿。带 `resume_id` 打开时 MUST 只打开该快照，快照不存在或属于别的用户时沿用加载失败的错误提示与重试入口。从编辑页前往「我的简历」管理页时，若当前简历有未保存的修改，界面 MUST 先向用户确认（见「编辑页前往简历管理」）。

#### Scenario: 有草稿时打开最近一份
- **WHEN** 用户有两份草稿快照，打开 `/workspace`
- **THEN** 主区显示最近保存的那份草稿的编辑页，地址栏带上它的 `resume_id`

#### Scenario: 没有草稿时创建空白草稿
- **WHEN** 用户没有任何草稿快照，打开 `/workspace`
- **THEN** 前端创建一份空白草稿并显示它的编辑页，地址栏带上它的 `resume_id`；刷新后仍是这一份，不再新建

#### Scenario: 列表读取失败
- **WHEN** 读取快照列表的请求失败
- **THEN** 页面显示错误信息和「重试」入口，不创建空白草稿，不显示编辑页

#### Scenario: 创建失败
- **WHEN** 创建空白草稿的请求失败
- **THEN** 页面显示错误信息和「重试」入口，不显示编辑页

### Requirement: 空白草稿改场景
编辑页 SHALL 为空白草稿（状态为 `draft` 且 `modules` 里没有任何经历模块的快照）显示场景选择器，选项取自 `GET /api/scenarios` 的场景模板（取不到时退回内置的实习、校招、社招三项）；修改后调用 `PATCH /api/resumes/{user_id}/{resume_id}` 写入 `scenario`，成功后左栏模块快捷插入按钮按新场景重排，按钮集合不变，并刷新页面持有的快照列表数据。保存过源码的空白草稿仍可改场景，改场景 MUST NOT 清空已保存的源码。非空白草稿与非草稿快照 MUST NOT 显示场景选择器。

#### Scenario: 空白草稿改场景
- **WHEN** 空白草稿在编辑页把场景从「校招」改成「社招」
- **THEN** 请求返回 200，快照的 `scenario` 变为 `social_recruit`，快捷插入按钮顺序按社招模板重排，集合不变，之后在 `/resumes` 管理页该简历的场景显示为社招

#### Scenario: 场景模板读取失败
- **WHEN** `GET /api/scenarios` 请求失败
- **THEN** 场景选择器仍显示内置的实习、校招、社招三项，快照仍可改场景

#### Scenario: 保存过源码的空白草稿改场景
- **WHEN** 空白草稿保存过源码后改场景
- **THEN** 请求返回 200，`markup` 与保存的源码逐字相同

#### Scenario: 已选点的草稿不显示场景选择器
- **WHEN** 打开一份含有经历模块的草稿
- **THEN** 编辑页不显示场景选择器
