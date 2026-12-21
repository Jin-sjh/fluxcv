# Spec Delta

## MODIFIED Requirements

### Requirement: 旧后端接口与旧模块已移除
后端 MUST NOT 再注册或提供任何被核心工作区取代的旧流程接口（旧对话、JD 分析与匹配、简历生成与评估、优化会话及旧缺口接口）。携带有效登录会话请求这些已删除路径 SHALL 返回 404（未知 `/api` 路径按 `api-access-control` 的业务会话门处理）；不带会话的请求按业务会话门返回 401；管理令牌对业务路径没有效力，不能换取 404。后端 MUST NOT 再导入或提供 `app.modules.resume_gen` 与 `app.services.cache_service`。

#### Scenario: 旧接口返回 404
- **WHEN** 携带有效登录会话以原方法请求 `/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/experiences`、`/api/match/skills`、`/api/match/comprehensive`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*`（含旧 `/optimization/session/*`）、`/api/gap/identify`、`/api/gap/questions`、`/api/gap/fill`
- **THEN** 均返回 404，且路由表中不存在这些路径

#### Scenario: 旧模块不再加载
- **WHEN** 启动应用并检查 `app.modules.resume_gen` 与 `app.services.cache_service`
- **THEN** 两个模块均不可导入，应用正常启动并提供保留接口
