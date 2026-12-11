# 前端目录规则（`frontend/`）

适用于 `frontend/` 下的全部文件。依据：`frontend/next.config.mjs`、`frontend/components.json`、根目录 `.gitignore`、`frontend/.env.example`。

## 构建与部署

- Next.js 14 使用静态导出：`output: 'export'`，产物目录 `frontend/dist`。不要引入需要 Node 服务端运行时的特性（API Routes、服务端动态渲染、`next/image` 优化等）。
- `frontend/dist` 有意提交进仓库，供 ModelScope 部署（见 `.gitignore` 的注释）。改动源码后是否同步提交构建产物由任务决定；提交构建产物时单独一次提交，类型用 `build`，如 `build(frontend): 更新 Next.js 构建产物`。
- `next.config.mjs` 设了构建时忽略 ESLint 和 TypeScript 错误，`npm run build` 成功不代表代码无错。改动后另跑 `npm run lint` 和 `npx tsc --noEmit`。
- 后端地址取 `NEXT_PUBLIC_API_BASE_URL`；为空时用同源相对路径（ModelScope 部署时前后端同源）。不要在代码里写死 `localhost`。

## 组件

- 基础组件用 shadcn/ui（`new-york` 风格），放在 `src/components/ui/`，别名 `@/components/ui`；工具函数在 `@/lib/utils`，图标用 `lucide-react`。
- 前后端共享的数据结构定义在 `src/types/`，与 `backend/app/models/` 保持一致。

## 验证

| 改了 | 跑 |
|---|---|
| `frontend/` 下的源码 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit` |
| 页面、构建配置或依赖 | 再加 `cd frontend && npm run build` |
