"""
信息仓库页面 - 查看和管理用户所有填写过的信息
包括：经历、教育背景、荣誉奖项、基本信息、JD记录等
"""

import streamlit as st
from utils.session_state import (
    init_session_state, get_user_profile, update_user_profile,
    get_jd_list, get_chat_history
)

st.set_page_config(
    page_title="信息仓库 - fluxCV",
    page_icon="🗂️",
    layout="wide"
)

init_session_state()

# 页面标题
st.markdown("# 🗂️ 信息仓库")
st.markdown("保存记录你所有填写过的信息，包括基本信息、经历、教育背景、荣誉奖项和JD记录")
st.markdown("---")

# 获取所有数据
profile = get_user_profile()
basic_info = profile.get("basic_info", {})
experiences = profile.get("experiences", [])
education = profile.get("education", [])
honors = profile.get("honors", [])
jd_list = get_jd_list()
chat_history = get_chat_history()

# 检查是否有数据
has_any_data = any([
    basic_info,
    experiences,
    education,
    honors,
    jd_list,
    chat_history
])

if not has_any_data:
    st.info("暂无信息记录，请先填写基本信息")
    if st.button("前往填写 ➡️"):
        st.switch_page("pages/02_📝_信息录入.py")
    st.stop()

# 标签页导航
tab_basic, tab_exp, tab_edu, tab_honor, tab_jd, tab_chat = st.tabs([
    "👤 基本信息", "💼 经历管理", "🎓 教育背景", "🏆 荣誉奖项", "📋 JD记录", "💬 对话记录"
])

# 基本信息标签页
with tab_basic:
    st.markdown(f"### 👤 基本信息")
    
    if basic_info:
        with st.container(border=True):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**姓名：** {basic_info.get('name', '未填写')}")
                st.markdown(f"**电话：** {basic_info.get('phone', '未填写')}")
            with col2:
                st.markdown(f"**邮箱：** {basic_info.get('email', '未填写')}")
    else:
        st.info("暂无基本信息记录")
        if st.button("前往填写基本信息 ➡️"):
            st.switch_page("pages/02_📝_信息录入.py")

# 经历管理标签页
with tab_exp:
    # 筛选功能
    col1, col2 = st.columns([3, 1])

    with col1:
        search = st.text_input("🔍 搜索经历", placeholder="输入公司、角色或技能...")

    with col2:
        filter_type = st.selectbox("筛选类型", ["全部", "实习", "项目", "兼职", "社团", "科研"])

    # 搜索和筛选
    filtered_exp = experiences
    if search:
        search_lower = search.lower()
        filtered_exp = [e for e in filtered_exp 
                       if search_lower in e.get("company", "").lower() 
                       or search_lower in e.get("role", "").lower()
                       or search_lower in str(e.get("tags", [])).lower()]

    if filter_type != "全部":
        filtered_exp = [e for e in filtered_exp if e.get("type") == filter_type]

    # 显示经历列表
    st.markdown(f"### 📚 共 {len(filtered_exp)} 条经历")

    for i, exp in enumerate(filtered_exp):
        exp_type = exp.get("type", "实习")
        type_colors = {
            "实习": "#dbeafe",
            "项目": "#dcfce7",
            "兼职": "#fef3c7",
            "社团": "#fae8ff",
            "科研": "#e0e7ff"
        }
        type_color = type_colors.get(exp_type, "#f3f4f6")
        
        with st.container(border=True):
            # 头部
            col_header, col_action = st.columns([5, 1])
            
            with col_header:
                st.markdown(f"""
                <div style="display: flex; align-items: center; gap: 0.5rem;">
                    <span style="background: {type_color}; padding: 0.25rem 0.5rem; border-radius: 0.25rem; font-size: 0.8rem;">
                        {exp_type}
                    </span>
                    <span style="font-weight: bold; font-size: 1.1rem;">
                        {exp.get('company', '')}
                    </span>
                    <span style="color: #666;">-</span>
                    <span>{exp.get('role', '')}</span>
                    <span style="color: #666;">| {exp.get('time', '')}</span>
                </div>
                """, unsafe_allow_html=True)
            
            with col_action:
                if st.button("🗑️", key=f"del_{i}", help="删除经历"):
                    experiences.pop(i)
                    profile["experiences"] = experiences
                    update_user_profile(profile)
                    st.rerun()
            
            # 原始描述
            description = exp.get("description", "")
            if description:
                st.markdown(f"**原始描述：** {description}")
                st.markdown("---")
            
            # STAR 结构
            refined = exp.get("refined_content", {})
            if refined:
                st.markdown("**✨ STAR 结构化描述**")
                
                s = refined.get("situation", "")
                t = refined.get("task", "")
                a = refined.get("action", "")
                r = refined.get("result", "")
                
                if s:
                    st.markdown(f"📍 **背景 (S):** {s}")
                if t:
                    st.markdown(f"🎯 **任务 (T):** {t}")
                if a:
                    st.markdown(f"⚡ **行动 (A):** {a}")
                if r:
                    st.markdown(f"📈 **结果 (R):** {r}")
                
                # 标签
                tags = refined.get("tags", [])
                if tags:
                    tags_html = " ".join([f'<span style="background: #dbeafe; color: #1d4ed8; padding: 0.15rem 0.4rem; border-radius: 0.25rem; margin: 0.15rem; display: inline-block; font-size: 0.75rem;">{tag}</span>' 
                                        for tag in tags])
                    st.markdown(f"**标签：** {tags_html}", unsafe_allow_html=True)
            else:
                st.info("💡 AI 正在分析这段经历，将自动转化为 STAR 结构")

