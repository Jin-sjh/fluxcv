# resume-editor Specification

## Purpose

简历源码编辑与实时预览：与工作区快照绑定的行级源码格式、源码读取与保存接口、源码与表单双视图编辑、模块快捷插入、样式工具栏和 A4 实时预览。

## Requirements

### Requirement: 简历源码语法
简历源码 SHALL 是行级指令文本。第一个 `::` 模块行之前：`@[key](标签: 值)` 行是基本信息（标签可省，省略时取默认标签，`name` 为姓名），`# 文本` 行是标题，其余普通行是简介段落。`::key [标题]` 行开启模块，标题省略时取该 key 的默认中文标题，未知 key 也按通用模块处理。模块内 `@[key](值)` 行是一个条目的字段，`- ` 开头是要点（行首两个空格加 `- ` 为二级要点），其余行是段落。文本支持 `**粗体**`（不配对按普通文本），段落和要点开头不超过 8 个字符的 `标签：` 自动加粗。格式错误或无法识别的行 MUST 降级为普通文本，解析 MUST NOT 抛错。

#### Scenario: 解析基本信息、标题与简介
- **WHEN** 源码依次是 `@[name](姓名: 张明)`、`@[phone](13800138001)`、`# 算法工程师`、`热爱数据`
- **THEN** 基本信息有 `name` 标签"姓名"值"张明"和 `phone` 标签"电话"值"13800138001"；标题是"算法工程师"；简介是一段"热爱数据"

#### Scenario: 解析模块与条目
- **WHEN** 源码含 `::education 教育背景`，其下是 `@[school](北京大学) @[time](2021.09-2024.06)` 和 `- GPA：3.9/4.0`
- **THEN** 得到一个 key 为 `education`、标题为"教育背景"的模块，含一个字段为 school 与 time 的条目，条目下有一级要点"GPA：3.9/4.0"

#### Scenario: 默认标题与未知模块
- **WHEN** 源码是 `::internship_experience` 和 `::future`
- **THEN** 前者标题为"实习经历"；后者保留为模块，标题为 `future`

#### Scenario: 二级要点与行内粗体
- **WHEN** 要点是 `- 主项`、`  - 子项`，段落含 `**15%**` 与未配对的 `**文字`
- **THEN** 两条要点分别为一级与二级；`**15%**` 渲染为粗体，未配对的 `**` 按普通文本显示

#### Scenario: 嵌套括号、转义与容错
- **WHEN** 源码含 `@[email](a(b)c)`、`@[name](张\(明\))`、`\@[x](y)`、`@[unclosed`、`::`
- **THEN** 前两行分别是值为 `a(b)c` 和 `张(明)` 的基本信息；第三行是文本 `@[x](y)`；后两行作为普通段落保留，不抛错

### Requirement: 源码读取
`GET /api/resumes/{user_id}/{resume_id}/source` SHALL 返回 200 和 `{"resume_id", "content"}`：快照保存过源码时返回保存内容，否则由快照 `modules` 与 JD 岗位按语法生成。接口 MUST 只读，不写文件、不改变 `updated_at`，不读点库和档案，不调用 LLM、不需要 API Key。用户 id 不合法返回 400 `INVALID_USER_ID`，简历不存在或属于别的用户返回 404 `RESUME_NOT_FOUND`，缺少管理令牌返回 401 `UNAUTHORIZED`。

#### Scenario: 未保存过源码的快照
- **WHEN** 一份新建快照未保存过源码，请求它的 source
- **THEN** 返回 200，`resume_id` 为该简历 id，`content` 含 `@[name](姓名: 张三)` 与对应的 `::` 模块

#### Scenario: 已保存源码的快照
- **WHEN** 草稿保存过源码后再请求 source
- **THEN** 返回的 `content` 与保存内容逐字相同

#### Scenario: 旧快照无需迁移
- **WHEN** 数据文件里的快照记录没有 `markup` 字段
- **THEN** source 返回按 `modules` 生成的源码，数据文件不被改写

#### Scenario: 错误与只读
- **WHEN** 用户 id 含非法字符、简历不存在、或读取前后哈希数据目录，或请求不带令牌
- **THEN** 分别返回 400 `INVALID_USER_ID`、404 `RESUME_NOT_FOUND`、文件哈希与 `updated_at` 不变、401 `UNAUTHORIZED`

