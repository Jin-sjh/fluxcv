"""
AI 对话优化页面 - 聊天式简历优化
"""

import streamlit as st
from utils.session_state import (
    init_session_state, get_user_profile, get_jd_info, get_resume_data,
    get_chat_messages, add_chat_message, clear_chat_messages,
    get_optimization_points, set_optimization_points, mark_point_optimized
)
from utils.api_client import api_client

st.set_page_config(
    page_title="AI对话优化 - fluxCV",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded"
)

init_session_state()

# 页面标题
st.markdown("# 💬 AI 对话优化")
st.markdown("**第二部分：结合JD生成简历并优化 · 步骤 3/3** - 与 AI 助手对话，优化你的简历描述")
st.markdown("---")

# 获取数据
profile = get_user_profile()
jd_info = get_jd_info()
resume_data = get_resume_data()

# 检查数据
if not resume_data:
    st.warning("请先生成简历")
    if st.button("前往生成简历 ➡️"):
        st.switch_page("pages/04_📄_简历预览.py")
    st.stop()

user_name = profile.get("basic_info", {}).get("name", "")
job_title = jd_info.get("job_title", "目标职位")

# 初始化聊天消息
messages = get_chat_messages()

if not messages:
    # 添加欢迎消息
    welcome_msg = f"嗨 {user_name}！我是你的简历优化助手 👋\n\n我已经分析了你为「{job_title}」生成的初始简历，发现了一些可以优化的地方。\n\n让我们逐个优化，让你的简历更出彩！"
    add_chat_message("assistant", welcome_msg)
    
    # 添加第一个主动问题
    points = get_optimization_points()
    if points:
        first_point = points[0]
        if first_point.get('status') == 'pending':
            # 根据第一个优化点生成主动问题
            issue = first_point.get('issue', '')
            section = first_point.get('section', '')
            
            if '简单' in issue:
                question = f"首先，我注意到你在「{section}」的经历描述比较简单。你能分享一下在这个岗位上做过的具体项目或任务吗？特别是你遇到的挑战和取得的成果。"
            elif '数据' in issue:
                question = f"我发现你在「{section}」的描述中缺少量化数据。你能提供一些具体的数字吗？比如完成的项目数量、提升的效率、节约的成本等。"
            elif '技能' in issue:
                question = f"根据JD要求，你缺少一些关键技能的体现。你在「{section}」的工作中是否使用过数据分析、项目管理或其他相关技能？"
            else:
                question = f"让我们从「{section}」开始优化。你能分享更多关于这段经历的细节吗？特别是与「{job_title}」相关的技能和成果。"
            
            add_chat_message("assistant", question)

# 主布局
col_chat, col_sidebar = st.columns([3, 1])

# 左侧：聊天区域
with col_chat:
    # 聊天消息容器
    chat_container = st.container(height=500)
    
    with chat_container:
        for msg in messages:
            role = msg.get("role", "")
            content = msg.get("content", "")
            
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
    
    # 输入区域
    st.markdown("---")
    
    input_col1, input_col2 = st.columns([5, 1])
    
    with input_col1:
        user_input = st.text_input(
            "输入你的回复...",
            placeholder="描述更多细节，让AI帮你优化...",
            label_visibility="collapsed"
        )
    
    with input_col2:
        if st.button("发送", type="primary", use_container_width=True):
            if user_input.strip():
                add_chat_message("user", user_input)
                
                with st.spinner("🤖 AI 思考中..."):
                    import time
                    time.sleep(1)
                    
                    # 生成优化后的描述
                    optimized_desc = f"负责相关工作，主导完成了{user_input[:20] if user_input else '项目'}，通过数据驱动的方式优化流程，提升了整体效率。"
                    
                    # 生成 AI 回复
                    points = get_optimization_points()
                    current_point = None
                    for point in points:
                        if point.get('status') == 'pending':
                            current_point = point
                            break
                    
                    if current_point:
                        section = current_point.get('section', '')
                        issue = current_point.get('issue', '')
                        
                        # 主要回复
                        ai_reply = f"根据你提供的信息，我帮你优化了「{section}」的描述：\n\n**原版本：**\n{current_point.get('original', '描述较简单')}\n\n**优化后：**\n{optimized_desc}\n\n**优化说明：**\n- 添加了具体的工作内容和职责\n- 强调了数据驱动的工作方式\n- 突出了成果和价值\n\n这样的描述更符合「{job_title}」的岗位要求，能够更好地展示你的能力。"
                        
                        # 标记当前点为已优化
                        current_point['status'] = 'optimized'
                        mark_point_optimized(current_point.get('id', ''))
                        
                        # 生成下一个问题
                        next_point = None
                        for point in points:
                            if point.get('status') == 'pending':
                                next_point = point
                                break
                        
                        if next_point:
                            next_section = next_point.get('section', '')
                            next_issue = next_point.get('issue', '')
                            
                            if '简单' in next_issue:
                                next_question = f"\n\n接下来，我们来优化「{next_section}」的经历。你能分享一下在这个岗位上做过的具体项目或任务吗？特别是你遇到的挑战和取得的成果。"
                            elif '数据' in next_issue:
                                next_question = f"\n\n现在，让我们看看「{next_section}」的描述。你能提供一些具体的数字吗？比如完成的项目数量、提升的效率、节约的成本等。"
                            elif '技能' in next_issue:
                                next_question = f"\n\n接下来，我们需要优化「{next_section}」的技能体现。你在这个工作中是否使用过数据分析、项目管理或其他与「{job_title}」相关的技能？"
                            else:
                                next_question = f"\n\n现在，让我们优化「{next_section}」。你能分享更多关于这段经历的细节吗？特别是与「{job_title}」相关的技能和成果。"
                            
                            ai_reply += next_question
                        else:
                            ai_reply += "\n\n✅ 所有项目都已优化完成！你的简历现在更加专业和有针对性。"
                    else:
                        ai_reply = f"根据你提供的信息，我帮你优化了描述：\n\n**优化后：**\n{optimized_desc}\n\n✅ 所有项目都已优化完成！你的简历现在更加专业和有针对性。"
                    
                    # 添加回复到聊天记录
                    add_chat_message("assistant", ai_reply)
                
                st.rerun()

