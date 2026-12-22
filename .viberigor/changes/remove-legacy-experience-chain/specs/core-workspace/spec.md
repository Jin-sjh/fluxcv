# Spec Delta

## REMOVED Requirements

### Requirement: 旧档案迁移由用户触发
工作区 SHALL 提供“迁移旧档案”操作，由用户主动触发，调用 `POST /api/points/{user_id}/migrate`。应用启动或打开工作区时 MUST NOT 自动迁移。

（该需求整体移除：录入面板不再提供迁移卡片；已删端点的 404 约束见 `legacy-cleanup`。）
