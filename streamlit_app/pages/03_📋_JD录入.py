"""
JD 录入页面 - 职位描述输入
"""

import streamlit as st
from utils.session_state import (
    init_session_state, get_jd_info, update_jd_info, set_current_step
)

st.set_page_config(
    page_title="JD录入 - fluxCV",
    page_icon="📋",
    layout="wide"
)

init_session_state()

st.markdown("# 📋 JD 录入")
st.markdown("**第二部分：结合JD生成简历并优化 · 步骤 1/3** - 粘贴你想投递的职位描述，AI 会为你生成针对性简历")
st.markdown("---")

jd_info = get_jd_info()

# JD 文本输入
jd_text = st.text_area(
    "粘贴完整的职位描述",
    value=jd_info.get("jd_text", ""),
    height=400,
    placeholder="请粘贴完整的职位描述，包括：\n• 岗位职责\n• 任职要求\n• 加分项\n• 技能要求\n\nAI会分析其中的关键词，生成针对性简历...",
    key="jd_text_input"
)

# 字符计数
char_count = len(jd_text)
st.markdown(f"<div style='color: #666; font-size: 0.8rem;'>已输入 {char_count} 字符，建议至少 100 字以上以获得更好的效果</div>", unsafe_allow_html=True)

# 提示信息
if 0 < char_count < 50:
    st.warning("JD内容较少，建议补充更多职位要求细节，以便生成更精准的简历")

# 保存 JD 信息
if jd_text:
    jd_info["jd_text"] = jd_text
    update_jd_info(jd_info)

st.markdown("---")

# 底部导航
col_back, col_gen = st.columns([1, 1])

with col_back:
    if st.button("⬅️ 返回修改信息", use_container_width=True):
        set_current_step(0)
        st.switch_page("pages/02_📝_信息录入.py")

with col_gen:
    can_generate = jd_text.strip() and len(jd_text.strip()) >= 50
    
    if st.button("✨ 生成简历", type="primary", use_container_width=True, disabled=not can_generate):
        st.switch_page("pages/04_📄_简历预览.py")

# 检查是否可以生成
if len(jd_text.strip()) < 50:
    st.info("请粘贴完整的职位描述（至少50字）")

# 侧边栏提示
with st.sidebar:
    st.markdown("### 💡 使用提示")
    st.markdown("""
    1. **JD 越完整越好**：包括岗位职责、任职要求、加分项等
    2. **可以先填基本信息**：稍后再补充 JD 也行
    """)
    
    st.markdown("---")
    st.markdown("### 🔗 快捷导航")
    if st.button("🏠 返回首页"):
        st.switch_page("app.py")
    if st.button("📝 重新填写信息"):
        set_current_step(0)
        st.switch_page("pages/02_📝_信息录入.py")
    if st.button("🗂️ 经历仓库"):
        st.switch_page("pages/06_🗂️_经历仓库.py")
