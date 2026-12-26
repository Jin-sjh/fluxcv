# Spec Delta

## MODIFIED Requirements

### Requirement: 右侧固定 A4 实时预览
编辑页在桌面端（xl 及以上）将编辑区与预览区改为左右分栏：左侧为大纲导航与表单编辑，右侧固定 `ResumePreview`（A4 白底，随 `doc` 即时更新）；移动端保持原有上下结构与预览切换行为。预览区容器固定宽度，内部可滚动，滚动编辑区不影响预览可见性。

#### Scenario: 桌面端左右分栏
- **WHEN** 在 xl 及以上屏幕打开编辑页
- **THEN** 预览固定在右侧，与编辑区并排显示；滚动编辑区不影响预览可见性

#### Scenario: 预览即时更新
- **WHEN** 在表单或要点区修改内容
- **THEN** 右侧 A4 预览同步更新，无需手动刷新

#### Scenario: 移动端保持原有行为
- **WHEN** 在移动端（< xl）打开编辑页
- **THEN** 预览保持在编辑区下方，与 P0 行为一致

### Requirement: 粘贴大段文字自动拆分为要点
在条目内要点文本区粘贴含换行的文本时，按要点前缀规则（`·`/`•`/`-`/数字.` 等）或段落自动拆分为多条 `bullet` 要点，插入当前行之后；粘贴无前缀的多段文本，按段落拆分为多条要点；粘贴后光标定位到最后一条新增要点。仅在编辑状态（`readOnly=false`）生效；只读快照禁用粘贴拆分。

#### Scenario: 粘贴带要点前缀的多行文本
- **WHEN** 在要点文本区粘贴 "· 第一条\n· 第二条\n- 第三条"
- **THEN** 自动拆分为 3 条 `bullet` 要点，每条独立一行

#### Scenario: 粘贴无前缀的多段文本
- **WHEN** 在要点文本区粘贴 "第一段文字\n\n第二段文字"
- **THEN** 按段落拆分为 2 条 `bullet` 要点

#### Scenario: 光标定位
- **WHEN** 粘贴拆分完成
- **THEN** 光标定位到最后一条新增要点

#### Scenario: 只读快照禁用粘贴拆分
- **WHEN** 打开 `submitted`/`archived` 状态的快照
- **THEN** 要点文本区为只读，粘贴不触发拆分

## Existing Behavior To Preserve

- 源码语法与 `serializeResumeDocument` / `parseResumeSource` 不变；粘贴拆分后的结果走现有序列化路径。
- 只读快照、快捷插入、参考案例、样式工具栏、模块折叠、大纲导航、保存/导出状态提示不变。
- `ResumeFormEditorProps` 契约不变。

## Capabilities

### Modified Capabilities

- `resume-editor`: 修改「编辑页与实时预览」需求，加入桌面端右侧固定 A4 实时预览布局与条目内要点粘贴自动拆分交互。

## Compatibility

- 无新依赖，复用 shadcn/ui、lucide-react、Tailwind、Radix UI 及已有 `convertPlainTextToResumeSource`；前后端数据结构手工保持一致，本次仅改前端，不改后端契约。
