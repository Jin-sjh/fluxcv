"""
用户选择器组件 - 允许用户选择已有数据或创建新用户
"""

import streamlit as st
import uuid
from utils.storage import get_all_user_ids, load_user_data, save_user_data
from utils.session_state import init_session_state, sync_from_backend


def get_user_display_name(user_id: str) -> str:
    """获取用户的显示名称"""
    data = load_user_data(user_id)
    basic_info = data.get("user_profile", {}).get("basic_info", {})
    name = basic_info.get("name", "")
    
    # 统计信息
    exp_count = len(data.get("user_profile", {}).get("experiences", []))
    edu_count = len(data.get("user_profile", {}).get("education", []))
    
    if name:
        return f"👤 {name} ({user_id[-8:]}) - {exp_count}段经历, {edu_count}条教育"
    else:
        return f"🆕 未命名用户 ({user_id[-8:]}) - {exp_count}段经历, {edu_count}条教育"


def get_user_summary(user_id: str) -> dict:
    """获取用户数据摘要"""
    data = load_user_data(user_id)
    profile = data.get("user_profile", {})
    basic_info = profile.get("basic_info", {})
    
    return {
        "user_id": user_id,
        "name": basic_info.get("name", "未命名"),
        "phone": basic_info.get("phone", ""),
        "email": basic_info.get("email", ""),
        "exp_count": len(profile.get("experiences", [])),
        "edu_count": len(profile.get("education", [])),
        "honor_count": len(profile.get("honors", [])),
        "has_data": bool(basic_info.get("name") or profile.get("experiences")),
        "last_saved": data.get("_last_saved", "未知")
    }


def render_user_selector():
    """渲染用户选择器界面"""
    
    st.markdown("## 👥 用户选择")
    st.markdown("选择已有用户数据或创建新用户")
    st.markdown("---")
    
    # 获取所有用户
    all_user_ids = get_all_user_ids()
    
    # 显示当前用户
    current_user_id = st.session_state.get("user_id", "")
    if current_user_id:
        st.info(f"**当前用户:** {get_user_display_name(current_user_id)}")
    
    st.markdown("### 📋 已有用户列表")
    
    if not all_user_ids:
        st.warning("暂无用户数据，请创建新用户")
    else:
        # 按是否有数据排序，有数据的排在前面
        user_summaries = [get_user_summary(uid) for uid in all_user_ids]
        user_summaries.sort(key=lambda x: (not x["has_data"], x["name"]))
        
        # 显示用户列表
        for summary in user_summaries:
            col1, col2, col3 = st.columns([3, 1, 1])
            
            with col1:
                name_display = summary["name"] if summary["name"] else "🆕 未命名用户"
                st.markdown(f"**{name_display}**  \n`{summary['user_id']}`")
                
                # 显示统计信息
                stats = []
                if summary["exp_count"] > 0:
                    stats.append(f"💼 {summary['exp_count']}段经历")
                if summary["edu_count"] > 0:
                    stats.append(f"🎓 {summary['edu_count']}条教育")
                if summary["honor_count"] > 0:
                    stats.append(f"🏆 {summary['honor_count']}个荣誉")
                
                if stats:
                    st.caption(" | ".join(stats))
                else:
                    st.caption("*暂无数据*")
            
            with col2:
                # 选择按钮
                if st.button("✓ 选择", key=f"select_{summary['user_id']}"):
                    switch_to_user(summary['user_id'])
                    st.rerun()
            
            with col3:
                # 删除按钮（只有空用户才能删除）
                if not summary["has_data"]:
                    if st.button("🗑️ 删除", key=f"delete_{summary['user_id']}"):
                        from utils.storage import delete_user_data
                        delete_user_data(summary['user_id'])
                        st.success(f"已删除用户 {summary['user_id']}")
                        st.rerun()
            
            st.markdown("---")
    
    # 创建新用户
    st.markdown("### ➕ 创建新用户")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        new_user_name = st.text_input(
            "用户名称（可选）",
            placeholder="输入姓名或标识，用于区分不同用户",
            key="new_user_name"
        )
    
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🆕 创建新用户", type="primary", use_container_width=True):
            create_new_user(new_user_name)
            st.rerun()


def switch_to_user(user_id: str):
    """切换到指定用户"""
    # 保存当前用户数据
    from utils.storage import auto_save
    current_user_id = st.session_state.get("user_id", "")
    if current_user_id:
        auto_save(current_user_id, st.session_state)
    
    # 切换到新用户
    st.session_state.user_id = user_id
    
    # 加载新用户数据
    from utils.storage import auto_load
    auto_load(user_id, st.session_state)
    
    # 尝试从后端同步
    sync_from_backend(user_id)
    
    st.success(f"已切换到用户: {get_user_display_name(user_id)}")


def create_new_user(name: str = ""):
    """创建新用户"""
    # 生成新用户ID
    new_user_id = f"user_{uuid.uuid4().hex[:8]}"
    
    # 初始化空数据
    initial_data = {
        "user_id": new_user_id,
        "user_profile": {
            "basic_info": {
                "name": name,
                "phone": "",
                "email": ""
            },
            "education": [],
            "experiences": [],
            "honors": [],
            "skills": []
        },
        "jd_info": {
            "job_type": "",
            "job_title": "",
            "company": "",
            "location": "",
            "jd_text": "",
            "keywords": [],
            "analysis": None
        },
        "jd_list": [],
        "chat_messages": [],
        "chat_history": [],
        "resume_data": None,
        "optimization_points": [],
    }
    
    # 保存到本地
    save_user_data(new_user_id, initial_data)
    
    # 切换到新用户
    switch_to_user(new_user_id)
    
    st.success(f"已创建新用户: {new_user_id}")


def render_user_sidebar():
    """在侧边栏渲染用户切换组件"""
    
    current_user_id = st.session_state.get("user_id", "")
    
    if current_user_id:
        data = load_user_data(current_user_id)
        basic_info = data.get("user_profile", {}).get("basic_info", {})
        name = basic_info.get("name", "未命名")
        
        st.markdown(f"### 👤 当前用户")
        st.markdown(f"**{name}**  \n`{current_user_id}`")
        
        # 快速切换
        all_user_ids = get_all_user_ids()
        if len(all_user_ids) > 1:
            other_users = [uid for uid in all_user_ids if uid != current_user_id]
            user_options = {uid: get_user_display_name(uid) for uid in other_users}
            
            selected_user = st.selectbox(
                "切换到其他用户",
                options=[""] + other_users,
                format_func=lambda x: user_options.get(x, "选择用户...") if x else "选择用户...",
                key="sidebar_user_select"
            )
            
            if selected_user:
                switch_to_user(selected_user)
                st.rerun()
        
        if st.button("➕ 创建新用户", use_container_width=True):
            create_new_user()
            st.rerun()
        
        st.markdown("---")
