"""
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
    )
