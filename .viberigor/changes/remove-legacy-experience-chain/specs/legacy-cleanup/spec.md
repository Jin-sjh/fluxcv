# Spec Delta

## MODIFIED Requirements

### Requirement: 旧后端接口与旧模块已移除
后端 MUST NOT 再注册或提供任何被核心工作区取代的旧流程接口（旧对话、JD 分析与匹配、简历生成与评估、优化会话及旧缺口接口），以及旧经历迁移与旧经历 CRUD 接口（`POST /api/points/{user_id}/migrate`、`GET/POST /api/experience/{user_id}`、`DELETE /api/experience/{user_id}/{experience_id}`）。携带有效登录会话请求这些已删除路径 SHALL 返回 404（未知 `/api` 路径按 `api-access-control` 的业务会话门处理；其中 `POST /api/points/{user_id}/migrate` 的路径被保留的点详情路由 `/api/points/{user_id}/{point_id}` 吸收，SHALL 返回 405，同为该端点不再可用）；不带会话的请求按业务会话门返回 401；管理令牌对业务路径没有效力，不能换取 404。后端 MUST NOT 再导入或提供 `app.modules.resume_gen`、`app.services.cache_service` 与 `app.modules.point_library.migration`；也 MUST NOT 再提供 `ExperienceService` 的旧经历读写方法或 `TaggingService`。

（本次修改：把旧经历迁移端点与旧经历 CRUD 端点纳入「已删除路径」清单；`POST /api/experience/structure` 保留，不在此列。实现期修正：migrate 的 POST 因路径吸收返回 405 而非 404。）

#### Scenario: 旧接口返回 404
- **WHEN** 携带有效登录会话以原方法请求 `/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/experiences`、`/api/match/skills`、`/api/match/comprehensive`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*`（含旧 `/optimization/session/*`）、`/api/gap/identify`、`/api/gap/questions`、`/api/gap/fill`、`/api/experience/{user_id}`（GET 与 POST）、`/api/experience/{user_id}/{experience_id}`（DELETE）
- **THEN** 均返回 404，且路由表中不存在这些路径

#### Scenario: 迁移端点不可用
- **WHEN** 携带有效登录会话以 POST 请求 `/api/points/{user_id}/migrate`
- **THEN** 返回 405（路径被点详情路由吸收），且路由表中不存在该路径

#### Scenario: 旧模块不再加载
- **WHEN** 启动应用并检查 `app.modules.resume_gen`、`app.services.cache_service` 与 `app.modules.point_library.migration`
- **THEN** 这些模块均不可导入，应用正常启动并提供保留接口（含 `POST /api/experience/structure`）
