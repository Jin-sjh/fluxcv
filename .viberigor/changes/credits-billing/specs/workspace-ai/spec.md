# Spec Delta

## ADDED Requirements

### Requirement: 工作区积分余额展示与刷新
工作区顶部会话操作附近 SHALL 展示当前登录用户的积分状态：普通账号显示 `N 积分`（负值显示真实负数，如 `-2 积分`），演示账号显示「免扣」徽标且不显示数字；数据来自会话面 `GET /api/credits/balance`。组件 SHALL 在挂载、窗口重新聚焦、标签页重新可见、手动点击刷新按钮（`aria-label="刷新积分"`）、可计费 AI 调用成功或收到 402 `INSUFFICIENT_CREDITS`、后台建议任务到达终态后重新读取余额，不轮询；加载中显示轻量占位且禁用刷新按钮并显示加载态；读取失败时保留上一次成功值（若有）并显示可重试的内联提示，MUST NOT 阻断编辑或弹出对话框；过期响应 MUST 按递增序号丢弃；窄屏（390px）MUST NOT 横向溢出。

#### Scenario: 普通账号显示积分数量
- **WHEN** 已登录普通账号打开工作区且余额接口返回 `{"balance": 100, "exempt": false}`
- **THEN** 工作区顶部显示 `100 积分`；余额为负时显示如 `-2 积分` 的真实负数

#### Scenario: 演示账号显示免扣标识
- **WHEN** 已登录演示账号打开工作区且余额接口返回 `{"balance": null, "exempt": true}`
- **THEN** 工作区顶部显示「免扣」徽标且不显示数字余额

#### Scenario: 已登录工作区的余额在调用后刷新
- **WHEN** 用户成功执行一次可计费 AI 操作、收到 402，或后台建议任务到达 `succeeded`/`failed`
- **THEN** 前端重新请求余额接口并更新展示，无需手动刷新页面

#### Scenario: 手动刷新与聚焦刷新
- **WHEN** 用户点击刷新按钮，或切换页面后窗口重新获得焦点/标签页重新可见
- **THEN** 前端重新读取余额；加载中按钮禁用并显示加载态

#### Scenario: 读取失败保留旧值并可重试
- **WHEN** 余额接口失败或网络错误
- **THEN** 保留上一次成功余额（如有），显示轻量内联「积分读取失败」与「重试」按钮，不阻断编辑、不跳转登录页、不弹出管理令牌输入框

#### Scenario: 窄屏不横向溢出
- **WHEN** 在 390px 宽度下打开工作区并显示积分余额与刷新按钮
- **THEN** 头部可换行或紧凑布局，页面不出现横向溢出

## MODIFIED Requirements

### Requirement: 导入抽取接口契约
`POST /api/experience/structure` SHALL 是 `/api/experience` 路由组下唯一的端点；动态 `POST /api/experience/{user_id}` 等旧 CRUD 路由已移除（带会话请求返回 404，见 `legacy-cleanup`），静态抽取路由不再需要防动态路由抢占的注册顺序防御。该接口对应 `resume-import` 的「单条经历导入」模式，不再是唯一导入入口。接口 MUST 需要有效登录会话，按当前会话用户以 `experience_structuring` 用途计费，请求体 MUST NOT 接收客户端 `user_id`。请求 MUST 为 JSON `{raw_input}`（禁止多余字段；去首尾空白后非空且不超过 10000 字），响应 SHALL 返回 `{project:{name,organization,role,time,type}, points:[{line,tags,metric?}]}`。LLM 输出经网关 `experience_structuring` 宽松承接并清洗：项目名为空按无效输出；非法类型回退 `other`；坏点、空行、重复行丢弃，`line` 非空且不超过 2000 字，`tags` 单个不超过 20 字且最多 5 个，`metric` 空串或超过 100 字变为 `null`，`points` 最多保留 10 条；清洗后无有效点按无效输出。普通账号余额小于 1 时 MUST 返回 402 `INSUFFICIENT_CREDITS` 且不调用上游、不清洗输出；抽取接口 MUST NOT 写入点库或档案（用量与积分计费记录按 `llm-management` 与 `credits-billing` 除外）。

#### Scenario: JSON 请求返回项目与多条点草稿
- **WHEN** 受登录会话保护调用 `POST /api/experience/structure`，请求体为 `{"raw_input":"一段经历原文"}`，普通账号余额足够，LLM 返回合法项目信息与多条 `line/tags/metric`
- **THEN** 返回 200 和项目信息（名称、组织、角色、时间、类型为合法六种之一）及多条点草稿（每条含 `line`、`tags` 与可选 `metric`）；点库与档案不新增记录；按会话用户扣费并写一条 `usage` 流水

#### Scenario: 静态路由唯一命中
- **WHEN** 调用 `POST /api/experience/structure` 并提交合法 JSON 请求体
- **THEN** 请求命中抽取接口并返回 200（未登录返回 401），不返回 404，也不会命中任何按 `user_id` 的动态路由

#### Scenario: 请求校验失败不调用模型
- **WHEN** 请求体为空、`raw_input` 为空白或超过 10000 字、含多余字段（包括客户端 `user_id`）或 JSON 畸形
- **THEN** 返回 422，且不调用 LLM、不写入点库或档案

#### Scenario: 输出清洗
- **WHEN** LLM 返回混合类型字段、非法项目类型、空行、重复行、超长标签或超长 `metric`
- **THEN** 返回清洗后的项目信息与有效点：类型回退 `other`，坏项被丢弃，`tags` 去空白去重并受限，`metric` 空串或超长变为 `null`；清洗后没有可用点时返回 502 `LLM_FAILED` 且 `details.reason` 为 `invalid_output`

