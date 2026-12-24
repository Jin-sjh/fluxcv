# 验证记录：简历编辑模式语义字段表单

- 任务起点提交：`99c1865`

## 任务验证

| 任务 | 命令/证据 | 结果 | 说明 |
|---|---|---|---|
| 1.1 | `cd frontend && npx tsc --noEmit`、`npm run lint` | 通过 | 0 错误；首次 lint 报 `resume-form-editor.tsx:907` 未使用变量 `extraFields`，已删除后复跑 0 错误 0 警告。纯函数 `SEMANTIC_TEMPLATES` / `entrySummary` / `splitEntryFields` / `withTemplateFieldValue` / `withExtraFields` 见 `frontend/src/components/resume-form-editor.tsx:88-178`。 |
| 2.1 | `npx tsc --noEmit`、`npm run lint`；Playwright（msedge headless，隔离后端 8129 + 静态服务 8130）`test_semantic.py` | 通过 | 27/27 断言通过：中文标签与固定字段顺序、缺失字段空输入、摘要抬头、其他字段折叠、学校标签/Logo 控件、非模板模块、只读快照、快捷插入、参考案例、无页面异常。 |
| 2.2 | `npx tsc --noEmit`、`npm run lint`；`test_semantic.py`、`test_semantic_edge.py` | 通过 | 27/27 + 12/12 断言通过：折叠区展开增删改 `@[logo]` 往返、非模板 `category`/`detail` 通用编辑、单字段摘要与全空回退抬头、新增条目空模板字段不写源码、样式工具栏与 A4 预览可见。 |
| 3.1 | `cd frontend && npm run build`；`test_semantic.py`、`test_semantic_edge.py`、`test_semantic_review.py`；`git status --porcelain=v1 frontend/dist` | 通过 | 生产构建 9/9 静态页成功；QA 环境使用 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8130` 临时构建，走查后已用 `git checkout HEAD -- frontend/dist` + `git clean -fd frontend/dist` 还原，`frontend/dist` 0 行改动；隔离后端与临时静态服务已停止，临时数据目录已删除。审查修复提交 `5e6f317` 后复跑 tsc/lint/build 与三组 QA，50/50 断言通过。 |

## 规格一致性

- 对照 `tasks.md` 3 组 4 任务、`specs/resume-editor/spec.md` MODIFIED「表单与源码双向同步」8 场景与 `frontend/src/components/resume-form-editor.tsx` 实现：全部需求均有对应实现，无漏做、做偏或遗留旧行为。
- `ResumeFormEditorProps` / `ResumeFormEditorHandle` 与 `frontend/src/app/workspace/resume-editor.tsx` 调用契约未变；旧的行级 `[key][value]` 渲染仅保留在非模板模块，符合规格 delta「其余模块仍按条目的字段 key/值编辑」。

## 回归验证

- 静态检查：`npx tsc --noEmit` 0 错误；`npm run lint` No ESLint warnings or errors；`npm run build` 9/9 静态页成功。
- 端到端：50/50 浏览器断言通过（主路径 27/27 + 边界路径 12/12 + 审查修复专项 11/11），`pageerror` 与 console error/warning 均为 0。
- 提交信息：`bash tools/check-commit-msg.sh --range 99c1865..HEAD` 通过（`D:\Git\bin\sh.exe` 实跑，退出码 0）；本任务 2 条提交均符合 `type(scope): 描述` 格式。
- 后端零改动；沿用测试基线 `.viberigor/artifacts/project/context/baseline.md` 中 `1476 passed`，未重跑后端全量测试。

## 审查

- 只读代码审查（独立子 agent，范围 `99c1865..67895d3`）：0 CRITICAL / 3 WARNING / 3 SUGGESTION。
  - **W-1 重复模板 key 丢字段**：`splitEntryFields` 过滤全部重复模板 key、`entrySummary`/取值用 `find` 取首个，与预览 `values.set()` 取末值口径不一致，编辑模板字段会静默丢弃重复项；且把「其他字段」key 改成模板 key 会制造冲突。已修（`5e6f317`）：新增 `lastFieldValue` 与预览口径一致；`splitEntryFields` 将重复模板 key 的其余项归入 `extraFields` 保留；`withExtraFields` 对模板 key 与重复 key 自动避让为 `field_N`。
  - **W-2 新建空条目编辑后控件消失**：预置的空 `school` 字段被裁掉后 `hasSchool` 变 false，`SchoolTagsEditor` / `EntryLogoControl` 随无关编辑闪退。已修（`5e6f317`）：`hasSchool`/`logoKind` 同时认模板字段集中的 key。
  - **W-3 折叠区计数含空字段**：`其他字段 (N)` 统计了全部额外字段，与规格/设计要求「非空额外字段数量」不符。已修（`5e6f317`）：仅统计 `value.trim() !== ""` 的额外字段。
  - **S-1 / S-2 / S-3**：命名与 `design.md` 不一致、`preferredEntryKeys` 与 `SEMANTIC_TEMPLATES` 重复维护、重复 key 抬头口径——前两项已回写归档 `design.md` 并由 `preferredEntryKeys` 从 `SEMANTIC_TEMPLATES` 派生；抬头口径随 W-1 统一为取末值。
  - `design.md` 事实判断更正：旧规格 `99c1865:.viberigor/specs/resume-editor/spec.md:106` 并未规定 `[key][value]` 与「条目 N」抬头，这是实现现状而非规格要求；`proposal.md` 与 `design.md` 已同步更正该表述。
- 修复提交 `5e6f317` 后复验：`tsc`/`lint`/`build` 通过；主路径 27/27、边界路径 12/12、审查修复专项 11/11（含重复模板 key 往返、额外字段改模板 key 避让、空字段不计入计数、空条目控件稳定）全部通过，0 页面异常。

## QA

Playwright（msedge headless，1440×900，隔离后端 `8129` + 静态服务 `8130`，测试源码 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\ux-qa\test_semantic.py`、`test_semantic_edge.py`、`test_semantic_review.py`，不进仓库）：

