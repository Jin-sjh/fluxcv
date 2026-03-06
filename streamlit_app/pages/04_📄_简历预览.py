"""
简历预览页面 - 展示生成的简历和 JD 匹配度分析
"""

import streamlit as st
from utils.session_state import (
    init_session_state, get_user_profile, get_jd_info, get_user_id,
    update_resume_data, get_resume_data, set_current_step
)
from utils.api_client import api_client


def generate_local_resume(profile: dict, jd_info: dict) -> dict:
    """本地回退逻辑：当后端API不可用时使用简单的关键词匹配生成简历"""
    experiences_with_bullets = []
    jd_keywords = jd_info.get("keywords", [])
    
    for exp in profile.get("experiences", []):
        desc = exp.get("description", "")
        
        # 根据JD关键词定制bullet points
        if desc:
            base_bullets = [s.strip() for s in desc.split("。") if len(s.strip()) > 5][:2]
        else:
            base_bullets = []
        
        # 生成与JD相关的bullet points
        jd_bullets = []
        
        # 分析JD关键词，生成相关的描述
        if "数据分析" in jd_keywords and "数据" in (exp.get("description", "") or exp.get("role", "")):
            jd_bullets.append("利用数据分析工具处理和分析业务数据，为决策提供数据支持")
        
        if "项目管理" in jd_keywords and "项目" in (exp.get("description", "") or exp.get("role", "")):
            jd_bullets.append("负责项目全生命周期管理，包括规划、执行、监控和收尾")
        
        if "团队协作" in jd_keywords:
            jd_bullets.append("与跨部门团队紧密协作，推动项目顺利落地")
        
        if "沟通" in jd_keywords:
            jd_bullets.append("负责与客户/合作伙伴沟通，协调资源，解决问题")
        
        # 合并bullet points
        all_bullets = base_bullets + [b for b in jd_bullets if b not in base_bullets]
        
        # 如果bullet points不足，添加通用描述
        if len(all_bullets) < 3:
            common_bullets = [
                f"负责{exp.get('role', '相关工作')}，参与项目规划与执行",
                "协助团队完成日常任务，提升工作效率",
                "与跨部门协作，推动项目顺利落地"
            ]
            
            for bullet in common_bullets:
                if bullet not in all_bullets:
                    all_bullets.append(bullet)
                    if len(all_bullets) >= 3:
                        break
        
        experiences_with_bullets.append({
            **exp,
            "bullets": all_bullets[:3]
        })
    
    # 提取技能
    base_skills = ["Office办公软件", "团队协作", "沟通能力"]
    common_skills = ["数据分析", "SQL", "Python", "Excel", "PPT", "项目管理", "用户研究"]
    matched_skills = [k for k in jd_keywords if k in common_skills]
    skills = list(set(matched_skills + base_skills))[:8]
    
    # 计算匹配度
    score = 60
    score += min(len(profile.get("experiences", [])) * 5, 15)
    profile_text = str(profile).lower()
    matched = sum(1 for k in jd_keywords if k.lower() in profile_text)
    score += min(matched * 3, 15)
    if any(e.get("degree", "").find("硕士") >= 0 or e.get("degree", "").find("博士") >= 0 
           for e in profile.get("education", [])):
        score += 5
    score = min(score, 95)
    
    # 生成建议
    suggestions = []
    has_weak = any(not exp.get("description") or len(exp.get("description", "")) < 20 
                  for exp in profile.get("experiences", []))
    if has_weak:
        suggestions.append("部分经历描述较简单，建议补充具体成果和数据")
    
    unmatched = [k for k in jd_keywords if k.lower() not in profile_text][:3]
    if unmatched:
        suggestions.append(f"缺少JD中的关键技能：{'、'.join(unmatched)}")
    
    if not [h for h in profile.get("honors", []) if h.strip()]:
        suggestions.append("可以补充奖学金、竞赛获奖等荣誉信息")
    
    return {
        "basic_info": profile.get("basic_info", {}),
        "education": profile.get("education", []),
        "experiences": experiences_with_bullets,
        "honors": [h for h in profile.get("honors", []) if h.strip()],
        "skills": skills,
        "job_intent": {
            "title": jd_info.get("job_title", ""),
            "company": jd_info.get("company", ""),
            "location": jd_info.get("location", "")
        },
        "match_score": score,
        "suggestions": suggestions if suggestions else ["简历基础信息完整，可以通过AI对话进一步优化细节"]
    }


st.set_page_config(
    page_title="简历预览 - fluxCV",
    page_icon="📄",
    layout="wide"
)

