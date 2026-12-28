# Spec Delta

## MODIFIED Requirements

### Requirement: 缺口追问补点
工作区缺口追问 SHALL 要求选择目标项目、填写不超过 200 字的非空需求与可选 JD（不超过 10000 字；为空时 MUST 省略 `jd_text` 或传 `null`，不得发送空字符串），经 `POST /api/gap-fill/{user_id}/questions` 获取 2–3 条追问，再经 `/answer` 提交不超过 2000 字的非空回答与 `history`。多轮回答 SHALL 把之前轮次的 `question`/`answer` 放入 `history`（均非空、`question` 不超过 500 字、`answer` 不超过 2000 字，最多保留最近 6 轮；首轮多条追问拼接超 500 时截取前 500 字）。`need_more` SHALL 展示 `follow_up` 与 `warnings` 且不写库；`proposed` SHALL 展示新写入的 `suggested` 点与 `warnings` 并刷新点库。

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
- **WHEN** 项目未选、需求为空或回答为空/超长；或接口返回 503/502 失败
- **THEN** 本地校验失败时不发请求并显示可读错误；接口失败时显示固定中文错误提示，保留当前问题、已有历史与回答内容，点库不变化