#### Scenario: 抽取接口错误分类与不泄露
- **WHEN** 抽取时未配置 Key，或上游失败、超时、返回无效输出，且上游错误文本含有密钥
- **THEN** 未配置 Key 返回 503 `LLM_NOT_CONFIGURED`；超时、上游错误、输出无效返回 502 `LLM_FAILED` 且 `details` 只含对应的 `reason`；响应与错误详情不包含密钥或上游原文，日志经脱敏不包含密钥（非密钥上游文本按网关既有规则写入日志）

#### Scenario: 经历整理余额不足返回 402
- **GIVEN** 普通账号余额小于 1，且尚未开立钱包时按 `credits-billing` 开立后余额仍不足
- **WHEN** 调用 `POST /api/experience/structure` 并提交合法 `raw_input`
- **THEN** 返回 402 `INSUFFICIENT_CREDITS`，`details` 含当前余额与 `required: 1`，不发起上游请求，不写用量事件或 `usage` 积分流水，点库与档案不变

### Requirement: AI 错误提示不泄露输入与上游
AI 相关前端操作 SHALL 在本地校验必填与长度上限后再调用接口；服务端返回 503 `LLM_NOT_CONFIGURED` 或 502 `LLM_FAILED` 时 SHALL 显示固定中文提示（按 `reason` 区分超时、服务失败、返回格式错误）；返回 402 `INSUFFICIENT_CREDITS` 或后台建议任务失败原因 `insufficient_credits` 时 SHALL 显示固定中文提示「积分不足，请联系管理员调整后再试」；其他业务错误 SHALL 显示可读中文说明或 `errorMessage`。遇到 402 或 `insufficient_credits` 时 MUST 保留当前输入、已有历史与结果内容，MUST NOT 跳转登录页、清除会话、打开管理令牌输入框或使界面崩溃。界面 MUST NOT 展示上游原文、密钥或 `[object Object]`。

#### Scenario: 本地校验先拦截
- **WHEN** 用户提交空白或超过长度上限的 JD、需求、追问回答或导入原文
- **THEN** 界面显示可读中文校验错误，且不发送对应网络请求

#### Scenario: LLM 失败固定提示
- **WHEN** 抽取、匹配或追问接口返回 503 或 502，上游错误文本包含测试密钥与上游原文
- **THEN** 页面显示固定中文失败提示，页面 DOM 与提示中不出现该密钥、上游原文或 `[object Object]`

#### Scenario: 业务错误可读展示
- **WHEN** 匹配返回 400 `SCENARIO_REQUIRED` 或 `NO_CANDIDATE_POINTS`，或点库返回 409 保护/状态错误
- **THEN** 页面以可读中文或明确错误消息显示在错误区域，不显示原始对象字符串，点库与选择状态不被错误修改

#### Scenario: 积分不足统一提示且保留状态
- **WHEN** 选点、缺口追问/回答、经历整理或导入抽取接口返回 402 `INSUFFICIENT_CREDITS`
- **THEN** 对应 AI 面板显示「积分不足，请联系管理员调整后再试」，保留已输入的 JD、需求、回答或原文与已有结果，不跳转登录页、不清除会话、不打开管理令牌输入框

### Requirement: 缺口追问补点
工作区缺口追问 SHALL 要求选择目标项目、填写不超过 200 字的非空需求与可选 JD（不超过 10000 字；为空时 MUST 省略 `jd_text` 或传 `null`，不得发送空字符串），经 `POST /api/gap-fill/{user_id}/questions` 获取 2–3 条追问，再经 `/answer` 提交不超过 2000 字的非空回答与 `history`。多轮回答 SHALL 把之前轮次的 `question`/`answer` 放入 `history`（均非空、`question` 不超过 500 字、`answer` 不超过 2000 字，最多保留最近 6 轮；首轮多条追问拼接超 500 时截取前 500 字）。`need_more` SHALL 展示 `follow_up` 与 `warnings` 且不写库；`proposed` SHALL 展示新写入的 `suggested` 点与 `warnings` 并刷新点库。接口返回 402 `INSUFFICIENT_CREDITS` 时 SHALL 显示统一积分不足提示并保留当前状态。

#### Scenario: 空 JD 不发送空字符串
- **WHEN** 用户选择项目、填写需求但留空 JD 后获取追问
- **THEN** 请求中不发送 `jd_text` 或发送 `null`，不发送空字符串；接口返回 200，页面展示 2–3 条追问，点库不新增记录

#### Scenario: need_more 展示追问与警告且不写库
- **WHEN** 用户提交回答后接口返回 `status=need_more`、`follow_up` 与 `warnings`
- **THEN** 页面展示下一步追问与警告，不新增点、不刷新点库；点库数据保持不变

#### Scenario: 多轮回答带回历史
- **WHEN** 用户完成首轮回答并在 `need_more` 后继续回答，且历史轮数超过 6 轮
- **THEN** 每次 `/answer` 请求的 `history` 最多包含最近 6 轮，每轮 `question` 不超过 500 字且 `answer` 非空；首轮拼接问题超过 500 字时被截取且请求仍返回 200

#### Scenario: proposed 展示新点并刷新点库
- **WHEN** 回答后接口返回 `status=proposed`、新 `suggested` 点与 `warnings`
- **THEN** 页面展示新点的 line/tags/metric 与警告，调用点库刷新后这些点出现在点库与 AI 草稿审阅中；不重复提交本轮回答

#### Scenario: 本地校验与失败保留状态
- **WHEN** 项目未选、需求为空或回答为空/超长；或接口返回 503/502/402 失败
- **THEN** 本地校验失败时不发请求并显示可读错误；接口失败时显示固定中文错误提示（402 为积分不足提示），保留当前问题、已有历史与回答内容，点库不变化，不跳转登录页
