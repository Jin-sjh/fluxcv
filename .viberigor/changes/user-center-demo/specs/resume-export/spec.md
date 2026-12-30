# Spec Delta

## MODIFIED Requirements

### Requirement: 浏览器打印另存 PDF
工作区编辑页顶部 SHALL 提供「导出」下拉菜单，仅针对当前打开的简历提供「Markdown (.md)」「Markdown (.txt)」「PDF（打印另存）」「PNG 长图 (.png)」四项；功能区 MUST NOT 再提供导出页签或按快照列表导出入口。导出只读已保存快照冻结的内容，不包含未保存修改，草稿、已投递与已淘汰均可导出。点击 PDF SHALL 以 `GET /api/resumes/{user_id}/{resume_id}/export?format=markup` 取回协议文本，解析后渲染 A4 排版并调用 `window.print()`，由浏览器打印对话框完成「另存为 PDF」；不新增后端接口、PDF 依赖或 `format` 枚举（`format=pdf` 仍返回 422）。打印视图 MUST ONLY 显示简历内容，不显示界面按钮、导航或遮罩；打印标题用于另存默认文件名，不进入正文。接口失败 SHALL 显示可读导出错误且不影响其它格式；取消打印 MUST NOT 改变页面状态或已导出文件内容。

#### Scenario: 导出菜单仅四项且只导出当前简历
- **WHEN** 用户打开任意一份简历并在编辑页顶部点击「导出」
- **THEN** 下拉菜单只显示「Markdown (.md)」「Markdown (.txt)」「PDF（打印另存）」「PNG 长图 (.png)」四项且不出现导出页签；点击 Markdown 下载名为净化标题的 `.md` 文件，内容与 `format=markup` 响应一致；点击纯文本下载同名 `.txt`，内容与 `format=text` 响应一致

#### Scenario: 只读简历与未保存修改
- **GIVEN** 当前打开的是已投递或已淘汰的只读简历，或草稿中存在未保存修改
- **WHEN** 用户通过顶部菜单执行任一格式导出
- **THEN** 导出成功，内容为已保存的快照，不包含未保存的修改

#### Scenario: 导出 PDF 打印视图
- **WHEN** 用户点击「PDF（打印另存）」
- **THEN** 请求 `format=markup`，出现 A4 简历打印视图（内容与 Markdown 导出同源）并触发 `window.print()`；打印媒体下界面按钮与遮罩隐藏

#### Scenario: 取消打印与接口失败
- **WHEN** 用户在打印对话框点取消，或 `format=markup` 请求失败
- **THEN** 取消时页面状态不变、不报错；失败时显示可读错误且不影响 Markdown、纯文本与 PNG 导出

## ADDED Requirements

### Requirement: PNG 完整长图导出
「导出」菜单的「PNG 长图 (.png)」SHALL 在浏览器前端把当前简历的完整快照渲染为单张 PNG 长图并触发下载，MUST NOT 新增后端接口或扩展 `format` 枚举。图像 SHALL 保持 A4 宽度（约 794 CSS px）、高度随全部内容增长不截断、白底、无预览阴影或描边，内容与 `format=markup` 渲染结果同源；文件名 SHALL 为与 Markdown/纯文本相同的净化标题加 `.png`。捕获前 SHALL 等待文档字体与可访问图片就绪再等两帧布局稳定；默认 2 倍像素比，当高度乘像素比超过安全上限时 SHALL 自动降为 1 倍以保留完整高度。渲染依赖 SHALL 为纯前端库并按需动态加载。PNG 生成失败 SHALL 显示可读错误且不影响 Markdown、纯文本与 PDF；外链图片因目标站未提供 CORS 头可能缺失，MUST NOT 阻断整体导出。

#### Scenario: 导出完整长图
- **WHEN** 用户点击「PNG 长图 (.png)」且渲染成功
- **THEN** 下载一张名为 `<净化标题>.png` 的单张图片，宽度为 A4 宽、高度覆盖全部简历内容不截断、背景为白色，无预览阴影或描边

#### Scenario: 长内容自适应像素比
- **GIVEN** 当前简历内容很长，高度乘 2 倍的画布尺寸超过安全上限
- **WHEN** 用户点击「PNG 长图 (.png)」
- **THEN** 以 1 倍像素比生成完整高度的长图，不裁剪内容

#### Scenario: PNG 失败不影响其它格式
- **WHEN** 接口失败、渲染库加载失败、节点未就绪或 `toBlob` 抛错/返回空
- **THEN** 显示可读的 PNG 导出错误，不触发下载，Markdown、纯文本与 PDF 仍可正常导出

#### Scenario: 不新增后端接口
- **WHEN** 用户执行 PNG 导出并检查网络请求
- **THEN** 只请求既有 `format=markup` 接口与前端静态资源，不出现新的导出接口或 `format=png` 请求
