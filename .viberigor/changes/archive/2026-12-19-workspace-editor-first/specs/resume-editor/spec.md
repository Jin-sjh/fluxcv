# Spec Delta

## ADDED Requirements

### Requirement: 进入工作区时打开简历
打开 `/workspace` 且不带 `resume_id`（或 `resume_id` 为空串）时，前端 SHALL 打开该用户最近保存的一份草稿快照；只有快照列表读取成功且没有草稿时，才 SHALL 立即创建一份空白草稿（`POST /api/resumes/{user_id}`，`selection` 为空数组）并打开它。创建成功后 MUST 把 `resume_id` 写进地址栏，刷新页面时 MUST 打开同一份而不是再建一份。列表或创建失败时 MUST 显示错误并提供重试入口，不创建草稿。带 `resume_id` 打开时 MUST 只打开该快照，快照不存在或属于别的用户时沿用加载失败的错误提示与重试入口。切换到另一份简历时，若当前简历有未保存的修改，界面 MUST 先向用户确认。在抽屉里删除当前打开的快照时，若它有未保存的修改，界面 MUST 先向用户确认；删除后 MUST 去掉地址栏的 `resume_id` 并按同样的规则重新打开一份简历。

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

#### Scenario: 有未保存修改时切换简历
- **WHEN** 当前简历有未保存的修改，用户在抽屉的快照列表点击另一份快照的「预览/编辑」并取消确认
- **THEN** 仍停在当前简历，修改没有丢失

#### Scenario: 删除当前打开的快照
- **WHEN** 用户在抽屉里删除主区正在编辑的快照
- **THEN** 地址栏的 `resume_id` 被去掉，主区改为最近一份草稿；没有草稿时新建一份空白草稿

#### Scenario: 删除有未保存修改的当前快照
- **WHEN** 主区正在编辑的快照有未保存的修改，用户在抽屉里点删除并取消确认
- **THEN** 快照没有被删除，仍停在当前简历

### Requirement: 空白草稿改场景
编辑页 SHALL 为空白草稿（状态为 `draft` 且 `modules` 里没有任何经历模块的快照）显示场景选择器，选项取自 `GET /api/scenarios` 的场景模板（取不到时退回内置的实习、校招、社招三项）；修改后调用 `PATCH /api/resumes/{user_id}/{resume_id}` 写入 `scenario`，成功后左栏模块快捷插入按钮按新场景重排，按钮集合不变，并刷新抽屉里的快照列表。保存过源码的空白草稿仍可改场景，改场景 MUST NOT 清空已保存的源码。非空白草稿与非草稿快照 MUST NOT 显示场景选择器。

#### Scenario: 空白草稿改场景
- **WHEN** 空白草稿在编辑页把场景从「校招」改成「社招」
- **THEN** 请求返回 200，快照的 `scenario` 变为 `social_recruit`，快捷插入按钮顺序按社招模板重排，集合不变，抽屉快照列表里的场景同步更新

#### Scenario: 场景模板读取失败
- **WHEN** `GET /api/scenarios` 请求失败
- **THEN** 场景选择器仍显示内置的实习、校招、社招三项，快照仍可改场景

#### Scenario: 保存过源码的空白草稿改场景
- **WHEN** 空白草稿保存过源码后改场景
- **THEN** 请求返回 200，`markup` 与保存的源码逐字相同

#### Scenario: 已选点的草稿不显示场景选择器
- **WHEN** 打开一份含有经历模块的草稿
- **THEN** 编辑页不显示场景选择器

## MODIFIED Requirements

### Requirement: 编辑页与实时预览
前端 SHALL 以 `/workspace` 作为简历编辑页：带 `?resume_id=<id>` 时读取该快照与源码，不带时按「进入工作区时打开简历」的要求决定打开哪一份。页面顶部是标题、状态、保存与「导出 .md」，左侧为「编辑模式 / 源码模式」切换，右侧为实时 A4 预览与样式工具栏；源码修改后预览 MUST 即时更新，未识别或格式错误的行按普通文本展示，界面不崩溃、不把内容作为 HTML 或脚本执行。内容为空时显示空状态提示。`submitted` 与 `archived` 快照 MUST 以只读方式打开：可查看和切换预览与源码，不能修改，保存按钮禁用并有只读提示。页面在未配置 LLM Key 时 MUST 完整可用，不显示 AI 入口或 AI 报错。系统 MUST NOT 再提供独立的 `/workspace/resume` 页面。

#### Scenario: 从列表进入编辑页
- **WHEN** 用户在抽屉的快照列表点击某份快照的「预览/编辑」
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

### Requirement: 模块快捷插入
编辑页 SHALL 提供模块快捷插入按钮，集合固定为教育经历、实习经历、工作经历、项目经历、专业技能、荣誉奖项、证书与语言、自我评价、其他经历和自定义模块；按钮顺序 MUST 按快照场景的模板模块顺序排列，模板里没有的模块保持原有相对顺序排在后面。源码模式点击 MUST 在光标处（无焦点时在末尾）插入 `::key` 与对应默认标题，自定义模块插入 `::custom 自定义模块`；编辑模式点击 MUST 在文档末尾追加对应模块。快捷插入 MUST NOT 要求 LLM Key。

#### Scenario: 源码模式在光标处插入
- **WHEN** 光标位于源码中间并点击「专业技能」
- **THEN** 在光标位置插入 `::skills 专业技能`，预览出现专业技能模块

#### Scenario: 源码模式无焦点插入到末尾
- **WHEN** 源码输入框未聚焦时点击「教育经历」
- **THEN** 在源码末尾插入 `::education 教育经历`

#### Scenario: 编辑模式追加模块
- **WHEN** 在编辑模式点击「工作经历」和「自定义模块」
- **THEN** 文档末尾依次新增 `work_experience`（标题"工作经历"）与 `custom`（标题"自定义模块"）模块，表单和预览可见

#### Scenario: 按钮顺序随场景变化
- **WHEN** 快照场景是 `campus_recruit`
- **THEN** 第一个按钮是「教育经历」，「自定义模块」排在最后；场景是 `social_recruit` 时第一个按钮是「自我评价」，按钮集合不变
