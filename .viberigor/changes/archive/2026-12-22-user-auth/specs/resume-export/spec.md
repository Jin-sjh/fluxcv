# Spec Delta

## MODIFIED Requirements

### Requirement: 导出接口
`GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text` 需要有效登录会话（见 `api-access-control`），路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`，只处理会话身份自己的数据。SHALL 返回 200 和 `{"resume_id", "format", "content"}`，`content` 是按所选格式由该简历快照生成的文本。`format` 必填，只能是 `markup` 或 `text`，缺少或取值不对时返回 422。任何状态（草稿、已投递、已淘汰）的简历都可以导出。简历不存在返回 404 `RESUME_NOT_FOUND`。接口不调用 LLM，不需要 API Key。

#### Scenario: 导出协议文本
- **WHEN** 对一份已保存的简历请求 `format=markup`
- **THEN** 返回 200，`format` 为 `markup`，`resume_id` 为该简历的 id，`content` 是非空文本

#### Scenario: 已投递和已淘汰也能导出
- **WHEN** 简历状态是 `submitted` 或 `archived`
- **THEN** 同样返回 200 和文本

#### Scenario: 格式不对
- **WHEN** 没有 `format`，或 `format=pdf`
- **THEN** 返回 422

#### Scenario: 简历不存在和身份不一致
- **WHEN** 简历 id 不存在，或路径 `user_id` 与会话身份不一致
- **THEN** 分别返回 404 `RESUME_NOT_FOUND` 和 403 `ACCESS_DENIED`
