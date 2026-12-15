# fluxCV API密钥加密与部署修复说明

## 修复内容总结

### 1. 前端API密钥加密处理 ✅

#### 问题
- API密钥以明文形式存储在localStorage中
- 在UI中仅通过简单的星号遮挡显示
- 存在安全风险

#### 解决方案
创建了加密工具库 `frontend/src/lib/crypto.ts`，实现：

**加密功能**
- 使用浏览器内置的 Web Crypto API
- 采用 AES-GCM 256位加密算法
- 使用 PBKDF2 密钥派生，100000次迭代
- 每次加密生成随机IV，确保安全性

**混淆显示**
- `maskString()`: 只显示密钥前4位和后4位，中间用星号替换
- 例如：`sk-abc123...xyz789` → `sk-a********xyz9`

**使用方式**
```typescript
// 存储时加密
const encrypted = await encryptString(apiKey);
localStorage.setItem('config', JSON.stringify({ apiKey: encrypted }));

// 读取时解密
const stored = localStorage.getItem('config');
const decrypted = await decryptString(stored.apiKey);

// UI显示时混淆
const displayed = maskString(decrypted); // "sk-ab********xyz9"
```

#### 修改的文件
1. **新建**: `frontend/src/lib/crypto.ts` - 加密工具库
2. **修改**: `frontend/src/hooks/useModelConfig.ts` 
   - `loadConfig()`: 自动解密存储的密钥并以混淆格式显示
   - `saveConfig()`: 新密钥自动加密后存储

### 2. 部署环境变量修复 ✅

#### 问题1: 环境变量命名不一致
- 开发环境使用: `FLUXCV_API_KEY`, `FLUXCV_BASE_URL`
- ModelScope部署使用: `OPENAI_KEY`, `OPENAI_BASE_URL`
- 示例文件使用: `OPENAI_KEY` 或 `OPENAI_API_KEY`（不一致）

#### 解决方案
统一环境变量命名：

**开发环境** (backend/.env)
```env
FLUXCV_API_KEY=your_key_here
FLUXCV_BASE_URL=https://api.openai.com/v1
DEFAULT_MODEL=gpt-4o-mini
INSTRUCTOR_MODEL=gpt-4o-mini
```

**ModelScope部署** (modelscope_repo/backend/.env)
```env
OPENAI_KEY=your_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
DEFAULT_MODEL=gpt-4o-mini
INSTRUCTOR_MODEL=gpt-4o-mini
```

注意：
- ModelScope部署的main.py使用 `os.getenv("OPENAI_KEY")`
- 已修正 `.env` 文件从 `OPENAI_API_KEY` 改为 `OPENAI_KEY`

#### 问题2: 前端API调用失败
- ModelScope部署时前后端在同一域名下
- 需要使用相对路径调用API

#### 解决方案
创建了 `modelscope_repo/frontend/.env` 文件：
```env
# 后端的公开地址（构建时写入产物，修改后需重新构建前端）
NEXT_PUBLIC_API_URL=https://<后端公开地址>
```

#### 问题3: CORS配置不完整
- 缺少ModelScope域名的CORS配置

#### 解决方案
更新 `modelscope_repo/backend/.env`:
```env
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,https://*.modelscope.cn,https://qoder.com,https://aicoding.aicoding-agent
```

### 3. 修改文件清单

#### 新建文件
1. `frontend/src/lib/crypto.ts` - 加密工具库
2. `modelscope_repo/frontend/.env` - ModelScope前端环境配置

#### 修改文件
1. `frontend/src/hooks/useModelConfig.ts` - 加密存储和解密读取
2. `modelscope_repo/backend/.env` - 修正环境变量名称和CORS
3. `backend/.env.example` - 更新为FLUXCV_前缀和添加模型配置
4. `modelscope_repo/backend/.env.example` - 添加注释说明和模型配置

## 部署检查清单

### ModelScope部署前检查

1. **环境变量** ✅
   - [ ] 确认 `OPENAI_KEY` 已设置（不是 OPENAI_API_KEY）
   - [ ] 确认 `OPENAI_BASE_URL` 正确
   - [ ] 确认 `DEFAULT_MODEL` 和 `INSTRUCTOR_MODEL` 已配置
   - [ ] 确认 `CORS_ORIGINS` 包含ModelScope域名

2. **前端配置** ✅
   - [ ] `modelscope_repo/frontend/.env` 中 `NEXT_PUBLIC_API_URL` 为后端的公开地址（不再使用 `NEXT_PUBLIC_API_BASE_URL`）
   - [ ] 后端 `.env` 中已设置 `FLUXCV_ADMIN_TOKEN`，先部署后端，再部署前端
   - [ ] 前端已构建：`cd frontend && npm run build`
   - [ ] 构建输出在 `frontend/dist` 目录

3. **后端配置** ✅
   - [ ] `modelscope_repo/backend/.env` 变量名正确
   - [ ] 依赖已安装：`pip install -r requirements.txt`

4. **启动服务** ✅
   ```bash
   python app.py
   ```
   - 服务地址: http://0.0.0.0:7860
   - API文档: http://0.0.0.0:7860/docs
   - 前端界面: http://0.0.0.0:7860/

## 安全说明

### API密钥加密机制

1. **存储安全**
   - 密钥使用AES-GCM加密后存储在localStorage
   - 加密密钥由PBKDF2派生，100000次迭代
   - 每次加密使用不同的随机IV

2. **显示安全**
   - UI中只显示混淆后的密钥格式
   - 用户可以通过"眼睛"按钮临时查看完整密钥
   - 复制功能复制的是解密后的真实密钥

3. **传输安全**
   - API调用时使用解密后的真实密钥
   - 通过HTTPS加密传输
   - 不在网络请求中暴露密钥

### 最佳实践建议

1. **生产环境**
   - 使用环境变量管理敏感信息
   - 启用HTTPS
   - 定期轮换API密钥

2. **开发环境**
   - 不要提交 `.env` 文件到版本控制
   - 使用 `.env.example` 作为模板
   - 团队成员各自维护本地 `.env`

## 测试验证

### 本地开发测试
```bash
# 后端
cd backend
python main.py

# 前端
cd frontend
npm run dev
```

### ModelScope部署测试
```bash
# 构建前端
cd frontend
npm run build

# 启动服务
cd ..
python app.py
```

访问 http://localhost:7860 验证：
1. API配置对话框正常打开
2. API密钥显示为混淆格式
3. 保存配置后刷新页面，密钥仍显示为混淆格式
4. 测试连接功能正常工作

## 故障排查

### 问题1: API调用失败 "Network Error"
**检查**:
- 前端 `NEXT_PUBLIC_API_URL` 是否指向后端的公开地址（不能为空，也不能是 localhost）
- 后端是否正常启动
- 浏览器控制台是否有CORS错误

### 问题2: 环境变量未生效
**检查**:
- `.env` 文件是否在正确位置
- 环境变量名称是否正确（OPENAI_KEY vs OPENAI_API_KEY）
- 是否需要重启服务

### 问题3: API密钥加解密失败
**检查**:
- 浏览器是否支持 Web Crypto API
- localStorage是否被清除
- 控制台是否有加密相关错误

## 技术栈

- **加密**: Web Crypto API (AES-GCM, PBKDF2)
- **前端**: Next.js, TypeScript, React
- **后端**: FastAPI, Python
- **部署**: ModelScope (FastAPI + Next.js static files)
