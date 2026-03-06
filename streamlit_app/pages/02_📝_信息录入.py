"""
信息录入页面 - 多步骤表单
步骤: 基本信息 → 教育背景 → 项目/实习经历 → 荣誉奖项
"""

import streamlit as st
from utils.session_state import (
    init_session_state, get_user_profile, update_user_profile,
    get_current_step, set_current_step, next_step, prev_step
)

st.set_page_config(
    page_title="信息录入 - fluxCV",
    page_icon="📝",
    layout="wide"
)

init_session_state()

# 步骤定义
STEPS = [
    {"id": "basic", "title": "基本信息", "icon": "👤"},
    {"id": "education", "title": "教育背景", "icon": "🎓"},
    {"id": "experience", "title": "项目/实习经历", "icon": "💼"},
    {"id": "honors", "title": "荣誉奖项", "icon": "🏆"},
]

DEGREES = ["高中", "大专", "本科", "硕士", "博士"]

# 页面标题
st.markdown("# 📝 信息录入")
st.markdown("**第一部分：信息录入** - 填写你的基本信息，AI 会帮你深度挖掘亮点")
st.markdown("---")

# 步骤指示器
current_step = get_current_step()

cols = st.columns(len(STEPS))
for i, (col, step) in enumerate(zip(cols, STEPS)):
    with col:
        if i < current_step:
            st.markdown(f"""
            <div style="text-align: center; padding: 0.5rem; background: #dcfce7; border-radius: 0.5rem;">
                <div style="font-size: 1.5rem;">✅</div>
                <div style="font-size: 0.8rem; color: #166534;">{step['title']}</div>
            </div>
            """, unsafe_allow_html=True)
        elif i == current_step:
            st.markdown(f"""
            <div style="text-align: center; padding: 0.5rem; background: #dbeafe; border-radius: 0.5rem; border: 2px solid #2563EB;">
                <div style="font-size: 1.5rem;">{step['icon']}</div>
                <div style="font-size: 0.8rem; color: #1d4ed8; font-weight: bold;">{step['title']}</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div style="text-align: center; padding: 0.5rem; background: #f3f4f6; border-radius: 0.5rem;">
                <div style="font-size: 1.5rem; opacity: 0.5;">{step['icon']}</div>
                <div style="font-size: 0.8rem; color: #9ca3af;">{step['title']}</div>
            </div>
            """, unsafe_allow_html=True)

st.markdown("---")

# 获取用户资料
profile = get_user_profile()

# 步骤 1: 基本信息
if current_step == 0:
    st.markdown("### 👤 基本信息")
    st.markdown("让我们先认识一下")
    
    col1, col2 = st.columns(2)
    
    with col1:
        name = st.text_input("姓名 *", value=profile.get("basic_info", {}).get("name", ""), placeholder="请输入你的姓名")
        phone = st.text_input("电话 *", value=profile.get("basic_info", {}).get("phone", ""), placeholder="请输入手机号码")
    
    with col2:
        email = st.text_input("邮箱 *", value=profile.get("basic_info", {}).get("email", ""), placeholder="请输入邮箱地址")
    
    # 保存数据
    profile["basic_info"] = {
        "name": name,
        "phone": phone,
        "email": email
    }
    update_user_profile(profile)
    
    # 验证 - 确保所有字段都有值
    can_proceed = bool(name.strip()) and bool(phone.strip()) and bool(email.strip())
    
    # 提示信息
    if not can_proceed:
        st.info("请填写所有必填字段后才能继续")

# 步骤 2: 教育背景
elif current_step == 1:
    st.markdown("### 🎓 教育背景")
    st.markdown("填写你的学历信息，支持多段教育经历")
    
    if "education" not in profile or not profile["education"]:
        profile["education"] = [{"school": "", "major": "", "degree": "本科", "time": ""}]
    
    education_list = profile["education"]
    
    for i, edu in enumerate(education_list):
        with st.container(border=True):
            st.markdown(f"**教育经历 {i+1}**")
            
            col1, col2 = st.columns(2)
            
            with col1:
                edu["school"] = st.text_input(f"学校名称 *", value=edu.get("school", ""), key=f"edu_school_{i}", placeholder="例如：北京大学")
                edu["degree"] = st.selectbox(f"学历", DEGREES, index=DEGREES.index(edu.get("degree", "本科")) if edu.get("degree") in DEGREES else 2, key=f"edu_degree_{i}")
            
            with col2:
                edu["major"] = st.text_input(f"专业 *", value=edu.get("major", ""), key=f"edu_major_{i}", placeholder="例如：计算机科学")
                edu["time"] = st.text_input(f"时间段 *", value=edu.get("time", ""), key=f"edu_time_{i}", placeholder="例如：2020.09 - 2024.06")
            
            if len(education_list) > 1:
                if st.button(f"🗑️ 删除", key=f"del_edu_{i}"):
                    education_list.pop(i)
                    profile["education"] = education_list
                    update_user_profile(profile)
                    st.rerun()
    
    if st.button("➕ 添加教育经历", type="secondary"):
        education_list.append({"school": "", "major": "", "degree": "本科", "time": ""})
        profile["education"] = education_list
        update_user_profile(profile)
        st.rerun()
    
    # 保存
    profile["education"] = education_list
    update_user_profile(profile)
    
    # 验证
    can_proceed = all(edu["school"].strip() and edu["major"].strip() and edu["time"].strip() for edu in education_list)

