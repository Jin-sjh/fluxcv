# Spec Delta

## MODIFIED Requirements

### Requirement: 现有点的标签迁移
系统 SHALL 提供迁移，把用户现有点的标签按归一规则整理。迁移分两步：
- `POST /api/tags/{user_id}/migration/preview` 只计算计划，返回每个标签的归一结果（映射到标准标签、进入待归位、已是标准标签）、受影响的点数，以及计划指纹。预览 MUST NOT 写入任何数据库记录。
- `POST /api/tags/{user_id}/migration/confirm` 请求体包含计划指纹。服务端 MUST 重新计算指纹，与请求不一致时返回 409 `STALE_PLAN`，不写入。一致时，系统 SHALL 先把当前点库数据备份为 `point_library_backups` 表中的一行（内容为迁移前点库文档、名称包含编码后的用户前缀），数据库备份写入失败时返回 500 `BACKUP_FAILED` 并中止迁移；然后按计划写入点库：被映射的点版本号加 1，历史操作为 `tag_migration`，历史保留迁移前的标签；待归位部分写入待归位清单。已是标准标签的点 MUST NOT 产生写入。

#### Scenario: 预览不写入
- **WHEN** 对用户调用预览
- **THEN** 返回计划，`point_libraries` 行与 `point_library_backups` 行均与调用前完全相等

#### Scenario: 计划过期
- **WHEN** 预览后用户又新增了一个点，然后确认旧指纹
- **THEN** 返回 409 `STALE_PLAN`，点库数据与备份表不变

#### Scenario: 确认迁移
- **WHEN** 用指纹一致的计划确认迁移
- **THEN** `point_library_backups` 中存在该用户的一行备份且内容为迁移前点库；被映射的点标签已归一，版本号加 1，历史中保留迁移前的标签；未知标签进入待归位

#### Scenario: 备份失败
- **WHEN** 数据库写入点库备份行失败（如注入数据库错误）
- **THEN** 返回 500 `BACKUP_FAILED`，迁移中止，`point_libraries` 行不变且没有新增备份行

#### Scenario: 没有需要迁移的点
- **WHEN** 所有标签都已是标准标签
- **THEN** 计划的映射和待归位都为空，确认后没有任何点产生写入
