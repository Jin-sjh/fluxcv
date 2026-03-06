"""
用户选择页面 - 管理用户数据
"""

import streamlit as st
from components.user_selector import render_user_selector

st.set_page_config(
    page_title="用户选择 - fluxCV",
    page_icon="👥",
    layout="wide"
)

# 渲染用户选择器
render_user_selector()
