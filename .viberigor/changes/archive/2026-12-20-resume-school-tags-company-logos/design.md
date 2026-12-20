# 设计

## 1. 学校等级标签

### 数据与识别（前端）
- 新增 `frontend/src/lib/school-tags.ts`，内置名单：
  - 985：39 所。
  - 211：教育部“211 工程”学校名单，并补入 `中国石油大学(北京/华东)`、`中国地质大学(北京/武汉)` 等校区写法；旧名通过别名映射（第二/第四军医大学、国防科学技术大学）。
  - 双一流：教育部第二轮 147 所名单（`上海体育学院` 归并到现名 `上海体育大学`）。
  - QS：2026 QS 世界大学排名中国内地前 500（33 所），档位为 `QS Top 50`（5 所）、`QS Top 200`（4 所）、`QS Top 500`（24 所）；QS 为可选标签，未上榜不显示。
- 归一化：去空白、全角括号转半角、小写；匹配顺序为别名 → 精确校名 → 最长校名包含（支持“北京大学 计算机学院”等写法）。标签固定顺序：985 → 211 → 双一流 → QS 档位。
- 只读计算：`resolveSchoolTags(school)` 仅在预览与表单渲染时计算，不写回源码/快照。

### 手动覆盖与导出
- 教育条目显式非空 `@[tags](值)` 时整体覆盖自动识别；值用 `、,，/|;；` 分隔。预览渲染为主题色描边小标签，位于学校名之后。
- 表单教育条目显示全部预设标签 chip（985、211、双一流、QS 三档）与手动附加的自定义标签；点击切换写入/移除 `tags` 字段；结果与自动识别一致时移除 `tags` 字段回到自动；提供「恢复自动识别」；只读快照禁用。
- 后端 `source.py`：`FIELD_LABELS` 增加 `tags`；纯文本导出教育标题为 `学校[985/211/...] · 专业（学位）｜时间`，学校为空或无 `tags` 时保持旧格式；`tags` 不再作为额外的 `标签：值` 输出。

## 2. 内置公司 Logo 库
- 新增 `frontend/src/lib/company-logos.ts` 与 `frontend/public/company-logos/*.svg`（24 个常见品牌/产品，使用各公司官方标志的静态 SVG；单色图形来自 Simple Icons，彩色官方标志来自 Wikimedia Commons 等公开资源）。
- 选择弹窗 `company-logo-picker.tsx`：Radix Dialog + 搜索框 + 网格；按名称/别名大小写不敏感搜索；当前条目组织/学校/项目名命中内置库时把对应公司排在前面；点击后把相对路径 `/company-logos/<slug>.svg` 写入条目 `logo` 字段并关闭弹窗。
- 预览保持既有逻辑：`logo` 字段（http/https 或站内 `/` 路径）优先于品牌色单字徽标与矢量回退图标；加载失败隐藏图片并保留回退显示。

## 3. 上传 Logo 与后端存储

### 接口
- `POST /api/uploads/logos`（管理令牌）：`multipart/form-data`，字段 `file`；读取至多 `MAX_LOGO_BYTES + 1`，服务层按魔数判断 PNG/JPEG/WebP/GIF 并限制 2MB；随机文件名 `uuid4().hex.<ext>` 保存到 `DATA_DIR/uploads/logos/`；返回 `{"url": "<BACKEND_URL>/uploads/logos/<filename>"}`，确保前端跨端口可直接用于 `<img>`。错误码：401 `UNAUTHORIZED`、422 `INVALID_IMAGE`、413 `LOGO_TOO_LARGE`（`details.max_bytes`）。
- `GET /uploads/logos/{filename}`（公开）：无令牌读取；`security.py` 增加 `PUBLIC_GET_PATTERNS`，仅放行 `^/uploads/logos/[0-9a-f]{32}\.(png|jpg|webp|gif)$` 的 GET 请求；路由再次校验文件名与文件存在（否则 404）；`FileResponse` 返回正确 MIME、`Cache-Control: immutable`、`X-Content-Type-Options: nosniff`。
- 上传文件是运行时数据，`backend/data/uploads/` 加入 `.gitignore`。

### 安全考虑
- 不信任客户端 `Content-Type`，拒绝 SVG/HTML/文本，防止脚本内容被托管；随机 32 位十六进制文件名不可枚举；公开路径正则限定，其余 `/uploads/...` 仍返回 401；网关在任何解析前拒绝无令牌上传。
- 前端在弹窗内校验 2MB 上限；失败显示错误且不写入 `logo` 字段。

## 4. 前端接入
- `api-client.ts` 新增 `uploadLogo(file)`：使用 `fetch` + `FormData`，只附管理令牌头，不设置 JSON `Content-Type`，错误复用 `toAPIError`。
- `types/index.ts` 新增 `LogoUploadResponse`。
- `resume-form-editor.tsx` 为含 `school`/`organization`/`project` 的条目渲染标签与 Logo 控件，更新通过既有 `updateEntry` 回写文档/源码；`logo` 与 `tags` 仍在通用字段列表可见，允许直接编辑 URL 或自定义标签。

## 决策与权衡
- Logo 存储采用后端上传接口（用户担心内嵌 data URL 体积大）：代价是跨端口绝对 URL 与运行目录，换取源码/快照更轻、可缓存、导出稳定。
- 学校标签名单内置双端不同步：自动识别只在前端，纯文本导出仅输出显式 `tags` 字段，避免在 Python 重复维护 147 所名单。
- QS 采用档位而非具体名次：数据来自 2026 QS 前 500，档位更稳定且满足用户“不是必填，可以提供”。
