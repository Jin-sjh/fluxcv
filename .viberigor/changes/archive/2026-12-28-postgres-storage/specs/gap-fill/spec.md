# Spec Delta

## MODIFIED Requirements

### Requirement: 追问接口
`POST /api/gap-fill/{user_id}/questions` SHALL 接收 `{requirement, project_id, jd_text?}`，调用 LLM 生成追问，返回 200 和 `{"requirement", "project_id", "questions"}`。`questions` 为 2 到 3 个文字，每个非空、不超过 200 字、互不相同；LLM 给出多于 3 个时取前 3 个，合格的不足 2 个时返回 502 `LLM_FAILED`（`details.reason` 为 `invalid_output`）。接口除 LLM 用量记录外只读，MUST NOT 写入档案、点库、简历快照或点库备份。

#### Scenario: 正常追问
- **WHEN** 请求带一条要求和一个已存在的项目，LLM 返回 3 个追问
- **THEN** 返回 200，`questions` 是这 3 个，`requirement` 和 `project_id` 与请求一致，点库数据不变

#### Scenario: 追问多于 3 个
- **WHEN** LLM 返回 5 个追问
- **THEN** 只返回前 3 个

#### Scenario: 追问里有空的、重复的、不是文字的
- **WHEN** LLM 返回的追问里有空白项、与前面相同的项、不是文字的项
- **THEN** 这些项被丢掉，剩下的合格追问不足 2 个时返回 502 `LLM_FAILED`，`details.reason` 为 `invalid_output`

#### Scenario: 没有 JD 原文
- **WHEN** 请求没有 `jd_text`
- **THEN** 同样可以追问

### Requirement: 回答接口
`POST /api/gap-fill/{user_id}/answer` SHALL 接收 `{requirement, project_id, jd_text?, answer, history}`，`history` 是之前几轮的 `{question, answer}`，可为空。LLM 判断信息够时，返回 200 和 `{"status": "proposed", "points", "warnings"}`，`points` 是刚存进点库的 1 到 3 条点（`status` 为 `suggested`、`source` 为 `ai`、属于请求里的项目）；信息不够时返回 200 和 `{"status": "need_more", "follow_up", "warnings"}`，`follow_up` 为非空文字、不超过 300 字，且 MUST NOT 写入档案、点库、简历快照或点库备份（LLM 用量记录除外）。

#### Scenario: 信息够，存成建议点
- **WHEN** LLM 判断信息够，并给出 2 条草稿，数字都出自用户的回答
- **THEN** 返回 `proposed`，`points` 有 2 条，状态为 `suggested`、来源为 `ai`，点库里能读到它们和各自的一条 `create` 版本历史

#### Scenario: 信息不够
- **WHEN** LLM 判断信息不够并给出追问
- **THEN** 返回 `need_more` 和该追问，点库数据不变

#### Scenario: 不够却没有追问
- **WHEN** LLM 判断信息不够，但 `follow_up` 缺失或为空白
- **THEN** 返回 502 `LLM_FAILED`（`invalid_output`），点库数据不变

#### Scenario: 草稿多于 3 条
- **WHEN** LLM 给出 5 条合格草稿
- **THEN** 只存前 3 条，`warnings` 里说明多出的被丢弃

#### Scenario: 草稿全部不合格
- **WHEN** LLM 判断信息够，但所有草稿都被校验丢弃
- **THEN** 返回 `need_more`，`follow_up` 是后端固定的追问文字，不存任何东西，`warnings` 写明每条被丢弃的原因

#### Scenario: 多轮
- **WHEN** 请求带 `history`，里面有之前的追问和回答
- **THEN** 提示词里包含这些历史，数字核对时也使用历史里的回答

### Requirement: 写入点库
`answer` 接口存草稿时 SHALL 一次读取、一次写入点库记录：校验通过的草稿全部存下或一条也不存；任何点库错误发生在保存之前，不会写出一半。与该项目已有点（任何状态，含已归档）重复（折叠空白、忽略大小写后相同）的草稿在写入时跳过，并在 `warnings` 里写 `DUPLICATE_LINE`；全部被跳过时按信息不够处理。没有草稿要存时不写数据库。写入只新增点和它们的版本历史，不修改、不确认、不归档、不删除任何已有的点，不改项目，不碰档案和简历快照数据。

#### Scenario: 已有点不变
- **WHEN** 存入 2 条新草稿
- **THEN** 点库文档里原有的每个点和它的版本历史，读成 JSON 后与之前完全相等，只多了 2 个新点和它们的历史

#### Scenario: 与已有点重复
- **WHEN** 草稿与该项目里一个已归档的点相同
- **THEN** 该草稿不存，`warnings` 有 `DUPLICATE_LINE`

#### Scenario: 项目在 LLM 调用期间被删除
- **WHEN** 请求通过了项目检查，但写入时项目已不存在
- **THEN** 返回 404 `PROJECT_NOT_FOUND`，点库数据不变

#### Scenario: 不写别处
- **WHEN** 任一接口执行完
- **THEN** 该用户的 `user_profiles` 与 `resume_snapshots` 行没有被创建或改动

### Requirement: LLM 失败
LLM 调用失败时 SHALL 不写点库：未配置可用 LLM（所选 provider 需要密钥但未配置）返回 503 `LLM_NOT_CONFIGURED`，本地免 Key provider 配置后正常调用不因没有 `FLUXCV_API_KEY` 返回 503；超时、上游错误和输出格式不对返回 502 `LLM_FAILED`，`details` 只含失败类别，不回显上游的原始错误文字。

#### Scenario: 没配 Key
- **WHEN** 当前 provider 需要密钥且没有配置 API Key 时调用任一接口
- **THEN** 返回 503 `LLM_NOT_CONFIGURED`，点库数据不变

#### Scenario: 本地模型免密钥可调用
- **WHEN** 当前 provider 为本地免密钥服务（如 `ollama`）且没有配置 API Key 时调用任一接口
- **THEN** 正常调用 LLM，不因没有 `FLUXCV_API_KEY` 返回 503 `LLM_NOT_CONFIGURED`

#### Scenario: 上游失败
- **WHEN** LLM 调用超时或出错
- **THEN** 返回 502 `LLM_FAILED`，点库数据不变，响应里没有上游的原始错误文字
