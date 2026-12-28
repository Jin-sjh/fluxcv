# Design

## Decisions

### D1 后端继续用确定性纯函数匹配，补充版本类原因

`matching.py` 的 `match_project` 保持纯函数、不读写点库、不调模型。在 `_name_reasons` / `_project_reasons` 中新增：

- `name_contains`：归一后两名称取较短者 `shorter` 与较长者 `longer`，`len(shorter) >= 4` 且 `shorter in longer`；
- `name_prefix`：未构成包含时，两名称从头逐字符比较，共同前缀长度 ≥ 4；
- `same_org_time`：组织与时间都非空且归一后全等，角色不同（角色相同且时间相同已由 `same_org_role_time` 标 `existing`）。

`same_name`/`same_org_role_time` 仍触发 `existing`；其余只触发 `possible_duplicate`。新增原因不回写数据，只出现在抽取候选的 `reasons`。前端 `REASON_LABELS` 补齐文案。

### D2 候选排序按「类型优先级 + 加权匹配分」

排序键 `(priority, score)`：`existing` 为 2、`possible_duplicate` 为 1；`score = 名称相似度 + 0.5(name_contains) + 0.25(name_prefix) + 0.6(same_org_time)`。同分保持输入顺序。仍只取前 3 个候选；`match.kind` 仍按候选集合中是否有 `existing` 决定。

截图案例中「香港钱包年…」与「香港钱包（WeChat Pay HK）」名称共同前缀 4 字且组织与时间全等，得到 `name_prefix` + `same_org_time`，候选分数 > 仅相似度 0.27 的普通候选，被推荐出来。

### D3 前端选择器契约（不新增接口）

新增 `frontend/src/app/workspace/project-target-picker.tsx`：

```ts
interface ProjectTargetPickerProps {
  value: string;                 // 已选目标项目 id，未选为 ""
  onChange: (projectId: string) => void;
  projects: Project[];           // 点库全部项目，用于「全部项目」分组与元信息
  points: ExperiencePoint[];     // 统计每个项目已有经历点数量、检索点描述
  candidates: ImportProjectMatchCandidate[]; // 后端推荐候选与原因
  disabled?: boolean;
}
```

`ResumeImportPanelProps` 增加 `projects: Project[]` 与 `points: ExperiencePoint[]`，由 `ai-panel.tsx` / `library-panel.tsx` 传入（两者已持有这两个列表）。选择结果仍只通过现有 `updateRow(..., { existingProjectId })` 写回；提交请求构造不变。

### D4 分组、搜索与精细信息

- 推荐区：`candidates` 映射为选项，显示原因中文（`REASON_LABELS`）；已出现在推荐区的项目不再重复出现在「全部项目」。
- 全部项目区：始终列出点库其余全部项目（即使无推荐候选），无推荐候选且未搜索时显示「未自动匹配到已有项目，已列出点库全部项目，可手动选择」；点库与候选都为空时提示先新建项目或选择「新建」；搜索无结果提示「没有匹配的项目」。
- 搜索：小写子串匹配名称、项目类型中文标签、组织、角色、时间、该项目的经历点描述。
- 选项元信息：类型 · 组织 · 角色 · 时间 · N 条经历点；触发按钮展示已选名称与元信息。
- 并入对照摘要 `MergeTargetSummary`：显示「将并入：目标项目（已有 N 条经历点）」与「抽取项目：名称 · 组织 · 角色 · 时间」。

### D5 交互与无障碍

- 触发按钮：`aria-haspopup="listbox"`、`aria-expanded`、`aria-controls`；列表 `role="listbox"`，分组 `role="group"`，选项为 `button role="option"` 且带 `aria-selected`。
- 展开后搜索输入自动获得焦点；输入框/下拉整体处理 `ArrowDown`/`ArrowUp` 在 `role="option"` 间循环移动。
- 点击选择器外部关闭；选择后关闭并恢复焦点到触发按钮。
- Esc 只关闭下拉：Radix Dialog 的 `useEscapeKeydown` 在 `document` 捕获阶段监听，React 子节点 `stopPropagation` 无法阻止；选择器在打开时用 `window` 捕获阶段监听 Esc，关闭下拉并阻断事件继续传播，避免连带关闭外层「工作区功能」弹窗。

### D6 数据与边界

- 不修改 `ImportProjectDecision`、commit 请求/响应、后端写入语义；merge 时仍由后端校验 `existing_project_id` 存在。
- `existingProjectId` 默认值保持「有推荐命中取首个候选 id，否则为空」，用户切到「并入已有项目」后可从推荐或全部项目中改选；未选时提交由后端按既有 `invalid_input`/`not_found` 返回失败项。
- 前端沿用 Geist 令牌（`border-hairline`、`bg-elevated`、`text-ink`、`text-mute`、`bg-hairline-soft`、`text-link-deep`、`shadow-level-2`），不新增依赖。
