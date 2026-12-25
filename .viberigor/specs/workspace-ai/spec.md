# workspace-ai Specification

## Purpose
在工作区中提供按服务端 LLM Key 可用性显示的 AI 增强能力：JD 匹配选点、缺口追问补点、导入抽取与 AI 草稿审阅，让 AI 结果经人工预览、编辑和确认后进入既有选点与快照流程，同时保持无 Key 时核心工作区完全可用，且响应与错误详情不泄露密钥或上游原文、日志经脱敏不泄露密钥。

## Requirements

### Requirement: AI 增强入口按 Key 显示
当用户已登录且服务端 LLM 可用时，工作区模态框一级入口 SHALL 显示「AI 增强」，选中后显示单一对话式主窗口（左侧对话区、右侧结果与功能区、底部统一输入与快捷按钮）；JD 匹配选点、缺口追问补点、完整简历导入与 AI 草稿审阅四个功能 SHALL 由主窗口按用户输入判断并确认后进入对应处理面板，或由用户从快捷按钮/功能列表手动选择（不再以四个平铺 Tabs 作为主入口）；用户未登录或 LLM 不可用时 MUST NOT 显示「AI 增强」一级入口、AI 子功能入口或 AI 相关报错，直接打开 `/workspace?tab=ai` 时显示简历信息库面板。工作区 SHALL 以有效登录会话与 `GET /api/ai/status` 的 `llm_available` 作为显示依据（`llm_available` 为 `true` 表示已保存密钥或当前 provider 不需要密钥，如本地 Ollama/vLLM/回环地址；响应另含 `has_api_key`）；只有已登录时才发起该探测，未登录时 MUST NOT 发起。登录状态变化后工作区 SHALL 重新探测并更新显示，无需刷新页面。AI 增强 MUST NOT 改变简历信息库整合面板、快照、导出入口及 `?tab=` 行为。

#### Scenario: 登录后 LLM 可用时显示 AI 入口
- **WHEN** 用户注册或登录成功后打开工作区，服务端已配置 `FLUXCV_API_KEY` 且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 模态框一级入口显示「AI 增强」；选中后显示单一主窗口（对话区、结果与功能区、统一输入与快捷按钮），可从主窗口进入 JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅四个处理面板，同时简历信息库面板、快照、导出仍可正常使用

#### Scenario: 本地模型免 Key 时显示 AI 入口
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `has_api_key=false`、`llm_available=true`（当前 provider 为不需要密钥的本地服务）
- **THEN** 模态框一级入口显示「AI 增强」，用户无需填写密钥即可使用 AI 功能

#### Scenario: LLM 不可用时隐藏
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `llm_available=false`（当前 provider 需要密钥但未配置），用户打开工作区
- **THEN** 页面不显示「AI 增强」一级入口、AI 子功能入口或任何 AI 报错；用户仍能在信息库面板完成录入、选点、创建快照和导出

#### Scenario: 重新登录后无需刷新恢复
- **WHEN** 工作区因未登录或 LLM 不可用而没有显示「AI 增强」，用户随后完成登录，且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 无需刷新页面即可显示「AI 增强」一级入口

#### Scenario: 未登录不发起探测
- **WHEN** 用户未登录打开 `/workspace`
- **THEN** 前端不发起 `GET /api/ai/status` 探测，不显示「AI 增强」一级入口，也不出现 AI 相关报错

#### Scenario: 探测失败不影响核心流程
- **WHEN** 工作区加载时 `GET /api/ai/status` 返回 401、503、网络失败或其他错误
- **THEN** 页面不显示「AI 增强」一级入口，也不在 AI 区域展示错误；信息库面板、快照、导出仍按既有行为可用

