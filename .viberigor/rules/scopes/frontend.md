# 前端目录规则（`frontend/`）

适用于 `frontend/` 下的全部文件。依据：`frontend/next.config.mjs`、`frontend/components.json`、`frontend/tsconfig.json`、根目录 `.gitignore`、`frontend/.env.example`；前置阶段的 `.viberigor/artifacts/project/context/overview.md`、`baseline.md` 和 `architecture/architecture.md`。

## 构建与部署

- `next.config.mjs` 配置了静态导出：`output: 'export'`，产物目录 `frontend/dist`。不要引入需要 Node 服务端运行时的特性（API Routes、服务端动态渲染、`next/image` 优化等）。
- `frontend/dist` 被提交进仓库（`.gitignore` 注释称供 ModelScope 部署），但现有内容是 `next dev` 的输出，不是可部署的静态导出；实际部署方式待确认（`architecture.md` 待确认问题 2）。
- `npm run build` 和 `npm run dev` 都会改写 `frontend/dist`。在 `src/lib` 恢复（I-001）之前，dist 里有缺失源码的唯一副本：运行这两条命令前先备份 `frontend/dist`，运行后用 `git status frontend/dist` 核对，非有意的改动用备份还原。
- 提交构建产物时单独一次提交，类型用 `build`，如 `build(frontend): 更新 Next.js 构建产物`。
- `next.config.mjs` 设了构建时忽略 ESLint 和 TypeScript 错误，`npm run build` 成功不代表代码无错，另跑 Lint 和类型检查。
- 根 `.gitignore` 的 `lib/` 规则会忽略 `frontend/src/lib/` 下的新文件（I-001）。在 `.gitignore` 修正之前，新增或修改 `src/lib` 下的文件后用 `git status` 确认它们被跟踪，必要时 `git add -f`。

## 后端地址

- api-client 读 `NEXT_PUBLIC_API_URL`，未设置时用 `http://localhost:8000`；只有 `app/resume/page.tsx` 的测试连接读 `NEXT_PUBLIC_API_BASE_URL`，为空时用同源相对路径。`.env.example` 只写了后者（I-007）。新代码统一经 api-client 发请求，不再直接读环境变量拼地址，也不写死 `localhost`。

## 组件与类型

- 基础组件用 shadcn/ui（`new-york` 风格），放在 `src/components/ui/`，别名 `@/components/ui`；工具函数在 `@/lib/utils`，图标用 `lucide-react`。
- `profile-panel-old.tsx`、`profile-panel-backup.tsx`、`profile-panel-test.tsx` 是未被引用的残留文件，有语法错误；不要引用、不要在其上开发。
- 前后端共享的数据结构定义在 `src/types/`（以 `index.ts` 为准，`api.ts`、`models.ts` 只做再导出），与 `backend/app/models/` 手工保持一致。

## 验证

| 改了 | 跑 | 判定 |
|---|---|---|
| `frontend/` 下的源码 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit` | 两者目前都有已知失败（见 `baseline.md`）。不得新增错误：比较改动前后的错误数，并确认改动的文件没有新出现的错误 |
| 页面、构建配置或依赖 | 再加 `cd frontend && npm run build`（先按上文备份 `frontend/dist`） | I-001 修复前构建必然失败，失败原因只能是缺少 `@/lib/*` |