### Requirement: 草稿保存源码
`PUT /api/resumes/{user_id}/{resume_id}/source` SHALL 接收 `{"content": str}`（不允许多余字段，`content` 不超过 100000 个字符，违规返回 422），把源码保存到草稿快照的 `markup` 字段并返回 200 和 `{"resume_id", "content"}`，同时更新 `updated_at`；MUST NOT 修改 `modules`、点库和档案。只有 `draft` 可以保存，其他状态返回 409 `RESUME_STATUS_CONFLICT`，`details.status` 为当前状态、`details.action` 为 `"source"`。用户 id 不合法返回 400 `INVALID_USER_ID`，简历不存在返回 404 `RESUME_NOT_FOUND`。任何失败 MUST NOT 改变快照文件；接口需要管理令牌。

#### Scenario: 保存并重新读取
- **WHEN** 对草稿 PUT 合法源码后分别调用 GET source 和 GET 快照
- **THEN** GET source 返回保存内容；GET 快照的 `markup` 等于保存内容，`updated_at` 更新，`modules` 与保存前相同，点库和档案文件不变

#### Scenario: 空字符串可以保存
- **WHEN** 对草稿 PUT `{"content": ""}`
- **THEN** 返回 200；之后 GET source 返回空字符串

#### Scenario: 非草稿只读
- **WHEN** 对 `submitted` 或 `archived` 的简历 PUT source
- **THEN** 返回 409 `RESUME_STATUS_CONFLICT`，`details` 为 `{"status": 当前状态, "action": "source"}`，快照不变

#### Scenario: 请求体不合法
- **WHEN** 请求体缺少 `content`、带多余字段、`content` 不是字符串、或 `content` 超过 100000 个字符
- **THEN** 返回 422，快照文件不变

#### Scenario: 错误码与用户隔离
- **WHEN** 用户 id 不合法、简历不存在、用别的用户路径保存
- **THEN** 分别返回 400 `INVALID_USER_ID`、404 `RESUME_NOT_FOUND`、404 `RESUME_NOT_FOUND`，目标快照不变

### Requirement: 编辑页与实时预览
前端 SHALL 提供独立编辑页 `/workspace/resume?resume_id=<id>`，读取查询参数 `resume_id` 与本地当前用户加载快照和源码；快照列表每行 SHALL 提供「预览/编辑」入口进入该页。页面左侧为「编辑模式 / 源码模式」切换，右侧为实时 A4 预览与样式工具栏；源码修改后预览 MUST 即时更新，未识别或格式错误的行按普通文本展示，界面不崩溃、不把内容作为 HTML 或脚本执行。内容为空时显示空状态提示。`submitted` 与 `archived` 快照 MUST 以只读方式打开：可查看和切换预览与源码，不能修改，保存按钮禁用并有只读提示。页面在未配置 LLM Key 时 MUST 完整可用，不显示 AI 入口或 AI 报错。

#### Scenario: 从列表进入编辑页
- **WHEN** 用户在工作区快照列表点击某份快照的「预览/编辑」
- **THEN** 打开 `/workspace/resume?resume_id=<id>`，右侧立即显示该简历的 A4 预览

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

### Requirement: 表单与源码双向同步
编辑模式 SHALL 编辑与源码模式同一份文档：基本信息（标签与值，可增删信息项）、`#` 标题与简介段落、模块（标题可改、可增删、可调整顺序）及模块内条目（字段可增删改、条目可增删）、要点（含一级/二级缩进切换、可增删）与段落。任一模式的修改 MUST 同步到另一模式与预览；切到源码模式 MUST 看到规范化后的等价源码，切回编辑模式 MUST 不丢内容；表单无法结构化的行 MUST 保留为段落块随序列化写回。

#### Scenario: 表单修改同步到源码
- **WHEN** 在编辑模式把基本信息姓名改为"李雷"，新增信息项标签"年龄"值"23"
- **THEN** 切到源码模式可见 `@[name](姓名: 李雷)` 与 `@[age](年龄: 23)`，预览同步更新

#### Scenario: 源码修改同步到表单
- **WHEN** 在源码模式把教育模块标题改为"学历"并新增一个条目
- **THEN** 切到编辑模式看到标题"学历"与新条目，字段可编辑

#### Scenario: 增删模块、条目与要点
- **WHEN** 在编辑模式删除一个模块、添加一个经历条目与二级要点、上移一个模块
- **THEN** 源码模式与预览中的模块顺序、条目字段和要点层级与操作一致

#### Scenario: 无法识别的行不丢失
- **WHEN** 源码含 `@[unclosed` 这样的异常行，在编辑模式修改姓名后切回源码模式
- **THEN** 规范化源码中该行仍作为普通文本保留