### Requirement: 导入抽取接口契约
`POST /api/experience/structure` SHALL 是 `/api/experience` 路由组下唯一的端点；动态 `POST /api/experience/{user_id}` 等旧 CRUD 路由已移除（带会话请求返回 404，见 `legacy-cleanup`），静态抽取路由不再需要防动态路由抢占的注册顺序防御。该接口对应 `resume-import` 的「单条经历导入」模式，不再是唯一导入入口，契约不变。请求 MUST 为 JSON `{raw_input}`（禁止多余字段；去首尾空白后非空且不超过 10000 字），响应 SHALL 返回 `{project:{name,organization,role,time,type}, points:[{line,tags,metric?}]}`。LLM 输出经网关 `experience_structuring` 宽松承接并清洗：项目名为空按无效输出；非法类型回退 `other`；坏点、空行、重复行丢弃，`line` 非空且不超过 2000 字，`tags` 单个不超过 20 字且最多 5 个，`metric` 空串或超过 100 字变为 `null`，`points` 最多保留 10 条；清洗后无有效点按无效输出。抽取接口 MUST NOT 写入点库或档案。

#### Scenario: JSON 请求返回项目与多条点草稿
- **WHEN** 受登录会话保护调用 `POST /api/experience/structure`，请求体为 `{"raw_input":"一段经历原文"}`，LLM 返回合法项目信息与多条 `line/tags/metric`
- **THEN** 返回 200 和项目信息（名称、组织、角色、时间、类型为合法六种之一）及多条点草稿（每条含 `line`、`tags` 与可选 `metric`）；点库与档案不新增记录

#### Scenario: 静态路由唯一命中
- **WHEN** 调用 `POST /api/experience/structure` 并提交合法 JSON 请求体
- **THEN** 请求命中抽取接口并返回 200，不返回 404，也不会命中任何按 `user_id` 的动态路由

#### Scenario: 请求校验失败不调用模型
- **WHEN** 请求体为空、`raw_input` 为空白或超过 10000 字、含多余字段或 JSON 畸形
- **THEN** 返回 422，且不调用 LLM、不写入点库或档案

#### Scenario: 输出清洗
- **WHEN** LLM 返回混合类型字段、非法项目类型、空行、重复行、超长标签或超长 `metric`
- **THEN** 返回清洗后的项目信息与有效点：类型回退 `other`，坏项被丢弃，`tags` 去空白去重并受限，`metric` 空串或超长变为 `null`；清洗后没有可用点时返回 502 `LLM_FAILED` 且 `details.reason` 为 `invalid_output`

#### Scenario: 抽取接口错误分类与不泄露
- **WHEN** 抽取时未配置 Key，或上游失败、超时、返回无效输出，且上游错误文本含有密钥
- **THEN** 未配置 Key 返回 503 `LLM_NOT_CONFIGURED`；超时、上游错误、输出无效返回 502 `LLM_FAILED` 且 `details` 只含对应的 `reason`；响应与错误详情不包含密钥或上游原文，日志经脱敏不包含密钥（非密钥上游文本按网关既有规则写入日志）

### Requirement: 导入预览编辑与保存
工作区「完整简历导入 → 单条经历导入」模式 SHALL 展示可编辑的项目信息（名称、组织、角色、时间、类型）与多条点草稿（`line`、`tags`、`metric`），支持增删点与放弃预览；保存前 MUST 校验项目名称非空、至少一条点且每条 `line` 非空后，经既有 `POST /api/points/{user_id}/projects` 创建一次项目，再经 `POST /api/points/{user_id}` 逐条创建 `status=draft` 的点（不指定 `actor`）。点击保存前或放弃预览 MUST NOT 写入点库或档案。部分保存失败时，已创建项目与已保存行 MUST 锁定保留并刷新点库；重试 SHALL 只补建未保存项，并在创建前按该项目现有点与 `line_key` 对账跳过重复行；部分保存后放弃预览 SHALL 提示已保存点保留且不删除；全部成功后 SHALL 清空预览并提示可在 AI 草稿审阅中确认。

#### Scenario: 预览编辑与取消不写库
- **WHEN** 导入抽取返回一个项目与两条点草稿，用户编辑项目信息、修改一行并删除另一行后点击放弃预览
- **THEN** 不调用创建项目或创建点的写接口，点库不新增记录，档案不发生变化

