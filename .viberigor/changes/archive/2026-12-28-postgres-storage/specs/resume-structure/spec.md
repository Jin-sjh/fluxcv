# Spec Delta

## MODIFIED Requirements

### Requirement: 点库为空时提示
用户在点库里一个项目都没有（包括没有 `point_libraries` 行）时，响应的 `hints` SHALL 包含 `POINT_LIBRARY_EMPTY`；有至少一个项目时不包含，即使这些项目都没有可展示的点。

#### Scenario: 点库为空
- **WHEN** 用户的点库里一个项目都没有（包括没有 `point_libraries` 行），请求简历结构
- **THEN** `hints` 包含 `POINT_LIBRARY_EMPTY`，模块里没有经历模块

#### Scenario: 有项目但没有可用点
- **WHEN** 用户有一个只含 draft 点的项目
- **THEN** `hints` 不包含 `POINT_LIBRARY_EMPTY`

### Requirement: 简历结构只读
简历结构接口 MUST NOT 写入、创建或删除任何数据库记录，也 MUST NOT 修改档案的默认场景。

#### Scenario: 调用前后数据不变
- **WHEN** 对有档案和点库的用户依次按三种场景请求简历结构
- **THEN** 该用户的 `user_profiles` 行与 `point_libraries` 行内容与调用前完全相等，`point_libraries` 没有新增其他行
