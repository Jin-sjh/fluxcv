---
modules: [frontend, resume-library, core-workspace, workspace-ai]
tags: [简历信息库, 折叠面板, 深链锚点, 乐观锁, 版本回滚, 浏览器QA, dist竞态, window.confirm, 规格改名]
problem_type: 需求
---

# 经验记录：unified-library-panel

## 现象

1. 阶段 5 双审查各报出 1 个 CRITICAL：历史 Dialog 的 `point` 是打开时快照，行内编辑表单是挂载时 seed——外部刷新（409 自动重载、并发操作）后两者都陈旧，前者导致重试必再 409 的循环，后者导致用旧输入+新版本 PATCH **静默覆盖**外部修改（乐观锁被旁路）。
2. 用户 dev 服务（3000）与任务内在跑的 `npm run build` 同写 `frontend/dist`：dev 日志出现 `UNKNOWN -4094 open dist/static/chunks/...`，`/workspace` 返回 500、静态 chunk 404。
3. QA 脚本首轮 2 处 FAIL 均为脚本自身问题：深链 `page.goto` 是整页导航会重置内存勾选（规格既定「选择结果不保存」，断言顺序错了）；「确认草稿点」断言消耗了唯一待确认点，后面的「去确认显示」失效。
4. `next dev`（14.2.35）不支持 `--dist-dir`，QA 想与常驻 dev 隔离 dist 的尝试直接报错。

## 根因

1. 把实体的**对象快照**存进组件 state，而数据源在并发刷新——快照与源脱钩。
2. `next dev` 与 `next build` 的输出目录同为 `frontend/dist`（next.config 静态导出目录），两者并发即互踩；属环境竞态非代码缺陷。
3. 走查断言与 fixture 状态耦合：前置断言的副作用改变了后置断言依赖的数据。
4. `--dist-dir` 只有 build 子命令支持。

## 失败的尝试

- 用 `setEditing((was)=>{副作用...})` 在 updater 里做提示——updater 必须纯函数，StrictMode 双调会重复触发；改为 `baseVersionRef` 对比后直接 setState。
- QA 用独立 `-p 3002 --dist-dir .next-qa` 与用户 dev 并行——flag 不支持；随后 3002 无 flag 又与 3000 dev 互踩 dist。最终方案：QA 期间停掉常驻 dev、独占 3000，跑完重启。
- 深链断言放在收起保留之前——整页导航重置勾选导致误判 FAIL；把「无导航的保留断言」提前。

## 有效的解决方案

- Dialog 受控实体一律**按 id 存 state、从 live 列表派生对象**（`historyPointId` → points/archivedPoints find），换点用 React `key` 重挂载重置内部态；行内编辑用 `baseVersionRef` 侦测版本前进即弃表单并提示。
- 刷新加自增 seq 守卫（`librarySeq`，与既有 `profileSeq`/`snapshotsSeq` 同模式）防后发先至覆盖。
- QA 断言按「消耗 fixture 的动作最后做」排序；为「去确认」单独 seed 一个保留待确认点。
- URL 同步语义收窄写死进规格：一级入口与收起同步，区段操作不写 URL；`?tab=` 四键降级为锚点 + `anchorNonce` 使同键重复进入也能触发滚动。
- 规格改名走 RENAMED+MODIFIED 新标题整块（同步按内容血缘替换），沿用执行段 41 先例。

## 验证证据

- 隔离环境 Playwright（Edge headless、8100 后端+全新临时 DATA_DIR、dev 独占 3000）：修复后 `TOTAL=46 PASS=46 FAIL=0`、`unexpected_console=[]`；含网络层断言（PATCH body 仅 `{metric, expected_version}`、回滚取消不发 DELETE）。
- 集成检查含实现前失败证据（回退 `14ca91c` 后前 3 项断言 FAIL）。
- 后端 `pytest -q tests` 1355 passed + 1 skipped 全程持平（零后端改动）；tsc/lint/build 0。
- 提交信息 `14ca91c..HEAD` 退出码 0。

## 预防

- 任何「打开时捕获实体」的 Dialog/编辑表单，从设计上就存 id 派生对象，不存对象快照；跨刷新的可提交表单必须绑定基版本并在版本变化时强制失效。
- 同一 distDir 下 dev 与 build 绝不并行；隔离 QA 走「停常驻服务→独占端口→跑完恢复」编排，勿依赖 dev 的 dist 隔离参数。
- 走查脚本断言与 fixture 解耦：每个断言依赖的状态要么单独 seed，要么把破坏性动作排最后。
- 深链键的语义变化（入口→锚点）要在规格里写明「整页导航重置内存态」属保留行为，避免 QA 误判。
