---
modules: [frontend/workspace, frontend/resume-library, frontend/workspace-ai, specs]
tags: [居中模态框, 单层四入口, Radix Dialog, forceMount, 常驻挂载, 状态保留, 七值深链, 锚点滚动, 遮罩点击, 层栈Esc, 控制台warning, 浏览器QA]
problem_type: 其他
---

# 经验记录：工作区抽屉改居中模态框与单层四入口导航（workspace-modal-unified-nav）

## 现象

工作区四个面板（简历信息库 / AI 增强 / 快照 / 导出）原先在右侧 640px 贴边抽屉里，顶部「AI 增强 / 简历信息库」两按钮与底部「快照 / 导出」两 tab 构成两层并列导航；快照/导出激活时顶部两标签都不高亮，信息层级不清。抽屉没有 Esc 关闭，遮罩与居中尺寸也不统一。

## 有效的方案

- **容器**：复用 `@radix-ui/react-dialog@1.1.15` 的 `Dialog`/`DialogPortal`/`DialogTitle`/`DialogClose` + `DialogPrimitive.Content forceMount`，恒定 `modal={false}` + 自绘遮罩 + `hidden` 关闭只隐藏，尺寸 `max-w-[960px] max-h-[90vh]` 内容区滚动；不修改共享 `ui/dialog.tsx`（其 `DialogContent` 的 `<DialogPortal>` 不透传 `forceMount`、`DialogOverlay` 在 `modal={false}` 下返回 `null`）。
- **放弃 `forceMount + modal={true}`**：`DialogContentModal` 的 `hideOthers(content)` 是 mount-only，关闭态外部节点仍被 `aria-hidden`；`RemoveScroll` 常驻锁滚动，锁死编辑器主区。动态切 `modal` 会因 `DialogContentModal`/`DialogContentNonModal` 组件类型切换重挂子树丢状态。
- **导航**：单层 `<Tabs value={navTab} activationMode="manual">` 四入口，`navTab` 由 `effectiveTab` 派生（`ai && !aiAvailable → overview`、`profile/entry/select → overview`），保证不会出现无 `TabsTrigger` 的空白面板。四个 `<TabsContent forceMount hidden={navTab !== value}>` 必须显式写死 `hidden`——Radix `TabsContent` 在 `forceMount` 下 `hidden: !present` 恒为 `false`，不写会四面板同屏可见。`activeTab` 仍保留七值，以兼容 `?tab=` 锚点深链。
- **关闭路径**：统一 `closeModal`，并用 `setModalOpen(open => { if (open) writeUrl(...); return false; })` 守卫，避免常驻 `DismissableLayer` 在关闭态触发 `onDismiss` 重复 `replaceState`。功能按钮用 ref 在 `onPointerDownOutside` 豁免，防「pointerdown 关了又 click 重开」。
- **文档与规格同步**：`README.md`、`项目说明文档.md` 与全库 `.viberigor/specs/` 的「抽屉」措辞一并清理，URL 七值与功能清单不动；正式规格同步了 `resume-library`、`core-workspace`、`workspace-ai` 三份合并与 `resume-editor` 两处措辞。

## 验证证据

- 8/8 任务打勾，CP1（`2383ff0`）、CP2（`f775443`）用户确认；实现前后对比取证（任务 1.1 3/6→12/12、1.2 9/18→18/18、2.1 21/22→22/22）。
- 累计 169/169 断言通过（任务验证 124 + 阶段 5 补记 11 + 审查修复回归 34），全量复跑 48/48 集成 + 87/87 兼容 + 11/11 补记场景，`pageerror` 与 console warning/error 均 0；`tsc`/`lint`/`build` 0 错；提交信息检查 12/12。
- QA 脚本在 `%TEMP%\opencode\s48-qa\`（未入库）；3000 生产静态服务 + 8000 后端 + Playwright msedge headless。

## 预防 / 已知限制

- **Radix 控制台 warning**：`DialogContentImpl` 恒定传 `aria-describedby={context.descriptionId}`，Content 内无 `DialogDescription` 时 `DescriptionWarning` 在 1.1.15 未做 `NODE_ENV` 门控，生产构建也会 `console.warn("Warning: Missing Description...")`。显式写 `aria-describedby={undefined}` 消除；QA 不能只监听 `pageerror`，要同时监听 `console` warning/error。
- **遮罩 onClick 而非 onPointerDown**：`onPointerDown` 关闭会让右键与拖拽起手也关闭，且与 `DismissableLayer` 的 `pointerDownOutside` 双重触发。做法：`onPointerDown` 记下起点并 `event.stopPropagation()`，`onClick` 仅在位移 ≤5px 时 `closeModal`。
- **Esc 层栈交给 Radix**：`DismissableLayer` 的 `useEscapeKeydown` 已用 `index === context.layers.size - 1` 保证只有最上层消费 Esc；不要自己用全局 `[role="dialog"]` 计数判定内嵌弹窗（易误判常驻或关闭动画未结束的节点）。
- **已知限制（用户裁决 A）**：`DialogContentNonModal` 的 `trapFocus=false`，且 `forceMount` 下 `FocusScope` 不卸载，`AUTOFOCUS_ON_MOUNT`/`onUnmountAutoFocus` 不触发，因此打开态无焦点陷阱、无自动聚焦与关闭回焦；`useFocusGuards` 的两个 `data-radix-focus-guard` 在关闭态常驻，Tab 序列多两个不可见空焦点位。若需打开态焦点陷阱，另交无障碍专项。
- **锚点滚动取证口径**：`scrollIntoView` 在 `hidden` 时无效，`tabParam` effect 与 `selectTab` 都会递增 `anchorNonce`（同一事件双递增，视觉幂等）。演示数据下 700px 视口内容未溢出模态框，取证应读锚点元素 `getBoundingClientRect()` 相对模态框视口的位置，而不是假定存在 `scrollTop > 0` 的滚动容器。
- **QA 脚本断言细节**：关闭态主区读屏可见性要断言元素无 `aria-hidden` 祖先（不是只看 `is_visible()`）；「编辑模式」按钮在关闭态不在视口内，测主区交互改用可见的「导出 .md」或滚轮滚动。
