# Spec Delta

## MODIFIED Requirements

### Requirement: 编辑页与实时预览
前端 SHALL 以 `/workspace` 作为简历编辑页：带 `?resume_id=<id>` 时读取该快照与源码，不带时按「进入工作区时打开简历」的要求决定打开哪一份。页面顶部是标题、状态、保存与「导出」下拉菜单（「Markdown (.md)」「Markdown (.txt)」「PDF（打印另存）」「PNG 长图 (.png)」，仅导出当前打开的简历，见 `resume-export`），左侧为「编辑模式 / 源码模式」切换，右侧为实时 A4 预览与样式工具栏；源码修改后预览 MUST 即时更新，未识别或格式错误的行按普通文本展示，界面不崩溃、不把内容作为 HTML 或脚本执行。内容为空时显示空状态提示。`submitted` 与 `archived` 快照 MUST 以只读方式打开：可查看和切换预览与源码，不能修改，保存按钮禁用并有只读提示。页面在未配置 LLM Key 时 MUST 完整可用，不显示 AI 入口或 AI 报错。系统 MUST NOT 再提供独立的 `/workspace/resume` 页面。

#### Scenario: 从管理页进入编辑页
- **WHEN** 用户在「我的简历」管理页点击某份简历的「编辑」或「查看」
- **THEN** 打开 `/workspace?resume_id=<id>`，主区立即显示该简历的 A4 预览

#### Scenario: 顶部导出菜单
- **WHEN** 用户在编辑页顶部点击「导出」
- **THEN** 展开包含「Markdown (.md)」「Markdown (.txt)」「PDF（打印另存）」「PNG 长图 (.png)」的下拉菜单，只针对当前打开简历导出，不再有单独的「导出 .md」按钮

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
- **THEN** 源码输入和表单均为只读，保存按钮禁用，页面显示只读提示；预览、模式切换与导出菜单可用

#### Scenario: 无 Key 可用
- **WHEN** 服务端未配置 LLM Key 时打开编辑页
- **THEN** 加载、编辑、预览、保存与四种格式导出都成功，页面没有 AI 入口或 AI 报错

#### Scenario: 旧编辑页链接失效
- **WHEN** 打开 `/workspace/resume?resume_id=<id>`
- **THEN** 不显示简历编辑页
