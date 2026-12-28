# Spec Delta

## MODIFIED Requirements

### Requirement: 录入写入点库
工作区的录入 SHALL 把经历写入点库：用户先选择或新建项目（`POST /api/points/{user_id}/projects`），再提交点（`POST /api/points/{user_id}`，`status` 为 `confirmed`）。录入 MUST NOT 写入旧的档案或经历结构。

#### Scenario: 录入一条经历
- **WHEN** 用户选择一个已有项目，填写一条描述
- **THEN** 点库中新增一个 `confirmed` 状态的点，属于该项目；旧的档案数据（`user_profiles` 行）不变

#### Scenario: 项目不存在
- **WHEN** 用户提交的点的 `project_id` 不存在
- **THEN** 界面显示错误，点库不新增记录
