"""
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
    )
