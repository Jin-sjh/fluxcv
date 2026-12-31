# Spec Delta

## MODIFIED Requirements

### Requirement: 经历模块的内容
经历模块 SHALL 只取点库数据。每个项目按所选模板的类型映射归入一个经历模块；归入 null 的项目不出现。每个项目下只列出状态为 `confirmed` 或 `locked` 的点，顺序与点库中相同；没有这样的点的项目 MUST NOT 出现。模块内容为 `[{project, points}]`。每个点的描述、标签与量化结果取自该点的**默认表达**（点级镜像字段），非默认表达 MUST NOT 出现在经历模块内容里。

#### Scenario: 社招里的实习
- **WHEN** 用户有一个 internship 类型、带已确认点的项目，按 `social_recruit` 请求
- **THEN** 该项目出现在 `work_experience` 模块里，标题为“工作经历”

#### Scenario: 状态过滤
- **WHEN** 一个项目下有 confirmed、locked、draft、suggested、archived 各一个点
- **THEN** 该项目下只列出 confirmed 和 locked 两个点

#### Scenario: 没有可用点的项目
- **WHEN** 一个项目下只有 draft 和 suggested 的点
- **THEN** 该项目不出现；如果模块里因此没有项目，该模块也不出现

#### Scenario: 社招不显示校园经历
- **WHEN** 用户有一个 campus 类型、带已确认点的项目，按 `social_recruit` 请求
- **THEN** 该项目不出现在任何模块里

#### Scenario: 多表达点展示默认表达
- **GIVEN** 某 confirmed 点含默认表达 e0 与一条带方向的非默认表达 e1
- **WHEN** 请求经历模块
- **THEN** 该点的描述、标签与量化结果取自 e0，e1 的内容与方向不出现在模块内容里
