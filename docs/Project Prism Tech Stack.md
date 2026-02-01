# **fluxCV (千面CV) \- MVP 技术栈与架构方案**

| 版本 | 日期 | 状态 | 核心架构 |
| :---- | :---- | :---- | :---- |
| v1.0 | 2023-10-XX | Draft | Next.js \+ FastAPI \+ Supabase |

## **1\. 架构总览 (High-Level Architecture)**

我们采用 **前后端分离** 架构，前端负责极致的交互体验（Chat & Preview），后端作为 "AI 大脑" 负责逻辑处理和 PDF 生成。

graph TD  
    User\[用户 (Browser)\] \-- HTTPS/WebSocket \--\> FE\[前端 (Next.js)\]  
      
    subgraph Frontend  
    FE \--\> Auth\[Auth (Clerk/Supabase)\]  
    FE \--\> State\[状态管理 (Zustand)\]  
    end  
      
    FE \-- REST API \--\> BE\[后端 (Python FastAPI)\]  
      
    subgraph Backend "AI Brain"  
    BE \--\> Prompt\[Prompt Manager\]  
    BE \--\> Validator\[Pydantic (数据校验)\]  
    BE \--\> PDF\[PDF Engine (Playwright)\]  
    end  
      
    BE \-- JSON Mode \--\> LLM\[大模型 API (OpenAI/Claude)\]  
    BE \-- Read/Write \--\> DB\[(数据库 \- PostgreSQL/Supabase)\]

## **2\. 前端栈 (Frontend Stack) \- "极致交互"**

**核心选择：Next.js \+ Tailwind CSS**

* **理由：** 我们的应用包含两个极其复杂的界面——P1 的聊天流（需要流畅动画）和 P2 的简历预览（需要精准布局）。Next.js 生态最完善。

| 组件 | 选型 | 理由 |
| :---- | :---- | :---- |
| **框架** | **Next.js 14 (App Router)** | React 的最佳实践，支持服务端渲染 (SSR)，利于 SEO（为了后期增长）。 |
| **样式库** | **Tailwind CSS \+ Shadcn/ui** | 极速构建 UI。Shadcn 提供了高质量的现成组件（Dialog, Card, Input），非常适合我们的 MVP 风格。 |
| **动画** | **Framer Motion** | 必选。用于实现聊天气泡的“打字机效果”和“弹出”动效，提供沉浸感。 |
| **状态管理** | **Zustand** | 比 Redux 轻量得多。我们需要全局管理 UserProfile（元数据仓库）的状态。 |
| **PDF 预览** | **iframe / HTML** | 直接用 HTML+CSS 渲染简历预览，这是最简单的。只有在下载时才生成 PDF。 |

## **3\. 后端栈 (Backend Stack) \- "AI 大脑"**

**核心选择：Python (FastAPI)**

* **理由：** 虽然 Node.js 也能做，但在处理 AI 结构化数据（JSON）时，Python 的 Pydantic 是无敌的。我们需要 AI 严格输出符合 Schema 的简历数据，Python 生态对此支持最好。

| 组件 | 选型 | 理由 |
| :---- | :---- | :---- |
| **API 框架** | **FastAPI** | 现代、高性能、原生支持异步（Async），完美契合 AI 的流式输出（Streaming）。 |
| **AI 交互** | **OpenAI SDK \+ Instructor** | **关键点：** 使用 Instructor 库配合 Pydantic。它能强制 LLM 100% 输出符合格式的 JSON，防止简历数据错乱。 |
| **数据校验** | **Pydantic** | 定义 Experience 和 Resume 的严格数据模型。 |
| **PDF 生成** | **Playwright (Python版)** | **这是个坑点，别用 ReportLab。** 最好的方案是用 Playwright 启动一个无头浏览器，把前端渲染好的 HTML "截图" 成 PDF。这样保证“所见即所得”。 |

## **4\. 数据与基础设施 (Data & Infra)**

**核心选择：Supabase (BaaS)**

* **理由：** MVP 阶段不要自己搭建数据库和鉴权系统。Supabase 提供了 Postgres 数据库 \+ 身份验证 \+ 向量存储（后期做 RAG 用），开箱即用。

| 组件 | 选型 | 理由 |
| :---- | :---- | :---- |
| **数据库** | **PostgreSQL (Supabase)** | 关系型数据库，但利用 JSONB 列存储用户的“元数据仓库”，既有结构又灵活。 |
| **身份验证** | **Supabase Auth** | 支持邮箱、Google 一键登录。 |
| **部署** | **Vercel (前端) \+ Railway (后端)** | 自动化部署，成本极低（MVP 阶段甚至免费）。 |

## **5\. 核心难点解决方案 (Technical Spotlights)**

### **5.1 如何保证 AI 输出的简历格式不乱？(Structured Output)**

这是本产品的技术核心。我们不能让 AI 随便说话，必须限制它。

* **技术方案：**  
  使用 Pydantic 定义模型：  
  class StarExperience(BaseModel):  
      situation: str  
      task: str  
      action: str  
      result: str  
      tags: List\[str\]

  \# 调用 LLM 时强制使用该结构  
  response \= client.chat.completions.create(  
      model="gpt-4",  
      response\_model=StarExperience, \# Instructor 库的魔法  
      messages=\[...\]  
  )

### **5.2 如何实现“打字机”般的流畅聊天？(Streaming)**

* **技术方案：**  
  1. 后端 FastAPI 使用 StreamingResponse。  
  2. 前端使用 EventSource 或 fetch 的 reader 模式读取流。  
  3. 即时将 token 渲染在屏幕上，而不是等一整句话生成完再显示。

### **5.3 PDF 导出如何不走样？**

* **技术方案：**  
  1. 前端开发一个专门的路由 /resume/print/\[id\]，这个页面只有简历 HTML，没有杂乱的 UI。  
  2. 用户点击下载时，后端调用 Playwright 访问这个隐藏路由。  
  3. page.pdf({ format: 'A4', printBackground: true })。  
  4. 返回二进制流给用户下载。

## **6\. MVP 开发路线图 (Roadmap)**

1. **Week 1: 脚手架与基础设施**  
   * 初始化 Next.js 和 FastAPI 项目。  
   * 配置 Supabase Auth。  
   * 打通 前端 \-\> 后端 \-\> OpenAI 的 Hello World 链路。  
2. **Week 2: 核心功能开发 (The Miner)**  
   * 实现 Chat 界面 UI。  
   * 编写 Agent A 的 Prompt 和 Pydantic 模型。  
   * 实现“经历入库”逻辑 (JSON 存入 DB)。  
3. **Week 3: 生成引擎开发 (The Tailor)**  
   * 实现 JD 解析逻辑。  
   * 编写 Agent B 的 Prompt。  
   * 实现“启发式 Gap 弹窗”的前后端交互。  
4. **Week 4: PDF 渲染与集成测试**  
   * 用 Tailwind 写死一个标准的 A4 简历模板。  
   * 接入 Playwright 导出 PDF。  
   * 全流程跑通测试。