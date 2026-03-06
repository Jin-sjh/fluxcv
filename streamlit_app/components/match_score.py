"""
Match Score Component
匹配度显示组件
"""

import streamlit as st


def render_match_score_circle(score: int, size: str = "large"):
    """渲染环形匹配度分数"""
    
    sizes = {
        "small": {"width": 80, "font": "1.25rem"},
        "medium": {"width": 120, "font": "1.75rem"},
        "large": {"width": 150, "font": "2.5rem"}
    }
    
    size_config = sizes.get(size, sizes["large"])
    width = size_config["width"]
    font_size = size_config["font"]
    
    # 确定颜色
    if score >= 80:
        color = "#22c55e"  # green
        label = "匹配度优秀"
    elif score >= 60:
        color = "#3b82f6"  # blue
        label = "匹配度良好"
    else:
        color = "#f59e0b"  # orange
        label = "需要优化"
    
    st.markdown(f"""
    <div style="display: flex; flex-direction: column; align-items: center;">
        <div style="position: relative; width: {width}px; height: {width}px;">
            <svg width="{width}" height="{width}" viewBox="0 0 {width} {width}" style="transform: rotate(-90deg);">
                <circle cx="{width/2}" cy="{width/2}" r="{width/2 - 15}" fill="none" stroke="#e5e7eb" stroke-width="12"/>
                <circle cx="{width/2}" cy="{width/2}" r="{width/2 - 15}" fill="none" stroke="{color}" stroke-width="12"
                    stroke-dasharray="{score * 3.77} 377" stroke-linecap="round"/>
            </svg>
            <div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); text-align: center;">
                <div style="font-size: {font_size}; font-weight: bold;">{score}</div>
                <div style="font-size: 0.8rem; color: #666;">/ 100</div>
            </div>
        </div>
        <div style="margin-top: 0.5rem; color: {color}; font-weight: 500;">{label}</div>
    </div>
    """, unsafe_allow_html=True)


def render_match_score_bar(score: int, label: str = ""):
    """渲染条形匹配度分数"""
    
    if score >= 80:
        color = "#22c55e"
    elif score >= 60:
        color = "#3b82f6"
    else:
        color = "#f59e0b"
    
    st.markdown(f"""
    <div style="margin: 0.5rem 0;">
        <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
            <span>{label}</span>
            <span style="font-weight: bold; color: {color};">{score}%</span>
        </div>
        <div style="height: 0.5rem; background: #e5e7eb; border-radius: 0.25rem; overflow: hidden;">
            <div style="width: {score}%; height: 100%; background: {color}; border-radius: 0.25rem; transition: width 0.5s ease;"></div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_skill_match(matched_skills: list, gap_skills: list):
    """渲染技能匹配情况"""
    
    st.markdown("### 技能匹配情况")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**✅ 已匹配技能**")
        for skill in matched_skills[:5]:
            st.markdown(f"""
            <div style="display: flex; align-items: center; gap: 0.5rem; margin: 0.25rem 0;">
                <span style="color: #22c55e;">✓</span>
                <span>{skill}</span>
            </div>
            """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("**⚠️ 待补充技能**")
        for skill in gap_skills[:5]:
            st.markdown(f"""
            <div style="display: flex; align-items: center; gap: 0.5rem; margin: 0.25rem 0;">
                <span style="color: #f59e0b;">!</span>
                <span>{skill}</span>
            </div>
            """, unsafe_allow_html=True)


def render_keywords_cloud(keywords: list, matched_keywords: list = None):
    """渲染关键词云"""
    
    if matched_keywords is None:
        matched_keywords = []
    
    st.markdown("### JD 关键词")
    
    keywords_html = ""
    for kw in keywords[:12]:
        if kw in matched_keywords:
            # 已匹配 - 绿色
            keywords_html += f"""
            <span style="
                background: #dcfce7; 
                color: #166534; 
                padding: 0.25rem 0.5rem; 
                border-radius: 0.25rem; 
                margin: 0.25rem; 
                display: inline-block;
                font-size: 0.85rem;
            ">{kw}</span>
            """
        else:
            # 未匹配 - 灰色
            keywords_html += f"""
            <span style="
                background: #f3f4f6; 
                color: #6b7280; 
                padding: 0.25rem 0.5rem; 
                border-radius: 0.25rem; 
                margin: 0.25rem; 
                display: inline-block;
                font-size: 0.85rem;
            ">{kw}</span>
            """
    
    st.markdown(keywords_html, unsafe_allow_html=True)


def render_optimization_suggestions(suggestions: list):
    """渲染优化建议"""
    
    st.markdown("### 💡 优化建议")
    
    for suggestion in suggestions:
        st.markdown(f"""
        <div style="display: flex; align-items: flex-start; gap: 0.5rem; margin: 0.5rem 0;">
            <span style="color: #f59e0b; flex-shrink: 0;">⚠️</span>
            <span>{suggestion}</span>
        </div>
        """, unsafe_allow_html=True)
