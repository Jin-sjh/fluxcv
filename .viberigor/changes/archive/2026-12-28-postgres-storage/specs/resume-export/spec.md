# Spec Delta

## MODIFIED Requirements

### Requirement: 只读与冻结
导出 SHALL 只依据快照里保存的内容（`modules` 与可选的 `markup`）：不读点库和档案，不写任何数据库业务表，不改变快照的 `updated_at`，同一份快照每次导出的结果逐字相同；保存过源码时 `format=markup` 原样返回保存的源码、`format=text` 从同一份源码剥离；导出之后点库或档案的变化 MUST NOT 影响再次导出的结果。接口不调用 LLM。

#### Scenario: 点库改变后再导出
- **WHEN** 导出一次后修改点库里对应的点和档案，再导出一次
- **THEN** 两次的 `content` 逐字相同

#### Scenario: 不写数据库
- **WHEN** 导出前后比较全部业务表的行摘要
- **THEN** 行摘要完全一致，简历的 `updated_at` 不变

#### Scenario: 完整示例
- **WHEN** 快照含姓名、教育一条、实习经历一个项目两个点、技能两项
- **THEN** 协议文本和纯文本分别与测试里固定的"黄金文本"逐字相同
