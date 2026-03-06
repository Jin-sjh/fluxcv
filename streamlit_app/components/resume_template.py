"""
Resume Template Component
简历模板渲染组件
"""

import streamlit as st


def render_resume(resume_data: dict, style: str = "modern"):
    """渲染简历"""
    
    if style == "modern":
        render_modern_resume(resume_data)
    else:
        render_classic_resume(resume_data)


def render_modern_resume(data: dict):
    """渲染现代风格简历"""
    
    basic_info = data.get("basic_info", {})
    education = data.get("education", [])
    experiences = data.get("experiences", [])
    skills = data.get("skills", [])
    honors = data.get("honors", [])
    
    # 头部
    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 2rem; text-align: center; border-radius: 0.5rem 0.5rem 0 0;">
        <h1 style="margin: 0; font-size: 2rem;">{basic_info.get('name', '')}</h1>
        <p style="margin: 0.5rem 0 0; opacity: 0.9;">
            {basic_info.get('phone', '')} | {basic_info.get('email', '')}
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # 内容区域
    with st.container(border=True):
        # 教育背景
        if education:
            st.markdown("### 🎓 教育背景")
            for edu in education:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{edu.get('school', '')}**")
                    st.markdown(f"{edu.get('degree', '')} · {edu.get('major', '')}")
                with col2:
                    st.markdown(f"<div style='text-align: right; color: #666;'>{edu.get('time', '')}</div>", unsafe_allow_html=True)
            st.markdown("---")
        
        # 经历
        if experiences:
            st.markdown("### 💼 实习/项目经历")
            for exp in experiences:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{exp.get('company', '')}**")
                    st.markdown(f"*{exp.get('role', '')}*")
                with col2:
                    st.markdown(f"<div style='text-align: right; color: #666;'>{exp.get('time', '')}</div>", unsafe_allow_html=True)
                
                for bullet in exp.get('bullets', []):
                    st.markdown(f"• {bullet}")
                st.markdown("")
            
            st.markdown("---")
        
        # 技能
        if skills:
            st.markdown("### 🛠️ 技能")
            render_skill_pills(skills)
            st.markdown("")
        
        # 荣誉
        if honors:
            st.markdown("### 🏆 荣誉奖项")
            for honor in honors:
                st.markdown(f"• {honor}")


def render_classic_resume(data: dict):
    """渲染经典风格简历"""
    
    basic_info = data.get("basic_info", {})
    education = data.get("education", [])
    experiences = data.get("experiences", [])
    skills = data.get("skills", [])
    honors = data.get("honors", [])
    
    # 头部
    st.markdown(f"""
    <div style="text-align: center; padding: 1.5rem 0; border-bottom: 2px solid #333;">
        <h2 style="margin: 0; font-size: 1.8rem;">{basic_info.get('name', '')}</h2>
        <p style="color: #666; margin: 0.5rem 0;">
            {basic_info.get('phone', '')} | {basic_info.get('email', '')}
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    with st.container(border=True):
        # 教育
        if education:
            st.markdown("**教育背景**")
            for edu in education:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{edu.get('school', '')}** - {edu.get('degree', '')} · {edu.get('major', '')}")
                with col2:
                    st.markdown(f"<div style='text-align: right;'>{edu.get('time', '')}</div>", unsafe_allow_html=True)
            st.markdown("")
        
        # 经历
        if experiences:
            st.markdown("**工作经历**")
            for exp in experiences:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{exp.get('company', '')}** - {exp.get('role', '')}")
                with col2:
                    st.markdown(f"<div style='text-align: right;'>{exp.get('time', '')}</div>", unsafe_allow_html=True)
                
                for bullet in exp.get('bullets', []):
                    st.markdown(f"• {bullet}")
                st.markdown("")
        
        # 技能
        if skills:
            st.markdown("**技能**")
            st.markdown(" | ".join(skills))
        
        # 荣誉
        if honors:
            st.markdown("")
            st.markdown("**荣誉**")
            for honor in honors:
                st.markdown(f"• {honor}")


def render_skill_pills(skills: list):
    """渲染技能药丸标签"""
    colors = [
        ("#dbeafe", "#1d4ed8"),
        ("#dcfce7", "#15803d"),
        ("#fef3c7", "#b45309"),
        ("#fae8ff", "#a21caf"),
        ("#e0e7ff", "#4338ca"),
    ]
    
    pills_html = ""
    for i, skill in enumerate(skills):
        bg_color, text_color = colors[i % len(colors)]
        pills_html += f"""
        <span style="
            background: {bg_color}; 
            color: {text_color}; 
            padding: 0.25rem 0.75rem; 
            border-radius: 1rem; 
            margin: 0.25rem; 
            display: inline-block;
            font-size: 0.85rem;
        ">{skill}</span>
        """
    
    st.markdown(pills_html, unsafe_allow_html=True)


def render_experience_card(exp: dict):
    """渲染经历卡片"""
    with st.container(border=True):
        col1, col2 = st.columns([3, 1])
        
        with col1:
            st.markdown(f"**{exp.get('company', '')}**")
            st.markdown(f"*{exp.get('role', '')}*")
        
        with col2:
            st.markdown(f"<div style='text-align: right; color: #666;'>{exp.get('time', '')}</div>", unsafe_allow_html=True)
        
        for bullet in exp.get('bullets', []):
            st.markdown(f"• {bullet}")
