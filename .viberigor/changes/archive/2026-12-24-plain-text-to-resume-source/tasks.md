# Tasks

## 1. 纯文本→源码转换纯函数

- [x] 1.1 新增 `convertPlainTextToResumeSource` 与失败测试
  - Files: `frontend/src/lib/plain-text-to-source.ts`、`frontend/src/lib/plain-text-to-source.test.ts`
  - Steps: 先写测试断言源码格式恒等、NFKC 归一化、错位基本信息归位、中文模块标题映射、教育/经历抬头拆字段、PDF 折行合并、要点转 `- `、非空白文字保留与括号转义往返；先建空导出让测试以断言失败方式失败，再实现纯函数
  - Verify: `cd frontend && npx tsc --noEmit && npm run lint`，并运行 `node --experimental-strip-types` 或等价脚本执行 `plain-text-to-source.test.ts` 的全部断言（含两份真实纯文本样本）；`npx tsc --noEmit` 0 错、`npm run lint` 0 错、断言全过

## 2. 编辑器加载分支

- [x] 2.1 在 `resume-editor.tsx` 加载时调用转换且不自动保存
  - Files: `frontend/src/app/workspace/resume-editor.tsx`
  - Steps: 在 `load()` 内对 `source.content` 调用 `convertPlainTextToResumeSource`，把转换结果用于 `setSourceText` 与 `setDoc(parseResumeSource(...))`，`setSavedContent` 仍为后端原文；写测试断言未保存不发 `PUT`、保存后写回转换后源码
  - Verify: `cd frontend && npx tsc --noEmit && npm run lint && npm run build`；随后按前端目录规则还原 `frontend/dist`；端到端检查（见 3.1）

## 3. 集成检查

- [x] 3.1 纯文本简历主路径端到端验证
  - Files: 本需求目录 `verification.md`
  - Steps: 用真实纯文本简历样本在隔离环境打开编辑页，核对编辑模式语义表单、源码模式转换结果、未保存无 `PUT`、点保存后 `GET .../source` 与 `export?format=markup` 返回源码格式、刷新后仍结构化；再核对源码简历与只读快照回归
  - Verify: 端到端检查脚本/浏览器断言全部通过，0 pageerror、0 console warning/error，逐条覆盖 proposal 的 6 条验收条件