### Requirement: 模块快捷插入
编辑页 SHALL 提供模块快捷插入按钮，至少包含教育经历、实习经历、工作经历、项目经历、专业技能、荣誉奖项、证书与语言、自我评价、其他经历和自定义模块。源码模式点击 MUST 在光标处（无焦点时在末尾）插入 `::key` 与对应默认标题，自定义模块插入 `::custom 自定义模块`；编辑模式点击 MUST 在文档末尾追加对应模块。快捷插入 MUST NOT 要求 LLM Key。

#### Scenario: 源码模式在光标处插入
- **WHEN** 光标位于源码中间并点击「专业技能」
- **THEN** 在光标位置插入 `::skills 专业技能`，预览出现专业技能模块

#### Scenario: 源码模式无焦点插入到末尾
- **WHEN** 源码输入框未聚焦时点击「教育经历」
- **THEN** 在源码末尾插入 `::education 教育经历`

#### Scenario: 编辑模式追加模块
- **WHEN** 在编辑模式点击「工作经历」和「自定义模块」
- **THEN** 文档末尾依次新增 `work_experience`（标题"工作经历"）与 `custom`（标题"自定义模块"）模块，表单和预览可见

### Requirement: 样式工具栏
编辑页 SHALL 提供样式工具栏：字体（系统默认、宋体、黑体）、字号、行距、主题色（默认 `#2563EB`，含预设与自定义）。这些设置 MUST 只改变预览容器外观，MUST NOT 写入源码、快照或浏览器持久化存储；刷新后恢复默认值。

#### Scenario: 切换主题色不影响内容
- **WHEN** 把主题色改为非默认颜色
- **THEN** 预览中的模块标题颜色改变，源码文本不变，不触发保存请求

#### Scenario: 刷新恢复默认
- **WHEN** 调整字体、字号、行距、主题色后刷新编辑页
- **THEN** 预览恢复系统默认字体、默认字号与行距、主题色 `#2563EB`

### Requirement: 预览渲染样式
预览 SHALL 按单栏 A4 白底呈现：页宽约 210mm、左右边距约 16mm，正文使用无衬线字体栈与紧凑行距。`name` 渲染为大号粗体姓名，其余基本信息按源文顺序显示为 `标签：值`；`#` 标题与简介紧随其后。模块标题为粗体并使用主题色。条目标题行以首字徽标的浅色圆角方块开头，后接粗体标题字段，时间以常规字重内联显示并前加 `— `：教育条目为 `学校 · 专业（学位） — 时间`，经历条目为 `组织 · 项目 · 角色 — 时间`（空字段跳过、重复名称只写一次）。要点使用圆点列表，二级要点缩进，段落与要点开头的 `标签：` 与 `**粗体**` 生效。参考图中的红框、黄色高亮、手写批注、水印等审阅标注 MUST NOT 渲染；预览 MUST NOT 使用 HTML 注入，也不抓取第三方 Logo。

#### Scenario: 姓名与基本信息
- **WHEN** 源码含 `@[name](姓名: 张明)`、`@[phone](电话: 13800138001)`、`@[email](邮箱: a@b.com)`
- **THEN** 预览顶部显示大号粗体"张明"，其后按顺序显示"电话：13800138001"与"邮箱：a@b.com"

#### Scenario: 模块标题与主题色
- **WHEN** 源码含 `::skills 专业技能`
- **THEN** 标题"专业技能"为粗体，默认颜色为 `#2563EB`；修改主题色后其颜色随主题色变化

#### Scenario: 条目标题与首字徽标
- **WHEN** 源码含 `::internship_experience` 下 `@[organization](抖音电商) @[project](营销互动) @[role](算法实习生) @[time](2025.5-2025.9)`
- **THEN** 标题行依次显示首字"抖"的圆角徽标、粗体"抖音电商 · 营销互动 · 算法实习生"、常规字重" — 2025.5-2025.9"

#### Scenario: 教育条目
- **WHEN** 教育条目是 `@[school](北京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2021.09-2024.06)`
- **THEN** 标题行显示"北京大学 · 计算机科学与技术（硕士） — 2021.09-2024.06"，学校首字徽标在左

#### Scenario: 要点与强调
- **WHEN** 条目下有 `- 背景：项目`、`  - 子项`、`- 提升 **15%**`
- **THEN** 一级要点与缩进的二级要点带圆点，"背景："与"15%"为粗体

#### Scenario: 审阅标注不出现
- **WHEN** 渲染任意源码
- **THEN** 页面不出现红框、黄色高亮、手写文字或水印元素