#### Scenario: 保存生成项目与多条 draft 点
- **WHEN** 用户编辑导入预览后点击保存且所有请求成功
- **THEN** 点库新增一个项目与多条属于该项目的 `draft` 状态点（`source=human`）；预览清空并提示可在 AI 草稿审阅确认；点库刷新后可见这些记录

#### Scenario: 本地校验阻止无效保存
- **WHEN** 项目名称为空、没有点或任一点 `line` 为空时点击保存
- **THEN** 界面显示可读校验错误，且不调用创建项目或创建点接口

#### Scenario: 部分保存失败后重试不重复
- **WHEN** 项目创建成功且第一条点保存成功后第二条保存失败，用户点击重试
- **THEN** 项目字段和已保存行只读，点库刷新显示已保存项目与第一条草稿点；重试不重复创建项目、不重复保存已存在行（含同项目内 `line_key` 相同的行），只补建剩余未保存行

#### Scenario: 部分保存后放弃保留已保存内容
- **WHEN** 已成功保存项目或部分点后，用户放弃当前预览
- **THEN** 界面明确提示已保存的草稿点会保留在点库且不会被删除，仅未保存内容被丢弃

### Requirement: JD 匹配选点与带入
工作区 JD 匹配 SHALL 接受去空白后非空且不超过 10000 字的 JD 与可选场景（不指定、`campus_recruit`、`internship`、`social_recruit`；不指定时不发送 `scenario`），调用 `POST /api/resume-selection/{user_id}`，只读展示 `jd_requirements`、按 `modules` 分组的项目与推荐点（含 `line`、`tags`、`metric`、`reason`、`matched_requirements`）、`uncovered_requirements`、`hints` 与 `warnings`。匹配 MUST NOT 写点库或创建快照。带入选点时 SHALL 重新获取点库，只合并仍存在且状态为 `confirmed`/`locked` 的推荐点到当前选择并打开信息库面板展开项目点库区；被排除项 SHALL 提示。已知 `LOW_POINT_COVERAGE`、`NOTHING_SELECTED` 提示码 SHALL 显示中文说明，未知码原样显示；`warnings` 显示消息内容。

#### Scenario: 展示只读匹配结果
- **WHEN** 用户输入 JD 并选择场景后提交匹配，接口返回要求、分组推荐点、未覆盖要求、提示与警告
- **THEN** 页面展示所有分区及推荐点的 line/tags/metric/理由/对应要求；不调用点库写入接口，不创建快照，点库与快照列表不变

#### Scenario: 不指定场景
- **WHEN** 用户未选择场景提交匹配
- **THEN** 请求只包含 `jd_text` 不包含 `scenario`，页面展示接口返回的默认场景结果

#### Scenario: 带入只保留可选点并合并当前选择
- **WHEN** 匹配结果中的推荐点 A 仍为 `confirmed`、B 为 `draft`、C 已归档或不存在，当前已选中 D，用户点击带入可用推荐点
- **THEN** 前端重新获取点库，只把 A 与 D 的 id 合并进选中集合，不包含 B/C，并打开信息库面板、展开项目点库区（地址栏 `tab=select`）；界面提示被排除数量；不写入点库、不创建快照

#### Scenario: 推荐点均不可带入
- **WHEN** 匹配结果中的推荐点在当前点库中都不可选或已不存在，用户点击带入
- **THEN** 当前选中集合不变，界面显示不可带入提示，不展开面板、不清空已有选择

#### Scenario: 未覆盖要求预填缺口追问
- **WHEN** 用户在某条未覆盖要求上点击补点入口
- **THEN** 切换到缺口追问子区，需求文本预填该要求内容，JD 文本预填本次匹配 JD；不发起写请求

