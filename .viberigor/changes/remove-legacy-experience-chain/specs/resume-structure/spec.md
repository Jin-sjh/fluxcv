# Spec Delta

## MODIFIED Requirements

### Requirement: 点库为空时提示
用户在点库里一个项目都没有（包括点库文件不存在）时，响应的 `hints` SHALL 包含 `POINT_LIBRARY_EMPTY`；有至少一个项目时不包含，即使这些项目都没有可展示的点。

#### Scenario: 点库为空
- **WHEN** 用户的点库里一个项目都没有（包括点库文件不存在），请求简历结构
- **THEN** `hints` 包含 `POINT_LIBRARY_EMPTY`，模块里没有经历模块

#### Scenario: 有项目但没有可用点
- **WHEN** 用户有一个只含 draft 点的项目
- **THEN** `hints` 不包含 `POINT_LIBRARY_EMPTY`

（本次修改：把原「还没迁移」场景的前提从「有旧经历但还没执行迁移」改为「点库为空」——旧经历迁移能力已移除，空库语义与 `POINT_LIBRARY_EMPTY` 断言不变；「有项目但没有可用点」场景原样保留。）
