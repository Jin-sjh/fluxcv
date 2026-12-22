# legacy-cleanup Specification

## Purpose
系统只保留核心工作区及其依赖的后端能力，不再提供被取代的旧页面、旧后端接口、旧 LLM 用途与死链；根入口继续可用并只导向工作区与模型配置。

## Requirements

### Requirement: 旧后端接口与旧模块已移除
后端 MUST NOT 再注册或提供任何被核心工作区取代的旧流程接口（旧对话、JD 分析与匹配、简历生成与评估、优化会话及旧缺口接口），以及旧经历迁移与旧经历 CRUD 接口（`POST /api/points/{user_id}/migrate`、`GET/POST /api/experience/{user_id}`、`DELETE /api/experience/{user_id}/{experience_id}`）。携带有效登录会话请求这些已删除路径 SHALL 返回 404（未知 `/api` 路径按 `api-access-control` 的业务会话门处理；其中 `POST /api/points/{user_id}/migrate` 的路径被保留的点详情路由 `/api/points/{user_id}/{point_id}` 吸收，SHALL 返回 405，同为该端点不再可用）；不带会话的请求按业务会话门返回 401；管理令牌对业务路径没有效力，不能换取 404。后端 MUST NOT 再导入或提供 `app.modules.resume_gen`、`app.services.cache_service` 与 `app.modules.point_library.migration`；也 MUST NOT 再提供 `ExperienceService` 的旧经历读写方法或 `TaggingService`。

#### Scenario: 旧接口返回 404
- **WHEN** 携带有效登录会话以原方法请求 `/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/experiences`、`/api/match/skills`、`/api/match/comprehensive`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*`（含旧 `/optimization/session/*`）、`/api/gap/identify`、`/api/gap/questions`、`/api/gap/fill`、`/api/experience/{user_id}`（GET 与 POST）、`/api/experience/{user_id}/{experience_id}`（DELETE）
- **THEN** 均返回 404，且路由表中不存在这些路径

#### Scenario: 迁移端点不可用
- **WHEN** 携带有效登录会话以 POST 请求 `/api/points/{user_id}/migrate`
- **THEN** 返回 405（路径被点详情路由吸收），且路由表中不存在该路径

#### Scenario: 旧模块不再加载
- **WHEN** 启动应用并检查 `app.modules.resume_gen`、`app.services.cache_service` 与 `app.modules.point_library.migration`
- **THEN** 这些模块均不可导入，应用正常启动并提供保留接口（含 `POST /api/experience/structure`）

### Requirement: LLM 用途表移除旧用途
LLM 用途表 MUST NOT 再包含已退役用途 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization`，调用这些用途 MUST 被网关按未知用途拒绝且不发起模型请求；保留用途 `resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`connection_test` 的模型、超时、尝试次数、温度与环境变量覆盖 SHALL 保持不变。

#### Scenario: 退役用途被拒绝
- **WHEN** 分别以任一退役用途名调用网关的 `structured`、`text` 或 `text_sync`
- **THEN** 抛出未知用途错误，不调用模型客户端，也不写入用量记录

#### Scenario: 用途表只保留在用用途
- **WHEN** 加载 LLM 用途表
- **THEN** 仅包含 `resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`connection_test` 五个用途，且默认值与环境变量覆盖行为与清理前一致

### Requirement: 前端旧页面与旧入口移除
前端 MUST NOT 再生成或提供 `/chat`、`/onboarding`、`/resume`、`/warehouse` 页面；首页 `/` SHALL 保留并显示模型配置入口，原指向旧流程的链接 SHALL 指向 `/workspace`；保留页面 MUST NOT 包含指向 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 的链接；工作区“返回首页” SHALL 指向 `/`；访问旧页面 URL SHALL 返回 404。

#### Scenario: 旧页面 URL 返回 404
- **WHEN** 在本地浏览器访问 `/chat`、`/onboarding`、`/resume`、`/warehouse`
- **THEN** 均显示 404

#### Scenario: 首页保留并指向工作区
- **WHEN** 打开 `/`
- **THEN** 页面正常显示且可打开模型配置弹窗，原旧流程入口链接均指向 `/workspace`，页面无指向旧页面或 `/jd-input` 的链接，点击入口可进入 `/workspace`

#### Scenario: 工作区可返回首页
- **WHEN** 在 `/workspace` 点击“返回首页”
- **THEN** 回到 `/`

### Requirement: 前端旧调用与死代码移除
前端源码 MUST NOT 再包含旧页面目录、仅旧页面使用的组件（含带 `/jd-input` 死链的 `step-indicator`）以及指向已删除接口或旧档案接口的 `apiClient` 方法；精简后的类型与本地存储 SHALL 支持首页、模型配置与工作区现有功能，前端类型检查、Lint 与静态构建 SHALL 通过且不生成旧页面路由。

#### Scenario: 前端检查通过且无旧路由
- **WHEN** 执行前端类型检查、Lint 与静态构建
- **THEN** 类型检查与 Lint 退出码 0、无错误且不新增警告，构建成功且不生成旧页面路由

#### Scenario: 保留功能仍可用
- **WHEN** 在未配置密钥与已配置密钥两种情况下使用首页、模型配置与工作区核心及 AI 流程
- **THEN** 页面行为与清理前一致，无控制台报错与失败请求
