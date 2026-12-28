# Spec Delta

## MODIFIED Requirements

### Requirement: 选择只读
选择接口 MUST NOT 写入档案、点库、简历快照或点库备份等业务数据，也 MUST NOT 保存选择结果（`llm_usage_events` 的用量记录除外）。调用前后，该用户的档案、点库与简历快照数据 MUST 完全相同。

#### Scenario: 调用不改业务数据
- **WHEN** 对一个用户调用选择接口，成功一次，再让 LLM 失败一次
- **THEN** 每次调用前后，`user_profiles`、`point_libraries`、`resume_snapshots` 与 `point_library_backups` 的行内容与行摘要都不变
