"""
<<<<<<< HEAD
fluxCV (千面CV) - AI简历助手
魔搭创空间部署入口文件
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables - before importing backend
# ModelScope will inject environment variables directly
env_path = Path(__file__).parent / "backend" / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # In production (ModelScope), environment variables are set by platform
    load_dotenv()

# Add backend directory to Python path
backend_dir = Path(__file__).parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Import FastAPI application
from backend.app.main import app as fastapi_app

# Configure static file serving - serve Next.js built frontend
frontend_dist = Path(__file__).parent / "frontend" / "dist"

if frontend_dist.exists():
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse
    
    # 挂载 _next 静态资源
    next_static = frontend_dist / "_next"
    if next_static.exists():
        fastapi_app.mount("/_next", StaticFiles(directory=str(next_static)), name="next-static")
    
    # 挂载其他静态资源（favicon等）
    fastapi_app.mount("/static", StaticFiles(directory=str(frontend_dist)), name="static")
    
    # 处理前端路由 - 所有非 API 路由返回 index.html (SPA 支持)
    @fastapi_app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """服务前端 SPA，支持客户端路由"""
        # API 路由由 router 处理，这里只处理前端路由
        if full_path.startswith("api/") or full_path in ["health", "docs", "openapi.json", "redoc"]:
            # 让 FastAPI 的正常路由处理这些
            from fastapi import HTTPException
            raise HTTPException(status_code=404)
        
        # 检查是否是静态文件请求
        file_path = frontend_dist / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        
        # 检查是否是 Next.js 静态导出的页面路由 (如 /onboarding -> onboarding.html)
        html_path = frontend_dist / f"{full_path}.html"
        if html_path.exists():
            return FileResponse(str(html_path))
        
        # 对于所有其他路径，返回 index.html (SPA 路由)
        index_html = frontend_dist / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))
        
        # 如果前端文件不存在，返回提示信息
        return {"message": "fluxCV API is running. Frontend not deployed."}

app = fastapi_app

# 启动服务
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("🚀 fluxCV (千面CV) 正在启动...")
    print("=" * 60)
    print(f"📡 服务地址: http://0.0.0.0:7860")
    print(f"📚 API文档: http://0.0.0.0:7860/docs")
    print(f"🎨 前端界面: http://0.0.0.0:7860/")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=7860,
        log_level="info"
=======
fluxCV (千面CV) - ModelSpace Deployment Entry
千面千变，让每一份投递都精准命中招聘需求
"""

import gradio as gr
import os
import sys

# 添加 backend 到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

# 设置必要的环境变量
os.environ.setdefault('CORS_ORIGINS', '*')

# 导入 FastAPI 应用
from backend.main import app
from fastapi import Request
import uvicorn
import threading
import time

# 启动 FastAPI 服务的线程
def start_api_server():
    """在后台线程中启动 FastAPI 服务"""
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")

# 启动 API 服务器
api_thread = threading.Thread(target=start_api_server, daemon=True)
api_thread.start()

# 等待服务器启动
time.sleep(3)

# ============ Gradio UI ============

def generate_resume(name: str, target_position: str, experience: str) -> str:
    """
    根据用户输入生成简历建议
    """
    if not name or not target_position:
        return "请填写姓名和目标职位！"
    
    prompt = f"""
请为以下求职者提供简历优化建议：

姓名：{name}
目标职位：{target_position}
相关经历：{experience if experience else '暂无'}

请提供：
1. 简历亮点挖掘建议
2. 针对目标职位的优化方向
3. 可能的面试问题准备
"""
    
    return f"""
🎯 **简历优化建议 for {name}**

**目标职位**：{target_position}

---

### 📌 亮点挖掘建议

基于您提供的信息，建议从以下角度突出您的优势：

1. **技能匹配度**：强调与「{target_position}」相关的核心技能
2. **成果量化**：尽量用数据说话（如：提升XX%、完成XX项目）
3. **关键词优化**：根据JD调整简历关键词

### 🚀 优化方向

- 突出与目标职位相关的经历
- 使用 STAR 法则描述项目经验
- 保持简洁，一页纸原则

### 💡 面试准备

针对「{target_position}」，建议准备：
- 自我介绍（1-2分钟版本）
- 3-5个核心项目经历的详细阐述
- 对目标公司和行业的了解

---

*💬 完整功能请访问完整版 fluxCV*
"""

# 创建 Gradio 界面
with gr.Blocks(title="fluxCV - 千面简历助手", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
    # 🎯 fluxCV 千面简历助手
    
    **千面千变，让每一份投递都精准命中招聘需求**
    
    AI 驱动的简历优化助手，帮助您打造完美简历
    """)
    
    with gr.Row():
        with gr.Column():
            name_input = gr.Textbox(
                label="您的姓名",
                placeholder="请输入您的姓名",
                value=""
            )
            position_input = gr.Textbox(
                label="目标职位",
                placeholder="例如：产品经理、Java开发工程师",
                value=""
            )
            experience_input = gr.TextArea(
                label="相关经历（可选）",
                placeholder="简要描述您的工作或项目经历...",
                lines=4,
                value=""
            )
            submit_btn = gr.Button("🚀 生成简历建议", variant="primary")
        
        with gr.Column():
            output = gr.Markdown(
                label="优化建议",
                value="点击左侧按钮生成简历优化建议..."
            )
    
    gr.Markdown("""
    ---
    
    ### ✨ 功能特点
    
    - 🤖 **AI 智能分析** - 深度解析职位需求与简历匹配度
    - 📝 **文案重构** - 将普通经历转化为亮眼成就
    - 🎯 **精准定制** - 针对不同JD定制专属简历
    
    *注：此为演示版本，完整功能包含更多高级特性*
    """)
    
    submit_btn.click(
        fn=generate_resume,
        inputs=[name_input, position_input, experience_input],
        outputs=output
    )

# 启动 Gradio 服务
if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
    )
