# Spec Delta

## Purpose
调整核心工作区在 LLM Key 可用性下的入口显示：无 Key 时继续隐藏 AI 入口并保持四个核心流程完整可用，配置 Key 后在入口处提供可展开的 AI 增强区域，具体 AI 交互由 `workspace-ai` 能力定义。

## MODIFIED Requirements

### Requirement: 无 Key 时工作区可用
工作区 MUST 在没有配置任何 LLM Key 时完整可用，且 MUST NOT 显示 AI 入口或 AI 相关报错。服务端配置 LLM Key 后，工作区 SHALL 显示可展开的 AI 增强区域，具体交互见 `workspace-ai`；AI 区域 MUST NOT 改变录入、手动选点、快照、导出四个核心入口及 `?tab=` 行为。

#### Scenario: 未配置 Key
- **WHEN** 服务端没有配置 `FLUXCV_API_KEY`，用户打开工作区并完成录入、选点、快照、导出
- **THEN** 每一步都成功，界面没有 AI 相关入口或报错

#### Scenario: 配置 Key 后显示 AI 区域且核心流程可用
- **WHEN** 服务端已配置 `FLUXCV_API_KEY`，用户保存管理令牌后打开工作区
- **THEN** 工作区显示可展开的 AI 增强区域，同时录入、手动选点、快照、导出仍可正常使用