- 主路径（27/27）：
  - AC1：教育「学校／专业／学历／时间」与经历「组织／项目／角色／时间」中文标签输入值正确，页面不存在 `[aria-label="school"]` 裸 key 输入框；教育/经历摘要抬头按非空字段「 · 」拼接。
  - AC2：填入 `学历=博士` 后切源码出现 `@[degree](博士)`，且模板字段顺序为 `school < major < degree < time`；清空 `学历` 后源码不出现 `@[degree]`；切回表单值保留。
  - AC3：`其他字段 (1)` 默认折叠，非空额外字段计数准确；单字段摘要抬头与全空回退抬头见边界路径。
  - AC4：展开折叠区可见 `logo` 字段，修改值为 `/company-logos/alibaba.svg` 后切源码该字段仍在；学校标签与 Logo 控件仍在；非模板模块 `skills` 条目可见 `category`/`detail` 通用 key/值编辑。
  - AC5：快捷插入「荣誉奖项」追加 `::honors`；参考案例弹窗可打开；快照 `archived` 后刷新，模板输入与保存按钮均禁用；无页面异常。
- 边界路径（12/12）：单字段摘要抬头、`其他字段 (0)` 默认折叠、非模板模块无折叠区；新增条目显示 4 个空模板字段并回退「教育经历条目 2」，填 `学校=东南大学` 后抬头变为「东南大学」；切源码出现 `@[school](东南大学)` 且 `major`/`degree`/`time` 未写入；样式工具栏可用、A4 预览可见；无页面异常。

### 无障碍

- 语义模板字段均带中文 `aria-label`（学校/专业/学历/时间、组织/项目/角色/时间），非模板模块保留原 `字段 key` / `字段值` / `删除字段` / `添加字段` 可访问名称；折叠区使用原生 `<details>`/`<summary>`，键盘可展开。

### 审查修复专项（11/11）

- 重复模板 key `@[school](南京大学) @[school](东南大学)`：抬头取末值「东南大学」（与预览一致），重复项与 `@[city]` 归入「其他字段 (2)」，编辑「学校」为「南开大学」后切源码仍保留 `@[school](南开大学) @[school](东南大学) @[city](南京)`，无丢字段。
- 将额外字段 key 改为模板 key `school`：自动避让为 `field_1`/`field_2`，源码仅保留一个 `@[school]`，无冲突。
- 「添加字段」产生空额外字段时「其他字段 (2)」计数不变，仅统计非空项。
- 新建空条目后填「专业」或点「添加字段」，「学校标签」与 Logo 控件均保持可见。

## 验收条件

1. **AC1 通过**：`test_semantic.py` 8 条中文标签值/无裸 key 断言 + 2 条摘要抬头断言；`test_semantic_edge.py` 缺失字段空输入、新增条目 4 模板字段。
2. **AC2 通过**：`test_semantic.py` 填入/顺序/清空/切回保留 4 条断言；`test_semantic_edge.py` 新增条目写回与空字段不写源码。
3. **AC3 通过**：`test_semantic.py` 默认折叠与计数；`test_semantic_edge.py` 单字段摘要与全空回退「教育经历条目 N」/「经历条目 N」。
4. **AC4 通过**：`test_semantic.py` 展开、`logo` 修改往返、学校标签控件、Logo 控件、非模板通用编辑 5 条断言。
5. **AC5 通过**：`test_semantic.py` 快捷插入、参考案例、只读禁用模板输入与保存按钮；`test_semantic_edge.py` 样式工具栏、A4 预览；源码模式与双向同步由 AC2/AC4 往返覆盖。

## 交付

- 正式规格同步：已合并进 `.viberigor/specs/resume-editor/spec.md`（提交 `00314b6`，MODIFIED「表单与源码双向同步」含 8 场景）。
- 提交：`67895d3` 实现提交、`00314b6` 规格同步、`5e6f317` 审查修复提交、`e5ccc27` 归档与基线；`tools/check-commit-msg.sh --range 99c1865..HEAD` 通过。
- 推送 / PR / 合并 / 发布：未做（用户未明确授权；按流程需逐项征得同意）。