init_session_state()

# 页面标题
st.markdown("# 📄 简历预览")
st.markdown("**第二部分：结合JD生成简历并优化 · 步骤 2/3** - 查看生成的简历和 JD 匹配度分析")
st.markdown("---")

# 获取数据
profile = get_user_profile()
jd_info = get_jd_info()

# 检查是否有数据
if not profile.get("basic_info", {}).get("name"):
    st.warning("请先填写基本信息")
    if st.button("前往填写 ➡️"):
        set_current_step(0)
        st.switch_page("pages/02_📝_信息录入.py")
    st.stop()

if not jd_info.get("jd_text"):
    st.warning("请先填写职位描述")
    if st.button("前往填写 ➡️"):
        st.switch_page("pages/03_📋_JD录入.py")
    st.stop()

# 生成简历数据（如果没有）
resume_data = get_resume_data()

if resume_data is None:
    with st.spinner("🤖 AI 正在分析JD并生成针对性简历..."):
        try:
            # 调用后端API生成简历
            response = api_client.generate_resume(
                user_id=get_user_id(),
                jd_text=jd_info.get("jd_text", ""),
                template="standard"
            )
            
            if "error" in response:
                st.error(f"生成简历失败: {response['error']}")
                # 使用本地回退逻辑
                resume_data = generate_local_resume(profile, jd_info)
            else:
                # 解析后端返回的简历数据
                resume_content = response.get("resume", {})
                
                # 转换后端数据格式为前端格式
                experiences_with_bullets = []
                for exp in resume_content.get("experiences", []):
                    experiences_with_bullets.append({
                        "company": exp.get("company", ""),
                        "role": exp.get("role", ""),
                        "time": exp.get("time", ""),
                        "bullets": exp.get("bullets", []),
                        "tags": exp.get("tags", [])
                    })
                
                resume_data = {
                    "basic_info": profile.get("basic_info", {}),
                    "education": profile.get("education", []),
                    "experiences": experiences_with_bullets,
                    "honors": [h for h in profile.get("honors", []) if h.strip()],
                    "skills": resume_content.get("skills", profile.get("skills", [])),
                    "job_intent": {
                        "title": jd_info.get("job_title", ""),
                        "company": jd_info.get("company", ""),
                        "location": jd_info.get("location", "")
                    },
                    "match_score": resume_content.get("match_score", 70),
                    "suggestions": response.get("suggestions", []),
                    "highlights": resume_content.get("highlights", [])
                }
                
                # 如果没有建议，添加默认建议
                if not resume_data["suggestions"]:
                    resume_data["suggestions"].append("简历已根据JD智能生成，可以通过AI对话进一步优化细节")
                
                update_resume_data(resume_data)
                st.success("✅ AI已根据JD针对性生成简历！")
                
        except Exception as e:
            st.error(f"调用AI生成简历出错: {str(e)}")
            # 使用本地回退逻辑
            resume_data = generate_local_resume(profile, jd_info)
            update_resume_data(resume_data)
            st.warning("⚠️ 使用本地模式生成简历，建议检查后端服务")

# 主布局
col_resume, col_analysis = st.columns([2, 1])