### Requirement: 缺口追问补点
工作区缺口追问 SHALL 要求选择目标项目、填写不超过 200 字的非空需求与可选 JD（不超过 10000 字；为空时 MUST 省略 `jd_text` 或传 `null`，不得发送空字符串），经 `POST /api/gap-fill/{user_id}/questions` 获取 2–3 条追问，再经 `/answer` 提交不超过 2000 字的非空回答与 `history`。多轮回答 SHALL 把之前轮次的 `question`/`answer` 放入 `history`（均非空、`question` 不超过 500 字、`answer` 不超过 2000 字，最多保留最近 6 轮；首轮多条追问拼接超 500 时截取前 500 字）。`need_more` SHALL 展示 `follow_up` 与 `warnings` 且不写库；`proposed` SHALL 展示新写入的 `suggested` 点与 `warnings` 并刷新点库。

#### Scenario: 空 JD 不发送空字符串
- **WHEN** 用户选择项目、填写需求但留空 JD 后获取追问
- **THEN** 请求中不发送 `jd_text` 或发送 `null`，不发送空字符串；接口返回 200，页面展示 2–3 条追问，点库不新增记录

#### Scenario: need_more 展示追问与警告且不写库
- **WHEN** 用户提交回答后接口返回 `status=need_more`、`follow_up` 与 `warnings`
- **THEN** 页面展示下一步追问与警告，不新增点、不刷新点库；点库文件保持不变

#### Scenario: 多轮回答带回历史
- **WHEN** 用户完成首轮回答并在 `need_more` 后继续回答，且历史轮数超过 6 轮
- **THEN** 每次 `/answer` 请求的 `history` 最多包含最近 6 轮，每轮 `question` 不超过 500 字且 `answer` 非空；首轮拼接问题超过 500 字时被截取且请求仍返回 200

#### Scenario: proposed 展示新点并刷新点库
- **WHEN** 回答后接口返回 `status=proposed`、新 `suggested` 点与 `warnings`
- **THEN** 页面展示新点的 line/tags/metric 与警告，调用点库刷新后这些点出现在点库与 AI 草稿审阅中；不重复提交本轮回答

#### Scenario: 本地校验与失败保留状态
- **WHEN** 项目未选、需求为空或回答为空/超长；或接口返回 503/502 失败
- **THEN** 本地校验失败时不发请求并显示可读错误；接口失败时显示固定中文错误提示，保留当前问题、已有历史与回答内容，点库不变化

### Requirement: AI 草稿审阅与确认
工作区 SHALL 列出点库中状态为 `draft` 或 `suggested` 的点并按项目分组展示，允许编辑 `line`（非空且不超过 2000 字）、`tags`（按中英文逗号分隔去重）与 `metric`（不超过 100 字，空转为 `null`）。保存 SHALL 调用 `PATCH /api/points/{user_id}/{point_id}`，只提交相对原始值实际变化的字段并携带 `expected_version`，无变化 MUST NOT 发送 PATCH。确认 SHALL 调用 `POST /api/points/{user_id}/{point_id}/status`（`action=confirm`、`actor=human`、`expected_version`）；存在未保存修改时 SHALL 先保存并用返回的新版本再确认。成功后 SHALL 刷新点库，点变为 `confirmed` 并可在信息库面板的项目卡中勾选；归档、受保护、版本冲突或不存在等拒绝 SHALL 显示错误并刷新点库，不绕过既有状态与来源规则。

#### Scenario: 列出并确认草稿点
- **WHEN** 点库中存在 `draft` 和 `suggested` 点以及 `confirmed`/`locked` 点，用户打开 AI 草稿审阅并直接确认一个草稿点
- **THEN** 审阅列表只包含 `draft` 与 `suggested` 点；确认不发 PATCH，只发状态确认请求并带当前 `expected_version`；成功后刷新点库，该点从审阅列表消失且在信息库面板的项目卡中可勾选

#### Scenario: 编辑脏字段后确认
- **WHEN** 用户修改一个 `suggested` 点的 `line`、`tags` 并清空 `metric` 后点击确认
- **THEN** 先向 PATCH 发送变化的字段（`metric` 显式为 `null`）与 `expected_version`，不发送未变化字段；Web 响应更新 version 与来源后，状态确认使用新 version；编辑 AI 点后来源按既有规则变为 `ai_edited_by_human`，确认后状态为 `confirmed`