# 步骤 3: 项目/实习经历
elif current_step == 2:
    st.markdown("### 💼 项目与实习经历")
    st.markdown("填写你的实践经历，AI会帮你深度挖掘亮点")
    
    if "experiences" not in profile or not profile["experiences"]:
        profile["experiences"] = [{"type": "实习", "company": "", "role": "", "time": "", "description": ""}]
    
    experiences = profile["experiences"]
    
    exp_types = ["实习", "项目", "兼职", "社团", "科研"]
    
    for i, exp in enumerate(experiences):
        with st.container(border=True):
            st.markdown(f"**经历 {i+1}**")
            
            col1, col2 = st.columns([1, 3])
            
            with col1:
                exp["type"] = st.selectbox(f"类型", exp_types, index=exp_types.index(exp.get("type", "实习")) if exp.get("type") in exp_types else 0, key=f"exp_type_{i}")
            
            with col2:
                placeholder = "字节跳动" if exp.get("type") == "实习" else "校园二手交易平台"
                exp["company"] = st.text_input(f"公司/项目名称 *", value=exp.get("company", ""), key=f"exp_company_{i}", placeholder=f"例如：{placeholder}")
            
            col3, col4 = st.columns(2)
            
            with col3:
                exp["role"] = st.text_input(f"职位/角色 *", value=exp.get("role", ""), key=f"exp_role_{i}", placeholder="例如：产品运营实习生")
            
            with col4:
                exp["time"] = st.text_input(f"时间段 *", value=exp.get("time", ""), key=f"exp_time_{i}", placeholder="例如：2024.06 - 2024.09")
            
            exp["description"] = st.text_area(
                f"经历描述（选填，AI会帮你优化）",
                value=exp.get("description", ""),
                key=f"exp_desc_{i}",
                placeholder="简单描述你做了什么，取得了什么成果...",
                height=100
            )
            
            if len(experiences) > 1:
                if st.button(f"🗑️ 删除", key=f"del_exp_{i}"):
                    experiences.pop(i)
                    profile["experiences"] = experiences
                    update_user_profile(profile)
                    st.rerun()
    
    if st.button("➕ 添加经历", type="secondary"):
        experiences.append({"type": "实习", "company": "", "role": "", "time": "", "description": ""})
        profile["experiences"] = experiences
        update_user_profile(profile)
        st.rerun()
    
    # 保存
    profile["experiences"] = experiences
    update_user_profile(profile)
    
    # 验证
    can_proceed = all(exp["company"].strip() and exp["role"].strip() and exp["time"].strip() for exp in experiences)

# 步骤 4: 荣誉奖项
elif current_step == 3:
    st.markdown("### 🏆 荣誉与奖项")
    st.markdown("填写你获得的荣誉、奖项、证书等（选填）")
    
    if "honors" not in profile:
        profile["honors"] = [""]
    
    honors = profile["honors"]
    
    for i, honor in enumerate(honors):
        col1, col2 = st.columns([5, 1])
        with col1:
            honors[i] = st.text_input(f"荣誉 {i+1}", value=honor, key=f"honor_{i}", placeholder="例如：国家奖学金、挑战杯金奖、CFA证书...")
        with col2:
            if len(honors) > 1:
                if st.button(f"🗑️", key=f"del_honor_{i}"):
                    honors.pop(i)
                    profile["honors"] = honors
                    update_user_profile(profile)
                    st.rerun()
    
    if st.button("➕ 添加荣誉", type="secondary"):
        honors.append("")
        profile["honors"] = honors
        update_user_profile(profile)
        st.rerun()
    
    # 保存
    profile["honors"] = [h for h in honors if h.strip()]
    update_user_profile(profile)
    
    # 荣誉是选填的，总是可以通过
    can_proceed = True
    
    # 提示
    st.info("💡 提示：填写完这些信息后，AI会根据你的经历进行深度访谈，挖掘更多亮点！")

# 导航按钮
st.markdown("---")

col1, col2, col3 = st.columns([1, 2, 1])

with col1:
    if current_step > 0:
        if st.button("⬅️ 上一步", use_container_width=True):
            prev_step()
            st.rerun()

with col3:
    button_text = "完成，下一步 ➡️" if current_step == len(STEPS) - 1 else "下一步 ➡️"
    
    if st.button(button_text, use_container_width=True, type="primary", disabled=not can_proceed):
        if current_step < len(STEPS) - 1:
            next_step()
            st.rerun()
        else:
            # 完成所有步骤，跳转到 JD 录入页面
            st.success("✅ 信息录入完成！")
            st.balloons()
            st.switch_page("pages/03_📋_JD录入.py")

# 进度提示
st.markdown(f"""
<div style="text-align: center; margin-top: 1rem; color: #666;">
    步骤 {current_step + 1} / {len(STEPS)}
</div>
""", unsafe_allow_html=True)
