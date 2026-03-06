"""
UI Components for fluxCV
可复用的 UI 组件
"""

import streamlit as st


def render_step_indicator(steps: list, current_step: int):
    """渲染步骤指示器"""
    cols = st.columns(len(steps))
    for i, (col, step) in enumerate(zip(cols, steps)):
        icon = step.get("icon", "📋")
        title = step.get("title", f"步骤 {i+1}")
        
        with col:
            if i < current_step:
                st.markdown(f"""
                <div style="text-align: center; padding: 0.5rem; background: #dcfce7; border-radius: 0.5rem;">
                    <div style="font-size: 1.5rem;">✅</div>
                    <div style="font-size: 0.8rem; color: #166534;">{title}</div>
                </div>
                """, unsafe_allow_html=True)
            elif i == current_step:
                st.markdown(f"""
                <div style="text-align: center; padding: 0.5rem; background: #dbeafe; border-radius: 0.5rem; border: 2px solid #2563EB;">
                    <div style="font-size: 1.5rem;">{icon}</div>
                    <div style="font-size: 0.8rem; color: #1d4ed8; font-weight: bold;">{title}</div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div style="text-align: center; padding: 0.5rem; background: #f3f4f6; border-radius: 0.5rem;">
                    <div style="font-size: 1.5rem; opacity: 0.5;">{icon}</div>
                    <div style="font-size: 0.8rem; color: #9ca3af;">{title}</div>
                </div>
                """, unsafe_allow_html=True)


