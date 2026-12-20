# 任务清单

- [x] T1 后端 Logo 上传与公开读取
  - 新增 `app/modules/logo_upload/service.py`、`app/models/logo_upload.py`、`app/routes/uploads.py`
  - `app/security.py` 增加 `PUBLIC_GET_PATTERNS`；`app/routes/__init__.py`、`app/main.py` 注册路由；`exceptions.py` 增加 `LogoUploadException`
  - `.gitignore` 忽略 `backend/data/uploads/`
  - Verify：`tests/test_logo_upload.py`（上传/魔数/大小/令牌/畸形请求/公开读取/路径校验）
- [x] T2 后端纯文本导出支持学校标签
  - `app/modules/resume_export/source.py`：`tags` 字段标签与教育标题拼接
  - Verify：`tests/test_resume_source.py` 新增 3 个标签用例
- [x] T3 前端学校标签识别与手动覆盖
  - `src/lib/school-tags.ts`；`resume-source.ts` 标签映射；`resume-preview.tsx` 标签渲染；`resume-form-editor.tsx` 标签 chip 编辑
- [x] T4 前端内置 Logo 库、选择弹窗与上传
  - `public/company-logos/*.svg`、`src/lib/company-logos.ts`、`src/components/company-logo-picker.tsx`、`api-client.uploadLogo`、`types.LogoUploadResponse`、表单 Logo 控件
- [x] T5 文档与规格同步
  - 更新 `.viberigor/specs/resume-editor/spec.md`、`.viberigor/specs/resume-export/spec.md`、`backend/API.md`、`项目说明文档.md`、`README.md`
- [x] T6 验证
  - 后端全量测试；前端 lint/tsc/build；隔离数据副本浏览器实测；还原 `frontend/dist` 与停掉 QA 服务
