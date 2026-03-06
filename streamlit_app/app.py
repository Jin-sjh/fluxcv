"""
fluxCV Streamlit Application
AI-powered Resume Assistant - 千面千变，精准命中每一份机会

Main entry point with page navigation
"""

import streamlit as st
import os
from dotenv import load_dotenv

load_dotenv()

from utils.session_state import init_session_state
from components.user_selector import render_user_sidebar

st.set_page_config(
    page_title="fluxCV - AI简历助手",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

init_session_state()

st.markdown("""
<style>
    .main-header {
        text-align: center;
        padding: 2rem 0;
    }
    .feature-card {
        padding: 1.5rem;
        border-radius: 0.5rem;
        background: white;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .step-card {
        display: flex;
        align-items: flex-start;
        gap: 1rem;
        padding: 1rem;
    }
    .step-number {
        width: 3rem;
        height: 3rem;
        border-radius: 50%;
        background: #2563EB;
        color: white;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: bold;
        flex-shrink: 0;
    }
    div.stButton > button:first-child {
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)

def main():
    # 侧边栏 - 用户选择
    with st.sidebar:
        render_user_sidebar()
    
    # Custom CSS
    st.markdown("""
    <style>
    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Header
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("""
        <div style="text-align: center; padding: 2rem 0;">
            <h1 style="font-size: 3rem; margin-bottom: 0.5rem;">
                ✨ fluxCV
            </h1>
            <p style="font-size: 1.5rem; color: #666;">
                千面千变 · 精准命中
            </p>
        </div>
        """, unsafe_allow_html=True)
    
    # Hero Section
    st.markdown("""
    <div style="text-align: center; padding: 1rem;">
        <span style="background: #dbeafe; color: #1d4ed8; padding: 0.5rem 1rem; border-radius: 2rem; font-size: 0.9rem;">
            🤖 AI 驱动的智能简历助手
        </span>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div style="text-align: center; padding: 2rem 0 3rem;">
        <h2 style="font-size: 2.5rem; margin-bottom: 1rem;">
            让每一份投递都<span style="color: #2563EB;">精准命中</span>
        </h2>
        <p style="font-size: 1.1rem; color: #666; max-width: 600px; margin: 0 auto;">
            通过 AI 深度挖掘你的经历，建立全能元数据仓库，<br>
            基于目标 JD 生成高度匹配的个性化简历
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Action Buttons
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        pass
    with col2:
        if st.button("🚀 开始 AI 访谈", use_container_width=True, type="primary"):
            st.switch_page("pages/02_📝_信息录入.py")
    with col3:
        if st.button("📋 生成简历", use_container_width=True):
            st.switch_page("pages/03_📋_JD录入.py")
    with col4:
        pass
    
    st.markdown("---")
    
    # Features Section
    st.markdown("### 🎯 三大核心能力")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        <div class="feature-card">
            <h3 style="color: #2563EB;">💬 AI 深度访谈</h3>
            <p style="color: #666;">
                像朋友一样聊天，挖掘你意想不到的亮点经历，<br>
                自动转化为 STAR 结构
            </p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="feature-card">
            <h3 style="color: #ea580c;">🎯 JD 精准匹配</h3>
            <p style="color: #666;">
                智能解析职位描述，发现能力 Gap，<br>
                启发式追问帮你补齐短板
            </p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="feature-card">
            <h3 style="color: #16a34a;">📄 千面简历生成</h3>
            <p style="color: #666;">
                同一段经历，根据不同 JD 自动调整侧重点，<br>
                生成 ATS 友好简历
            </p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Workflow Section
    st.markdown("### 📋 使用流程")
    
    steps = [
        ("1️⃣", "填写基本信息", "录入你的教育背景、项目经历、荣誉奖项等基础信息"),
        ("2️⃣", "选择意向岗位", "产品、运营、开发，AI 会调整对应的面试官人设"),
        ("3️⃣", "聊天式挖掘", "像和朋友聊天一样，深度挖掘你的经历亮点"),
        ("4️⃣", "建立元数据仓库", "AI 自动将经历转化为 STAR 结构并标签化存储"),
        ("5️⃣", "投喂目标 JD", "粘贴你想投递的职位描述"),
        ("6️⃣", "生成匹配简历", "AI 根据 JD 关键词动态调整，生成高匹配度简历"),
    ]
    
    for i, (emoji, title, desc) in enumerate(steps):
        col_icon, col_text = st.columns([1, 5])
        with col_icon:
            st.markdown(f"""
            <div style="
                width: 3.5rem; 
                height: 3.5rem; 
                background: linear-gradient(135deg, #2563EB, #7c3aed); 
                border-radius: 1rem; 
                display: flex; 
                align-items: center; 
                justify-content: center;
                font-size: 1.5rem;
            ">
                {emoji}
            </div>
            """, unsafe_allow_html=True)
        with col_text:
            st.markdown(f"""
            <div style="padding: 0.5rem 0;">
                <h4 style="margin: 0 0 0.25rem;">{title}</h4>
                <p style="color: #666; margin: 0;">{desc}</p>
            </div>
            """, unsafe_allow_html=True)
        if i < len(steps) - 1:
            st.markdown("<div style='margin-left: 2rem; padding-left: 1rem; border-left: 2px solid #e5e7eb;'>", unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Footer
    st.markdown("""
    <div style="text-align: center; padding: 2rem 0; color: #666;">
        <p>fluxCV (千面CV) - 让每一份投递都精准命中 🎯</p>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
