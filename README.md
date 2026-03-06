# fluxCV (千面CV)

> 千面千变，让每一份投递都精准命中招聘需求

一个 AI 驱动的智能简历助手，帮助应届生通过聊天式访谈挖掘经历，并基于目标 JD 生成高度匹配的个性化简历。

## ✨ 核心功能

### 1. AI 深度访谈 (The Miner)
- 像朋友一样聊天，挖掘用户意想不到的亮点经历
- 自动将口语化描述转化为 STAR 结构化数据
- 支持产品经理、运营、前端开发等岗位方向

### 2. JD 解析与匹配 (The Bridge)
- 智能解析职位描述，提取核心技能要求
- 对比用户经历库，识别能力 Gap
- 启发式追问，帮助用户补充缺失经历

### 3. 千面简历生成 (The Tailor)
- 根据 JD 关键词动态调整经历描述侧重点
- 同一段经历，针对不同岗位呈现不同版本
- 生成 ATS 友好的标准简历格式

## 🛠 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Next.js 14 + TypeScript + Tailwind CSS + Shadcn/ui |
| 后端 | Python + FastAPI + Pydantic |
| AI | OpenAI/Claude API + Instructor |
| 数据库 | Supabase (PostgreSQL) |
| 部署 | Vercel (前端) + Railway (后端) |

## 📁 项目结构

```
fluxCV/
├── docs/                    # 项目文档
│   ├── fluxCV MVP PRD.md
│   ├── fluxCV Tech Stack.md
│   ├── fluxCV UX Wireframes.md
│   ├── Internet Job Taxonomy.md
│   └── fluxCV AI Prompts.md
├── frontend/                # Next.js 前端
│   ├── src/app/            # 页面路由
│   │   ├── page.tsx        # 首页
│   │   ├── chat/           # AI 访谈页面
│   │   ├── resume/         # 简历生成页面
│   │   └── warehouse/      # 元数据仓库
│   └── package.json
└── backend/                 # FastAPI 后端
    ├── main.py             # API 主文件
    ├── requirements.txt    # Python 依赖
    └── .env.example        # 环境变量模板
```

## 🚀 快速开始

### 前端开发

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:3000

### 后端开发

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件，添加你的 API Keys

# 启动服务
python main.py
```

后端运行在 http://localhost:8000

## 📋 功能页面

| 页面 | 路径 | 功能描述 |
|------|------|----------|
| 首页 | `/` | 产品介绍、功能展示、使用流程 |
| AI 访谈 | `/chat` | 聊天式经历挖掘，STAR 结构提取 |
| 简历生成 | `/resume` | JD 粘贴、匹配度分析、简历预览 |
| 元数据仓库 | `/warehouse` | 经历管理、技能标签汇总 |

## ⚙️ 环境变量配置

创建 `backend/.env` 文件：

```env
# OpenAI API Configuration
<<<<<<< HEAD
OPENAI_KEY=your_openai_api_key_here
=======
OPENAI_API_KEY=your_openai_api_key_here
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
OPENAI_BASE_URL=https://api.openai.com/v1

# Supabase Configuration
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_key

# Application Settings
APP_ENV=development
DEBUG=true
```

## 📝 开发计划

- [x] 项目基础架构搭建
- [x] 前端页面开发（首页、AI 访谈、简历生成、仓库）
- [x] 后端 API 框架搭建
- [ ] 接入 OpenAI/Claude API
- [ ] Supabase 数据库集成
- [ ] PDF 导出功能
- [ ] 用户认证系统
- [ ] 部署上线

## 📄 文档

详细的产品设计文档位于 `docs/` 目录：

- **PRD** - 产品需求文档，包含核心业务流程和功能需求
- **Tech Stack** - 技术架构方案和选型理由
- **UX Wireframes** - 交互设计和页面线框图
- **Job Taxonomy** - 互联网岗位标签体系
- **AI Prompts** - AI 提示词设计方案

## 🤝 贡献

欢迎提交 Issue 和 PR！

## 📄 License

MIT License