#### Scenario: 归档或受保护点被拒绝并显示错误
- **WHEN** 审阅列表加载后该点被另一标签页或接口归档，用户在原页面点击保存或确认
- **THEN** 后端按既有规则返回 409（更新为 `POINT_PROTECTED`，确认为 `INVALID_STATUS_TRANSITION` 或版本冲突为 `VERSION_CONFLICT`）；页面显示错误提示并刷新点库，点保持后端状态不被绕过修改

#### Scenario: 版本冲突与部分成功提示
- **WHEN** 点被并发修改导致保存或确认返回 409 `VERSION_CONFLICT`；或保存成功但确认失败
- **THEN** 版本冲突显示错误并刷新点库获取最新版本；保存成功确认失败时提示修改已保存但尚未确认，并刷新行内版本与状态

### Requirement: AI 错误提示不泄露输入与上游
AI 相关前端操作 SHALL 在本地校验必填与长度上限后再调用接口；服务端返回 503 `LLM_NOT_CONFIGURED` 或 502 `LLM_FAILED` 时 SHALL 显示固定中文提示（按 `reason` 区分超时、服务失败、返回格式错误），其他业务错误 SHALL 显示可读中文说明或 `errorMessage`。界面 MUST NOT 展示上游原文、密钥或 `[object Object]`。

#### Scenario: 本地校验先拦截
- **WHEN** 用户提交空白或超过长度上限的 JD、需求、追问回答或导入原文
- **THEN** 界面显示可读中文校验错误，且不发送对应网络请求

#### Scenario: LLM 失败固定提示
- **WHEN** 抽取、匹配或追问接口返回 503 或 502，上游错误文本包含测试密钥与上游原文
- **THEN** 页面显示固定中文失败提示，页面 DOM 与提示中不出现该密钥、上游原文或 `[object Object]`

#### Scenario: 业务错误可读展示
- **WHEN** 匹配返回 400 `SCENARIO_REQUIRED` 或 `NO_CANDIDATE_POINTS`，或点库返回 409 保护/状态错误
- **THEN** 页面以可读中文或明确错误消息显示在错误区域，不显示原始对象字符串，点库与选择状态不被错误修改

### Requirement: JD 诊断工作台
AI 增强选中后 SHALL 在主窗口首页显示统一输入区（占位文案「粘贴 JD 或继续补充项目经历...」）与快捷按钮（「解析 JD」「补充项目细节」「导入简历」「优化项目描述」），四个子入口不再使用 Tabs 样式，由主窗口的意图判断/手动点选进入对应处理面板；匹配成功后 SHALL 在原有 JD 要求与推荐项目点之前展示诊断概览：场景、已覆盖要求数、未覆盖要求数、推荐点数与覆盖率；SHALL 将 `jd_requirements` 按 `uncovered_requirements` 拆为「已覆盖要求」（绿色）与「未覆盖要求」（红色）分组，未覆盖要求每条保留「用此要求补点」一键跳转缺口追问，推荐项目与点以紧凑建议卡呈现命中要求、理由与标签/量化信息。「带入选点」、提示码中文映射、警告显示与所有既有接口调用、校验、写入行为 MUST NOT 改变。

#### Scenario: 首页展示统一输入与快捷按钮
- **WHEN** AI 可用且用户打开「AI 增强」入口
- **THEN** 显示主窗口首页（对话区、结果与功能区、统一输入框与快捷按钮），不直接平铺四个 Tabs，不显示空的「AI 草稿审阅」空状态；用户从快捷按钮点「解析 JD」或确认输入的 JD 后进入 JD 匹配选点面板

#### Scenario: 匹配后展示诊断概览与三色分组
- **WHEN** 用户进入 JD 匹配选点面板并粘贴 JD 后点击「匹配选点」，后端返回 3 条要求（其中 1 条未覆盖）与 2 个推荐点
- **THEN** 显示「已覆盖 2」「未覆盖 1」「推荐点 2」的概览与覆盖率；要求分为已覆盖（绿色）与未覆盖（红色，带「用此要求补点」）两组；推荐点建议卡显示理由与命中要求