# 左侧：简历预览
with col_resume:
    st.markdown("### 📄 简历预览")
    
    # 简历卡片
    with st.container(border=True):
        # 头部
        st.markdown(f"""
        <div style="text-align: center; padding: 1rem 0; border-bottom: 2px solid #333;">
            <h2 style="margin: 0; font-size: 1.8rem;">{resume_data['basic_info'].get('name', '')}</h2>
            <p style="color: #666; margin: 0.5rem 0;">
                {resume_data['basic_info'].get('phone', '')} | {resume_data['basic_info'].get('email', '')}
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # 求职意向
        if resume_data.get('job_intent', {}).get('title'):
            st.markdown("**求职意向**")
            intent = resume_data['job_intent']
            intent_text = intent.get('title', '')
            if intent.get('company'):
                intent_text += f" - {intent['company']}"
            if intent.get('location'):
                intent_text += f" | {intent['location']}"
            st.markdown(intent_text)
            st.markdown("---")
        
        # 教育背景
        st.markdown("**教育背景**")
        for edu in resume_data.get('education', []):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"**{edu.get('school', '')}**")
                st.markdown(f"{edu.get('degree', '')} · {edu.get('major', '')}")
            with col2:
                st.markdown(f"<div style='text-align: right; color: #666;'>{edu.get('time', '')}</div>", unsafe_allow_html=True)
        
        st.markdown("---")
        
        # 实习/项目经历
        st.markdown("**实习/项目经历**")
        for exp in resume_data.get('experiences', []):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"**{exp.get('company', '')}**")
                st.markdown(f"{exp.get('role', '')}")
            with col2:
                st.markdown(f"<div style='text-align: right; color: #666;'>{exp.get('time', '')}</div>", unsafe_allow_html=True)
            
            for bullet in exp.get('bullets', []):
                st.markdown(f"• {bullet}")
        
        st.markdown("---")
        
        # 技能
        st.markdown("**技能**")
        skills_html = " ".join([f'<span style="background: #dbeafe; color: #1d4ed8; padding: 0.25rem 0.5rem; border-radius: 0.25rem; margin: 0.25rem; display: inline-block;">{skill}</span>' 
                               for skill in resume_data.get('skills', [])])
        st.markdown(skills_html, unsafe_allow_html=True)
        
        # 荣誉奖项
        if resume_data.get('honors'):
            st.markdown("---")
            st.markdown("**荣誉奖项**")
            for honor in resume_data['honors']:
                st.markdown(f"• {honor}")

# 右侧：匹配度分析
with col_analysis:
    st.markdown("### 🎯 JD 匹配度")
    
    score = resume_data.get("match_score", 70)
    
    # 环形进度图
    color = "#22c55e" if score >= 80 else "#3b82f6" if score >= 60 else "#f59e0b"
    
    st.markdown(f"""
    <div style="display: flex; justify-content: center; margin: 2rem 0;">
        <div style="position: relative; width: 150px; height: 150px;">
            <svg width="150" height="150" viewBox="0 0 150 150" style="transform: rotate(-90deg);">
                <circle cx="75" cy="75" r="60" fill="none" stroke="#e5e7eb" stroke-width="12"/>
                <circle cx="75" cy="75" r="60" fill="none" stroke="{color}" stroke-width="12"
                    stroke-dasharray="{score * 3.77} 377" stroke-linecap="round"/>
            </svg>
            <div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); text-align: center;">
                <div style="font-size: 2.5rem; font-weight: bold;">{score}</div>
                <div style="font-size: 0.8rem; color: #666;">/ 100</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # 匹配度评级
    if score >= 80:
        st.success("🎉 匹配度优秀")
    elif score >= 60:
        st.info("👍 匹配度良好")
    else:
        st.warning("⚠️ 需要优化")
    
    st.markdown("---")
    
    # JD 关键词
    st.markdown("### 🔑 提取的JD关键词")
    keywords = jd_info.get("keywords", [])
    if not keywords:
        # 模拟提取关键词
        keywords = ["数据分析", "项目管理", "团队协作", "沟通能力"]
    
    keywords_html = " ".join([f'<span style="background: #f3f4f6; padding: 0.25rem 0.5rem; border-radius: 0.25rem; margin: 0.25rem; display: inline-block; font-size: 0.8rem;">{kw}</span>' 
                             for kw in keywords[:8]])
    st.markdown(keywords_html, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # 优化建议
    st.markdown("### 💡 优化建议")
    for suggestion in resume_data.get("suggestions", []):
        st.markdown(f"• {suggestion}")
    
    st.markdown("---")
    
    # 操作按钮
    st.markdown("### 🚀 下一步")
    
    if st.button("💬 AI 对话优化", type="primary", use_container_width=True):
        st.switch_page("pages/05_💬_AI对话优化.py")
    
    if st.button("📥 导出 PDF", use_container_width=True):
        st.info("PDF 导出功能开发中...")
    
    if st.button("⬅️ 返回修改 JD", use_container_width=True):
        st.switch_page("pages/03_📋_JD录入.py")
    
    st.markdown("---")
    
    # 重新生成按钮
    if st.button("🔄 重新生成简历", use_container_width=True, help="如果修改了JD或经历，点击重新生成"):
        # 清除当前简历数据，触发重新生成
        update_resume_data(None)
        st.rerun()

# 底部提示
st.markdown("---")
st.info("💡 建议先使用 AI 对话优化简历细节，再导出最终版本")

# 侧边栏
with st.sidebar:
    st.markdown("### 🔗 快捷导航")
    if st.button("🏠 返回首页"):
        st.switch_page("app.py")
    if st.button("📝 修改基本信息"):
        set_current_step(0)
        st.switch_page("pages/02_📝_信息录入.py")
    if st.button("🗂️ 经历仓库"):
        st.switch_page("pages/06_🗂️_经历仓库.py")