# 教育背景标签页
with tab_edu:
    st.markdown(f"### 🎓 共 {len(education)} 条教育背景")
    
    for i, edu in enumerate(education):
        with st.container(border=True):
            # 头部
            col_header, col_action = st.columns([5, 1])
            
            with col_header:
                st.markdown(f"""
                <div style="display: flex; align-items: center; gap: 0.5rem;">
                    <span style="font-weight: bold; font-size: 1.1rem;">
                        {edu.get('school', '')}
                    </span>
                    <span style="color: #666;">-</span>
                    <span>{edu.get('degree', '')}</span>
                    <span style="color: #666;">| {edu.get('time', '')}</span>
                </div>
                """, unsafe_allow_html=True)
            
            with col_action:
                if st.button("🗑️", key=f"del_edu_{i}", help="删除教育背景"):
                    education.pop(i)
                    profile["education"] = education
                    update_user_profile(profile)
                    st.rerun()
            
            # 详细信息
            st.markdown(f"**专业：** {edu.get('major', '未填写')}")

# 荣誉奖项标签页
with tab_honor:
    st.markdown(f"### 🏆 共 {len(honors)} 条荣誉奖项")
    
    if honors:
        for i, honor in enumerate(honors):
            with st.container(border=True):
                # 头部
                col_header, col_action = st.columns([5, 1])
                
                with col_header:
                    st.markdown(f"**{honor}")
                
                with col_action:
                    if st.button("🗑️", key=f"del_honor_{i}", help="删除荣誉奖项"):
                        honors.pop(i)
                        profile["honors"] = honors
                        update_user_profile(profile)
                        st.rerun()
    else:
        st.info("暂无荣誉奖项记录")

# JD记录标签页
with tab_jd:
    st.markdown(f"### 📋 共 {len(jd_list)} 条JD记录")
    
    if jd_list:
        for i, jd in enumerate(jd_list):
            with st.container(border=True):
                col_header, col_action = st.columns([5, 1])
                
                with col_header:
                    st.markdown(f"**JD {i+1}**")
                    st.markdown(f"*添加时间：{jd.get('timestamp', '未知')}*")
                
                with col_action:
                    if st.button("🗑️", key=f"del_jd_{i}", help="删除JD记录"):
                        jd_list.pop(i)
                        from utils.session_state import update_jd_list
                        update_jd_list(jd_list)
                        st.rerun()
                
                # 显示JD内容
                jd_content = jd.get('content', '')
                if jd_content:
                    with st.expander("查看JD内容"):
                        st.text_area("JD内容", value=jd_content, height=200, key=f"jd_content_{i}", disabled=True)
                
                # 显示匹配结果
                match_result = jd.get('match_result', {})
                if match_result:
                    with st.expander("查看匹配结果"):
                        st.json(match_result)
    else:
        st.info("暂无JD记录")
        if st.button("前往填写JD ➡️"):
            st.switch_page("pages/03_📋_JD录入.py")