def render_match_score(score: int, label: str = "匹配度"):
    """渲染匹配度环形进度图"""
    color = "#22c55e" if score >= 80 else "#3b82f6" if score >= 60 else "#f59e0b"
    
    st.markdown(f"""
    <div style="display: flex; justify-content: center; margin: 1rem 0;">
        <div style="position: relative; width: 120px; height: 120px;">
            <svg width="120" height="120" viewBox="0 0 120 120" style="transform: rotate(-90deg);">
                <circle cx="60" cy="60" r="50" fill="none" stroke="#e5e7eb" stroke-width="10"/>
                <circle cx="60" cy="60" r="50" fill="none" stroke="{color}" stroke-width="10"
                    stroke-dasharray="{score * 3.14} 314" stroke-linecap="round"/>
            </svg>
            <div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); text-align: center;">
                <div style="font-size: 2rem; font-weight: bold;">{score}</div>
                <div style="font-size: 0.7rem; color: #666;">{label}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_feature_card(icon: str, title: str, description: str, color: str = "blue"):
    """渲染功能卡片"""
    colors = {
        "blue": ("#dbeafe", "#1d4ed8"),
        "orange": ("#ffedd5", "#c2410c"),
        "green": ("#dcfce7", "#15803d")
    }
    bg_color, text_color = colors.get(color, colors["blue"])
    
    st.markdown(f"""
    <div style="padding: 1.5rem; border-radius: 0.5rem; background: white; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
        <div style="width: 3rem; height: 3rem; background: {bg_color}; border-radius: 0.75rem; display: flex; align-items: center; justify-content: center; margin-bottom: 1rem;">
            <span style="font-size: 1.5rem;">{icon}</span>
        </div>
        <h3 style="color: {text_color}; margin: 0 0 0.5rem;">{title}</h3>
        <p style="color: #666; margin: 0;">{description}</p>
    </div>
    """, unsafe_allow_html=True)


def render_step_card(emoji: str, title: str, description: str, is_completed: bool = False, is_active: bool = False):
    """渲染步骤卡片"""
    if is_completed:
        bg_color = "#dcfce7"
        border_color = "#15803d"
        emoji_html = "✅"
    elif is_active:
        bg_color = "#dbeafe"
        border_color = "#2563EB"
    else:
        bg_color = "#f3f4f6"
        border_color = "#e5e7eb"
    
    st.markdown(f"""
    <div style="display: flex; align-items: flex-start; gap: 1rem; padding: 1rem; border-radius: 0.5rem; background: {bg_color}; border: 2px solid {border_color};">
        <div style="width: 2.5rem; height: 2.5rem; background: {'#2563EB' if is_active else 'transparent'}; border-radius: 0.5rem; display: flex; align-items: center; justify-content: center; font-size: 1.25rem; flex-shrink: 0;">
            {emoji if not is_completed else '✅'}
        </div>
        <div>
            <h4 style="margin: 0 0 0.25rem;">{title}</h4>
            <p style="color: #666; margin: 0; font-size: 0.9rem;">{description}</p>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_resume_header(name: str, phone: str, email: str):
    """渲染简历头部"""
    st.markdown(f"""
    <div style="text-align: center; padding: 1rem 0; border-bottom: 2px solid #333;">
        <h2 style="margin: 0; font-size: 1.8rem;">{name}</h2>
        <p style="color: #666; margin: 0.5rem 0;">
            {phone} | {email}
        </p>
    </div>
    """, unsafe_allow_html=True)


def render_section_title(title: str, icon: str = ""):
    """渲染章节标题"""
    st.markdown(f"""
    <div style="margin: 1.5rem 0 1rem; padding-bottom: 0.5rem; border-bottom: 2px solid #333;">
        <h3 style="margin: 0; font-size: 1.1rem;">{icon} {title}</h3>
    </div>
    """, unsafe_allow_html=True)


def render_skill_tags(skills: list):
    """渲染技能标签"""
    if not skills:
        return
    
    tags_html = " ".join([
        f'<span style="background: #dbeafe; color: #1d4ed8; padding: 0.25rem 0.5rem; border-radius: 0.25rem; margin: 0.25rem; display: inline-block; font-size: 0.85rem;">{skill}</span>'
        for skill in skills
    ])
    st.markdown(tags_html, unsafe_allow_html=True)


def render_optimization_point(point: dict, is_active: bool = False):
    """渲染优化点卡片"""
    status = point.get("status", "pending")
    
    if status == "optimized":
        st.success(f"✅ {point.get('section', '')}")
    else:
        with st.expander(f"📝 {point.get('section', '')}", expanded=is_active):
            st.markdown(f"**问题：** {point.get('issue', '')}")
            st.markdown(f"**原版本：** {point.get('original', '')}")


def render_job_type_button(job_name: str, job_id: str, keywords: list, is_selected: bool = False):
    """渲染岗位类型按钮"""
    keyword_text = "、".join(keywords[:3]) if keywords else ""
    
    if is_selected:
        st.markdown(f"""
        <div style="padding: 1rem; border: 2px solid #2563EB; border-radius: 0.5rem; background: #eff6ff;">
            <div style="font-weight: bold; color: #1d4ed8;">{job_name}</div>
            <div style="font-size: 0.8rem; color: #666; margin-top: 0.25rem;">{keyword_text}</div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div style="padding: 1rem; border: 1px solid #e5e7eb; border-radius: 0.5rem; cursor: pointer; hover:background: #f9fafb;">
            <div style="font-weight: bold;">{job_name}</div>
            <div style="font-size: 0.8rem; color: #666; margin-top: 0.25rem;">{keyword_text}</div>
        </div>
        """, unsafe_allow_html=True)


def render_chat_message(role: str, content: str):
    """渲染聊天消息"""
    if role == "user":
        st.markdown(f"""
        <div style="display: flex; justify-content: flex-end; margin: 0.5rem 0;">
            <div style="background: #2563EB; color: white; padding: 0.75rem 1rem; border-radius: 1rem; max-width: 80%;">
                {content}
            </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div style="display: flex; justify-content: flex-start; margin: 0.5rem 0;">
            <div style="background: white; border: 1px solid #e5e7eb; padding: 0.75rem 1rem; border-radius: 1rem; max-width: 80%;">
                {content}
            </div>
        </div>
        """, unsafe_allow_html=True)


def render_sidebar_navigation():
    """渲染侧边栏导航"""
    st.markdown("### 🔗 快捷导航")
    
    if st.button("🏠 返回首页", use_container_width=True):
        st.switch_page("app.py")
    if st.button("📝 信息录入", use_container_width=True):
        st.switch_page("pages.02_📝_信息录入.py")
    if st.button("📋 JD 录入", use_container_width=True):
        st.switch_page("pages.03_📋_JD录入.py")
    if st.button("📄 简历预览", use_container_width=True):
        st.switch_page("pages.04_📄_简历预览.py")
    if st.button("💬 AI 优化", use_container_width=True):
        st.switch_page("pages.05_💬_AI对话优化.py")
    if st.button("🗂️ 信息仓库", use_container_width=True):
        st.switch_page("pages.06_🗂️_信息仓库.py")