# 右侧：优化进度
with col_sidebar:
    st.markdown("### 📊 优化进度")
    
    points = get_optimization_points()
    
    if not points:
        # 生成默认优化点
        points = []
        
        for i, exp in enumerate(resume_data.get("experiences", [])):
            desc = exp.get("description", "")
            if not desc or len(desc) < 30:
                points.append({
                    "id": f"exp-{i}",
                    "section": f"{exp.get('company', '')} - {exp.get('role', '')}",
                    "original": desc or "描述较简单",
                    "issue": "经历描述过于简单，缺少具体成果和数据支撑",
                    "status": "pending"
                })
            elif not any(c.isdigit() for c in desc):
                points.append({
                    "id": f"exp-{i}",
                    "section": f"{exp.get('company', '')} - {exp.get('role', '')}",
                    "original": desc,
                    "issue": "描述中缺少量化数据，建议补充具体数字",
                    "status": "pending"
                })
        
        # 检查关键词匹配
        profile_text = str(profile).lower()
        jd_keywords = jd_info.get("keywords", [])
        unmatched = [k for k in jd_keywords if k.lower() not in profile_text][:3]
        if unmatched:
            points.append({
                "id": "keywords",
                "section": "技能匹配",
                "original": "当前技能描述",
                "issue": f"JD中要求的关键技能未充分体现：{'、'.join(unmatched)}",
                "status": "pending"
            })
        
        # 检查荣誉
        if not profile.get("honors"):
            points.append({
                "id": "honors",
                "section": "荣誉奖项",
                "original": "未填写",
                "issue": "可以补充奖学金、竞赛获奖、证书等增加竞争力",
                "status": "pending"
            })
        
        if not points:
            points.append({
                "id": "general",
                "section": "整体表达",
                "original": "当前简历",
                "issue": "可以用更专业的表达方式，突出与JD的匹配度",
                "status": "pending"
            })
        
        set_optimization_points(points)
    
    # 进度条
    total = len(points)
    optimized = sum(1 for p in points if p.get("status") == "optimized")
    
    progress = optimized / total if total > 0 else 0
    st.progress(progress)
    st.markdown(f"已优化 {optimized}/{total} 处")
    
    # 优化点列表
    st.markdown("### 📋 待优化项目")
    
    for i, point in enumerate(points):
        status = point.get("status", "pending")
        
        if status == "optimized":
            st.success(f"✅ {point.get('section', '')}")
        else:
            with st.expander(f"📝 {point.get('section', '')}", expanded=False):
                st.markdown(f"**问题：** {point.get('issue', '')}")
                st.markdown(f"**原版本：** {point.get('original', '')}")
    
    st.markdown("---")
    
    # 快捷操作
    st.markdown("### ⚡ 快捷操作")
    
    if st.button("🔄 重新开始", use_container_width=True):
        clear_chat_messages()
        set_optimization_points([])
        st.rerun()
    
    if st.button("📄 返回简历预览", use_container_width=True):
        st.switch_page("pages/04_📄_简历预览.py")

# 底部提示
st.markdown("---")
st.info("💡 提供越详细的信息，优化效果越好。建议包含：具体数据、成果、挑战和解决方案")

# 侧边栏
with st.sidebar:
    st.markdown("### 🔗 快捷导航")
    if st.button("🏠 返回首页"):
        st.switch_page("app.py")
    if st.button("📝 修改基本信息"):
        st.switch_page("pages/02_📝_信息录入.py")
    if st.button("🗂️ 经历仓库"):
        st.switch_page("pages/06_🗂️_经历仓库.py")
