# Spec Delta

## MODIFIED Requirements

### Requirement: 快照创建与管理
工作区抽屉的「快照」标签 SHALL 用所选点创建快照（`POST /api/resumes/{user_id}`），可以不带 JD，并 SHALL 提供「前往简历管理」入口（打开 `/resumes`）；抽屉 MUST NOT 显示快照列表、查看详情或删除，这些操作由「我的简历」管理页提供（见 `resume-management`）。用户未填写标题时，前端 SHALL 生成形如 `2026-12-15 #3` 的标题：日期为创建当天（本地时间），序号为该用户当天已创建快照数加一，用户可以修改。

#### Scenario: 无 JD 创建快照
- **WHEN** 用户勾选点后直接保存，没有填写 JD 或标题，当天已有 2 份快照
- **THEN** 快照创建成功，标题为"当天日期 #3"，岗位与 JD 文本为空

#### Scenario: 抽屉只保留创建与入口
- **WHEN** 用户打开 `/workspace?tab=snapshot`
- **THEN** 抽屉显示创建快照卡片与「前往简历管理」入口，不显示快照列表、查看详情或删除按钮

#### Scenario: 从抽屉进入简历管理
- **WHEN** 用户在抽屉「快照」标签点击「前往简历管理」
- **THEN** 打开 `/resumes` 管理页

#### Scenario: 有未保存修改时从抽屉前往简历管理
- **WHEN** 当前简历有未保存的修改，用户在抽屉「快照」标签点击「前往简历管理」并在确认框取消
- **THEN** 仍停在当前简历的编辑页，修改没有丢失；确认后打开 `/resumes` 管理页
