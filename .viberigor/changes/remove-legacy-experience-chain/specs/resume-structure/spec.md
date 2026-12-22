# Spec Delta

## MODIFIED Scenarios

### From: 点库为空时提示
#### Scenario: 点库为空
- **WHEN** 用户的点库里一个项目都没有（包括点库文件不存在），请求简历结构
- **THEN** `hints` 包含 `POINT_LIBRARY_EMPTY`，模块里没有经历模块

（本次修改：场景前提从「有旧经历但还没执行迁移」改为「点库为空」——旧经历迁移能力已移除，空库语义不变，断言 `POINT_LIBRARY_EMPTY` 不变。）
