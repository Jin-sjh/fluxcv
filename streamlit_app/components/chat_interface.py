"""
Chat Interface Component
聊天界面组件
"""

import streamlit as st


def render_chat_interface(messages: list, on_send_callback=None):
    """渲染聊天界面"""
    
    # 聊天消息容器
    chat_container = st.container(height=500)
    
    with chat_container:
        for msg in messages:
            render_chat_message(msg.get("role"), msg.get("content"))
    
    # 输入区域
    st.markdown("---")
    
    col1, col2 = st.columns([5, 1])
    
    with col1:
        user_input = st.text_input(
            "输入消息",
            placeholder="输入你的回复...",
            label_visibility="collapsed"
        )
    
    with col2:
        if st.button("发送", type="primary", use_container_width=True):
            if user_input.strip() and on_send_callback:
                on_send_callback(user_input)


def render_chat_message(role: str, content: str):
    """渲染单条聊天消息"""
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


def render_suggestion_card(original: str, improved: str, reason: str, on_accept=None, on_skip=None):
    """渲染优化建议卡片"""
    
    st.markdown("""
    <div style="background: linear-gradient(135deg, #eff6ff 0%, #f0fdf4 100%); border: 2px solid #3b82f6; border-radius: 0.5rem; padding: 1rem; margin: 1rem 0;">
        <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 1rem;">
            <span style="font-size: 1.25rem;">✨</span>
            <span style="font-weight: bold; color: #1e40af;">优化建议</span>
        </div>
    """, unsafe_allow_html=True)
    
    # 原版本
    st.markdown("**原版本：**")
    st.markdown(f"<div style='background: rgba(255,255,255,0.5); padding: 0.75rem; border-radius: 0.25rem; text-decoration: line-through; color: #666;'>{original}</div>", unsafe_allow_html=True)
    
    # 优化后
    st.markdown("**优化后：**")
    st.markdown(f"<div style='background: white; padding: 0.75rem; border-radius: 0.25rem; border-left: 4px solid #22c55e; font-weight: 500;'>{improved}</div>", unsafe_allow_html=True)
    
    # 优化理由
    st.markdown(f"**优化理由：** {reason}")
    
    # 操作按钮
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ 采纳优化", use_container_width=True, type="primary"):
            if on_accept:
                on_accept()
    with col2:
        if st.button("🔄 跳过", use_container_width=True):
            if on_skip:
                on_skip()
    
    st.markdown("</div>", unsafe_allow_html=True)


def render_typing_indicator():
    """渲染正在输入指示器"""
    st.markdown("""
    <div style="display: flex; justify-content: flex-start; margin: 0.5rem 0;">
        <div style="background: white; border: 1px solid #e5e7eb; padding: 0.75rem 1rem; border-radius: 1rem;">
            <div style="display: flex; gap: 0.25rem;">
                <span style="width: 0.5rem; height: 0.5rem; background: #9ca3af; border-radius: 50%; animation: bounce 1s infinite;"></span>
                <span style="width: 0.5rem; height: 0.5rem; background: #9ca3af; border-radius: 50%; animation: bounce 1s infinite 0.1s;"></span>
                <span style="width: 0.5rem; height: 0.5rem; background: #9ca3af; border-radius: 50%; animation: bounce 1s infinite 0.2s;"></span>
            </div>
        </div>
    </div>
    <style>
        @keyframes bounce {
            0%, 100% { transform: translateY(0); }
            50% { transform: translateY(-0.25rem); }
        }
    </style>
    """, unsafe_allow_html=True)