#### Scenario: 既有跳转与接口不变
- **WHEN** 用户点击未覆盖要求的「用此要求补点」，或在信息库摘要条点击「去确认」
- **THEN** 分别进入「缺口追问补点」（预填要求与 JD）与「AI 草稿审阅」（不再经过确认弹窗），请求路径与载荷与既有规格一致

### Requirement: AI 增强单一主窗口与意图路由
AI 增强选中后 SHALL 显示单一主窗口：左侧对话区（欢迎语、历史消息与未识别时的四功能点选按钮）、右侧「结果与功能」区（当前功能与只读摘要、四个功能入口）、底部统一输入框与「发送」按钮及快捷按钮。统一输入框发送时前端 SHALL 用规则判断功能（按完整简历导入 → JD 匹配选点 → 缺口追问补点 → AI 草稿审阅优先级匹配明确信号），命中时 MUST NOT 发起任何网络请求即弹出确认弹窗；无法识别时 MUST NOT 请求后端 LLM，改为展示四功能按钮由用户点选。用户 SHALL 随时可通过快捷按钮或功能列表手动选择功能，不依赖意图判断。确认或点选后 SHALL 切换到对应既有处理面板并保留四个面板各自状态（面板常驻挂载、仅当前面板可见）；有输入的切换 SHALL 把输入预填到目标面板（JD 预填 JD 文本，缺口预填需求且超过 200 字时截断并把全文放入可选 JD，导入预填原文，草稿审阅无需预填）。空输入或超过 10000 字 MUST NOT 发送、不记录消息并显示可读提示。

#### Scenario: 规则命中并确认切换到 JD 匹配选点
- **WHEN** 用户在统一输入框粘贴一段 JD 并发送，输入含「JD」或多项岗位要求特征
- **THEN** 出现确认弹窗，显示「JD 匹配选点」与判断理由；用户确认后切换到 JD 匹配选点面板且 JD 文本框已预填该段文本；不发起额外网络请求

#### Scenario: 确认弹窗改选与取消
- **WHEN** 确认弹窗出现后用户选中其它功能再确认，或点击「取消」
- **THEN** 改选后切换到所选功能并按其规则预填；取消则关闭弹窗，输入框内容保留、当前功能不切换、不记 AI 切换消息

#### Scenario: 四类输入分别识别
- **WHEN** 用户分别输入「帮我补充一段项目经历细节」「我想导入完整简历」或含多个简历段特征的长简历正文、「帮我看下草稿」
- **THEN** 分别弹出「缺口追问补点」「完整简历导入」「AI 草稿审阅」确认弹窗，确认后切换到对应面板并预填

#### Scenario: 规则无法识别时由用户点选
- **WHEN** 用户输入无关口语（如「你好」）并发送
- **THEN** 不发起任何后端请求，对话区出现「没能确定…请直接点选」消息与四个功能按钮；用户点选后面板切换到所选功能并带入原输入

#### Scenario: 手动快捷按钮与功能列表
- **WHEN** 用户不输入内容直接点击快捷按钮「解析 JD」「补充项目细节」「导入简历」「优化项目描述」或右侧功能列表
- **THEN** 直接进入对应处理面板；若输入框有内容则带入预填

#### Scenario: 四个面板状态保留且仅当前可见
- **WHEN** 用户在 JD 匹配选点粘贴文本并看到结果后，通过确认切换到缺口追问补点，再切回 JD 匹配选点
- **THEN** 任意时刻只有一个处理面板可见（其余面板处于隐藏但已挂载）；切回后原 JD 文本与匹配结果仍在

#### Scenario: 空输入与超长输入本地拦截
- **WHEN** 用户点击发送时输入为空或超过 10000 字
- **THEN** 输入下方显示可读中文提示，不记消息、不发起请求、不弹出确认弹窗