# 对话记录标签页
with tab_chat:
    st.markdown(f"### 💬 共 {len(chat_history)} 条对话记录")
    
    if chat_history:
        for i, chat in enumerate(chat_history):
            with st.container(border=True):
                st.markdown(f"**对话 {i+1}** - *{chat.get('timestamp', '未知')}*")
                
                messages = chat.get('messages', [])
                if messages:
                    with st.expander("查看对话内容"):
                        for msg in messages:
                            role = msg.get('role', '')
                            content = msg.get('content', '')
                            if role == 'user':
                                st.markdown(f"👤 **你：** {content}")
                            elif role == 'assistant':
                                st.markdown(f"🤖 **AI：** {content}")
                            st.markdown("---")
                
                # 删除按钮
                if st.button("🗑️ 删除此对话", key=f"del_chat_{i}"):
                    chat_history.pop(i)
                    from utils.session_state import update_chat_history
                    update_chat_history(chat_history)
                    st.rerun()
    else:
        st.info("暂无对话记录")
        if st.button("开始AI对话 ➡️"):
            st.switch_page("pages/05_💬_AI对话优化.py")

# 底部操作
st.markdown("---")

col_add_exp, col_add_edu, col_add_honor, col_export = st.columns(4)

with col_add_exp:
    if st.button("➕ 添加经历", type="primary", use_container_width=True):
        experiences.append({"type": "实习", "company": "", "role": "", "time": "", "description": ""})
        profile["experiences"] = experiences
        update_user_profile(profile)
        st.rerun()

with col_add_edu:
    if st.button("➕ 添加教育", use_container_width=True):
        education.append({"school": "", "major": "", "degree": "本科", "time": ""})
        profile["education"] = education
        update_user_profile(profile)
        st.rerun()

with col_add_honor:
    if st.button("➕ 添加荣誉", use_container_width=True):
        honors.append("")
        profile["honors"] = honors
        update_user_profile(profile)
        st.rerun()

with col_export:
    if st.button("📤 导出全部", use_container_width=True):
        # 导出所有数据为JSON
        import json
        export_data = {
            "basic_info": basic_info,
            "experiences": experiences,
            "education": education,
            "honors": honors,
            "jd_list": jd_list,
            "chat_history": chat_history
        }
        st.download_button(
            label="下载JSON",
            data=json.dumps(export_data, ensure_ascii=False, indent=2),
            file_name="fluxCV_信息仓库_export.json",
            mime="application/json",
            use_container_width=True
        )

# 统计信息
st.markdown("---")
st.markdown("### 📊 统计信息")

col_stat1, col_stat2, col_stat3, col_stat4, col_stat5, col_stat6 = st.columns(6)

with col_stat1:
    st.metric("基本信息", "✓" if basic_info else "✗")

with col_stat2:
    st.metric("总经历数", len(experiences))

with col_stat3:
    st.metric("教育背景", len(education))

with col_stat4:
    st.metric("荣誉奖项", len(honors))

with col_stat5:
    st.metric("JD记录", len(jd_list))

with col_stat6:
    st.metric("对话记录", len(chat_history))

# 侧边栏
with st.sidebar:
    st.markdown("### 🔗 快捷导航")
    if st.button("🏠 返回首页"):
        st.switch_page("app.py")
    if st.button("📝 修改基本信息"):
        st.switch_page("pages/02_📝_信息录入.py")
    if st.button("📋 填写 JD"):
        st.switch_page("pages/03_📋_JD录入.py")
    if st.button("📄 简历预览"):
        st.switch_page("pages/04_📄_简历预览.py")
    
    st.markdown("---")
    st.markdown("### 💡 使用提示")
    st.markdown("""
    - 搜索框支持搜索公司、角色和技能标签
    - 点击展开查看每段经历的 STAR 结构
    - AI 会自动从你的描述中提取关键信息
    - 所有信息都会自动保存到信息仓库
    """)
