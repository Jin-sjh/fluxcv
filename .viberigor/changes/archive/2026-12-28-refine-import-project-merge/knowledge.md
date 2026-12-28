# Knowledge

## 导入项目匹配与目标选择

- 完整简历导入的已有项目匹配是 `backend/app/modules/resume_import/matching.py` 中的纯函数：`existing` 仅由 `same_name`（归一后名称相同）或 `same_org_role_time`（组织/角色/时间均非空且全等）触发；版本化名称（较短归一名称 ≥4 字符被包含 → `name_contains`，共同前缀 ≥4 字符 → `name_prefix`）与同组织同时间不同角色（`same_org_time`）只产生 `possible_duplicate` 候选。
- 候选排序使用 `(priority, score)`：`existing` 优先（2 > 1），同类按 `名称相似度 + 0.5*name_contains + 0.25*name_prefix + 0.6*same_org_time` 降序，最多 3 个。新增原因不需要改响应结构，只需前端补 `REASON_LABELS`。
- 前端 `ProjectTargetPicker`（`frontend/src/app/workspace/project-target-picker.tsx`）不依赖后端候选列表渲染选项：推荐区展示 `candidates` 与原因，全部项目区始终列出 `projects` 并去重，按名称/类型/组织/角色/时间/经历点描述搜索；`ResumeImportPanel` 需从 `ai-panel.tsx` 与 `library-panel.tsx` 同时收到 `projects`/`points`。
- Radix Dialog 的 `useEscapeKeydown` 在 `document` 捕获阶段监听 Escape，子组件 React `onKeyDown` 的 `stopPropagation` 无法阻止外层关闭；嵌套下拉需要在打开期间用 `window` 捕获阶段监听 Escape 并 `stopPropagation`（见 `project-target-picker.tsx`）。
- 真浏览器 QA 可用 `backend/venv` 的 Playwright + 拦截 `/api/import/**` 走工作区功能弹窗流程；注意当前 `TabsContent forceMount` 会同时挂载信息库与 AI 两个 `ResumeImportPanel`，Playwright 选择器需加 `:visible` 或在当前可见面板内限定。
