# 简历排版样式优化：学校等级标签与公司官方 Logo

## 背景
用户要求优化简历编辑页的排版与样式：
1. 教育经历的学校根据情况显示 985、211、双一流、QS 等等级标签。
2. 条目组织当前的品牌色单字徽标过于简单，优化为使用公司官方 Logo 图标，并提供本地上传与辅助选择功能。

## 目标
- 教育条目按学校名称自动识别并显示等级标签（985 / 211 / 双一流 / QS 档位，QS 为可选标签）；支持 `@[tags](...)` 与表单标签按钮手动覆盖，结果一致时回退自动模式。
- 表单为含学校/组织/项目的条目提供 Logo 控件：内置本地常见公司 Logo 库（可搜索、点选）、上传本地图片（后端存储）、清除 Logo。
- Logo 写入既有 `logo` 字段，预览既有 `img` 渲染逻辑直接生效，保持源码兼容。

## 范围
- 前端：`school-tags.ts`、`company-logos.ts`、`company-logo-picker.tsx`、`resume-form-editor.tsx`、`resume-preview.tsx`、`api-client.ts`、`types/index.ts`、`public/company-logos/*.svg`。
- 后端：`POST /api/uploads/logos`、`GET /uploads/logos/{filename}`、`security.py` 公开路径正则、`exceptions.py`、Logo 存储服务与模型、`resume_export/source.py` 纯文本导出包含学校标签。
- 测试与文档：后端单测、规格、API 文档、项目说明与 README。

## 非目标
- 不自动修改/写入用户源码的 `tags` 字段（自动识别仅前端显示时计算）。
- 不引入外部 Logo CDN 或联网抓取（内置 Logo 为本地静态 SVG）。
- 不做 Logo 图片裁剪编辑、删除已上传文件、多用户隔离存储配额。
- 不支持 SVG 上传（避免脚本风险）。

## 验收
- 南京大学显示 `985`、`211`、`双一流`、`QS Top 200`；东南大学显示 `985`、`211`、`双一流`、`QS Top 500`；未命中的标签（如 QS）不显示；未收录学校不显示标签。
- 手动取消或新增标签会写入 `@[tags]`，预览即时变化；「恢复自动识别」移除该字段。
- 字节跳动条目可从弹窗选择内置 Logo 写入 `/company-logos/bytedance.svg`；可上传 ≤2MB 的 PNG/JPEG/WebP/GIF，返回绝对 URL 写入 `logo` 并立即显示。
- 上传 SVG/文本或超限文件被后端拒绝且不写文件；无令牌上传返回 401；公开读取只放行随机 Logo 文件名。
- 纯文本导出教育条目输出 `学校[标签] · 专业（学位）｜时间`，不出现 `标签：...` 拼接字段。
