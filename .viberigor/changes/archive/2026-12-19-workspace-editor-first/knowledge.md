# workspace-editor-first 归档经验

## 来源

- 变更：核心工作区以简历编辑页为主体，录入、手动选点、快照、导出与 AI 增强收进侧边抽屉；没有草稿时自动创建空白草稿
- 归档日期：2026-12-19
- 相关能力：`core-workspace`、`resume-editor`、`resume-snapshot`

## 怎么用

- 静态导出（`output: "export"`）下页面里用 `useSearchParams()` 必须包 `<Suspense>`；用户操作写回地址栏用 `history.replaceState`，同时维护本地 state，别假设 hook 一定跟着变。
- 把一个页面抽成组件后，换数据源时用 `key` 强制重挂载，比在 effect 里逐个清空状态可靠；有未保存修改时，切换与删除都要先确认。
- 页面自动创建资源时，把「读列表 → 判断要不要建 → 建」整段放进按用户 id 的 in-flight promise；只包住创建请求挡不住两次解析交错。
- 同一份列表被多处并发刷新时加请求序号，只应用最新响应，否则先发出的旧响应会覆盖新数据。
- 浮层抽屉要保留面板中间状态：首次打开后保持挂载，收起用 `hidden` 隐藏；地址栏参数消失（如同路由跳转）时也要收起。
- 改公共契约（放宽 `selection` 下限、`PATCH` 新增字段）先写会失败的测试；新增 409 的 `details` 形状跟既有 `{"status", "action"}` 保持一致，被拒时整次请求不写。
- 规格同步前先核对 `verification.md` 的审查记录：审查修复带来的新对外行为要先补进规格变更，再让同步能力合并。
- 隔离数据做浏览器 QA：env 文件只放临时管理令牌、`DATA_DIR`、`CORS_ORIGINS`，不加载真实 `.env`；端口避开用户自己在跑的 8000；结束后停服务、还原 `frontend/dist`。

## 不适用

- 没有真实发布与线上数据，灰度与回滚没有实操经验；本次的回滚只是本地还原文件。
- 没有前端自动化测试框架，抽屉与编辑页行为仍靠浏览器 QA。

## 相关

- modules: `frontend/src/app/workspace/`、`backend/app/modules/resume_snapshot/`
- tags: `frontend`, `nextjs`, `workspace`, `editor`, `drawer`, `backend`, `resume-snapshot`, `contract`