### Requirement: 意图确认与切换冲突
确认弹窗 SHALL 展示判断出的功能名、判断理由、四个功能单选（默认选中判断结果）与「取消」「确认并切换」按钮，改选后可切换到所选功能。当前处理功能已有未完成输入、进行中请求或结果时，切换到另一功能且需要带入新输入 SHALL 先在确认弹窗前弹出冲突弹窗，说明将覆盖当前功能内容并提供「保留当前」「覆盖并切换」；选择「保留当前」MUST NOT 切换功能、MUST NOT 改动当前面板与输入框内容；选择「覆盖并切换」时若离开完整简历导入 SHALL 清空导入面板未处理的原文，再切换到目标功能并按规则预填。同一功能内再次预填不触发冲突弹窗。外部跳转（信息库「去确认」、JD 诊断「用此要求补点」）SHALL 直接进入对应面板，不经意图确认弹窗且不弹出冲突弹窗。

#### Scenario: 冲突弹窗保留当前
- **WHEN** 用户在 JD 匹配选点已有匹配结果或文本时，输入新的缺口描述并确认切换
- **THEN** 出现冲突弹窗；点「保留当前」后仍停留在 JD 匹配选点，原文本与结果不变，输入框内容保留

#### Scenario: 冲突弹窗覆盖并切换
- **WHEN** 冲突弹窗出现后用户点「覆盖并切换」
- **THEN** 切换到目标功能并按规则预填新输入；离开完整简历导入时导入原文被清空并记一条系统消息

#### Scenario: 同一功能再次预填不弹冲突
- **WHEN** 当前已是 JD 匹配选点且有文本，用户再次通过统一输入确认进入 JD 匹配选点
- **THEN** 不弹冲突弹窗，直接以新输入覆盖 JD 文本并清空旧匹配结果

#### Scenario: 外部跳转不经确认
- **WHEN** 用户在信息库摘要条点击「去确认」，或在 JD 诊断点击未覆盖要求的「用此要求补点」
- **THEN** 直接显示「AI 草稿审阅」或「缺口追问补点（已预填要求与 JD）」面板，不出现意图确认弹窗与冲突弹窗

### Requirement: AI 对话记录持久化
AI 增强主窗口 SHALL 把对话消息（用户输入摘要与 AI 的切换/系统/结果消息）持久化到浏览器 `localStorage`，键为 `fluxcv_ai_conversation:<userId>`，值为 `{version:1, messages:[{id, role, section, kind, text, createdAt}]}`；MUST NOT 写入服务端。刷新页面或重新打开工作区 SHALL 恢复当前 userId 的记录，不同 userId 的记录互不影响。消息上限 SHALL 为最近 50 条（超出丢最旧），单条正文 SHALL 不超过 2000 字；会话区用户消息 SHALL 以单行 80 字摘要展示。主窗口 SHALL 提供「清空对话」，点击后清除当前用户记录与界面消息。存储不可用、配额满、坏 JSON 或结构不合法时 MUST NOT 抛错或阻塞界面，SHALL 降级为空记录或内存态；不存储的其他 localStorage 键 MUST NOT 被改动。

#### Scenario: 刷新后恢复对话记录
- **WHEN** 用户在统一输入框发送一段 JD 并确认切换到 JD 匹配选点后刷新页面（同一 userId）
- **THEN** 对话区恢复该条用户输入摘要与「已切换到 JD 匹配选点」消息，`localStorage` 中存在 `fluxcv_ai_conversation:<userId>` 键且未向任何后端接口发送记录

#### Scenario: 按 userId 隔离
- **WHEN** 同一浏览器先后以 userId A 与 userId B 打开工作区并各自发送消息
- **THEN** 两个用户各自只看到自己键 `fluxcv_ai_conversation:A` / `fluxcv_ai_conversation:B` 下的消息

#### Scenario: 清空对话
- **WHEN** 用户点击「清空对话」
- **THEN** 界面消息清空且该用户的 `localStorage` 键被删除，刷新后不回退显示旧消息

#### Scenario: 坏数据与超限容错
- **WHEN** `localStorage` 中该键是坏 JSON、结构不合法的对象，或消息超过 50 条/单条超过 2000 字
- **THEN** 页面正常打开不报错，非法项被丢弃、超限时只保留最近 50 条并截断正文
