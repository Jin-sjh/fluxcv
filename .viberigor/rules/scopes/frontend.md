# 前端目录规则（`frontend/`）

适用于 `frontend/` 下的全部文件。依据：`frontend/next.config.mjs`、`frontend/components.json`、`frontend/tsconfig.json`、根目录 `.gitignore`、`frontend/.env.example`；前置阶段的 `.viberigor/artifacts/project/context/overview.md`、`baseline.md` 和 `architecture/architecture.md`。

## 构建与部署

- `next.config.mjs` 配置了静态导出：`output: 'export'`，产物目录 `frontend/dist`。不要引入需要 Node 服务端运行时的特性（API Routes、服务端动态渲染、`next/image` 优化等）。
- `frontend/dist` 是构建产物，已被 `.gitignore` 忽略且不再入库；生产部署由 `deploy/caddy/Dockerfile` 在 Caddy 镜像内用空 `NEXT_PUBLIC_API_URL` 构建静态导出，本地静态托管前执行 `npm run build`。**不要提交 `dist`**；旧克隆若仍跟踪该目录，按新规则移除索引。
- `npm run build` 和 `npm run dev` 都写 `frontend/dist`，不要同时运行；构建失败排查时注意 `dev` 与 `build` 互踩的历史问题。构建产物不需还原或单独提交。
- Next 16 无 `next lint`，`npm run lint` 运行 `eslint .`（ESLint 9 扁平配置 `eslint.config.mjs`）；`next.config.mjs` 仍忽略构建时 TypeScript 错误，`npm run build` 成功不代表类型或 Lint 无误，必须另跑 `npx tsc --noEmit` 和 `npm run lint`。
- `frontend/src/lib/` 的 `storage.ts` 只保留当前用户读写，`api-client.ts` 已按保留接口精简；以它们的当前实现和 `types/index.ts` 为准设计新功能。

## 后端地址

- 后端地址只用 `NEXT_PUBLIC_API_URL`，由 `api-base.ts` 的 `resolveApiBase` 解析：变量未设置（undefined）时默认 `http://localhost:8000`；显式空字符串（`NEXT_PUBLIC_API_URL=`）表示同源相对路径（`/api/...`、`/uploads/...`，生产镜像即此模式）；其他值去掉末尾斜杠作为绝对地址。新代码不再直接读环境变量拼地址，也不写死 `localhost`；单元测试见 `src/lib/api-base.test.ts`。

## 组件与类型

- 基础组件用 shadcn/ui（`new-york` 风格），放在 `src/components/ui/`，别名 `@/components/ui`；工具函数在 `@/lib/utils`，图标用 `lucide-react`。
- 前后端共享的数据结构定义在 `src/types/`（以 `index.ts` 为准），与 `backend/app/models/` 手工保持一致。

## 验证

| 改了 | 跑 | 判定 |
|---|---|---|
| `frontend/` 下的源码 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit` | 两者都应 0 错误（Lint 不应有警告）；有错误即不通过 |
| 页面、构建配置或依赖 | 再加 `cd frontend && npm run build` | 应当通过；它不检查类型和 Lint；`frontend/dist` 为忽略产物，无需还原 |
