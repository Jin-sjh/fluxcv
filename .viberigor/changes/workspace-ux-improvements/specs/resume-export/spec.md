# 规格变更：工作区三项体验改进 + AI 增强轻量诊断工作台

## ADDED Requirements（resume-export）

### Requirement: 浏览器打印另存 PDF
导出入口 SHALL 为每份快照提供「导出 PDF」按钮。点击后 SHALL 以既有 `GET /api/resumes/{user_id}/{resume_id}/export?format=markup` 取回协议文本，解析为简历文档后渲染 A4 排版并调用 `window.print()`，由浏览器打印对话框完成「另存为 PDF」；不新增后端接口、不新增 PDF 依赖、不改变 `format` 枚举（后端 `format=pdf` 仍返回 422）。打印视图 MUST ONLY 显示简历内容，MUST NOT 显示界面按钮、导航或遮罩；打印标题用于浏览器另存默认文件名，不进入简历正文。接口失败时 SHALL 沿用导出错误提示；取消打印 MUST NOT 改变页面状态或已导出文件内容。Markdown（`.md`）与纯文本（`.txt`）导出行为 MUST NOT 改变。

#### Scenario: 导出 PDF 打印视图
- **WHEN** 用户点击某份快照的「导出 PDF」
- **THEN** 请求 `format=markup`，出现 A4 简历打印视图（内容与 Markdown 导出同源）并触发 `window.print()`；打印媒体下界面按钮与遮罩隐藏

#### Scenario: 取消打印与接口失败
- **WHEN** 用户在打印对话框点取消，或 `format=markup` 请求失败
- **THEN** 取消时页面状态不变、不报错；失败时显示可读错误且不影响 `.md`/`.txt` 按钮
