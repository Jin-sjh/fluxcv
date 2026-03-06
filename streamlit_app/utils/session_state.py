"""
Session State Management for fluxCV Streamlit App
管理应用会话状态 - 支持本地持久化存储和后端同步
"""

import streamlit as st
from typing import Any, Dict, List, Optional
import uuid
from utils.storage import auto_load, auto_save
from utils.api_client import api_client


def sync_from_backend(user_id: str) -> bool:
    """
    从后端同步用户数据到本地
    优先使用后端数据（如果存在），否则保持本地数据
    """
    try:
        response = api_client.get_profile(user_id)
        
        if "error" in response:
            print(f"从后端获取数据失败: {response.get('error', '未知错误')}")
            return False
        
        # 检查是否有有效数据（有基本信息或经历）
        has_data = (
            response.get("name") or 
            response.get("phone") or 
            response.get("email") or
            response.get("experiences")
        )
        
        if not has_data:
            print("后端没有用户数据，使用本地数据")
            return False
        
        # 解析后端返回的数据
        profile_data = response
        
        # 更新session state - 基本信息
        st.session_state.user_profile["basic_info"] = {
            "name": profile_data.get("name") or st.session_state.user_profile.get("basic_info", {}).get("name", ""),
            "phone": profile_data.get("phone") or st.session_state.user_profile.get("basic_info", {}).get("phone", ""),
            "email": profile_data.get("email") or st.session_state.user_profile.get("basic_info", {}).get("email", "")
        }
        
        # 更新教育背景
        if profile_data.get("education"):
            st.session_state.user_profile["education"] = profile_data["education"]
        
        # 更新经历 - 转换后端格式到前端格式
        if profile_data.get("experiences"):
            experiences = []
            for exp in profile_data["experiences"]:
                experiences.append({
                    "id": exp.get("id", f"exp_{uuid.uuid4().hex[:8]}"),
                    "type": exp.get("type", "实习"),
                    "company": exp.get("company", ""),
                    "role": exp.get("role", ""),
                    "time": exp.get("time", ""),
                    "description": exp.get("raw_input", ""),
                    "refined_content": exp.get("refined_content", {}),
                    "tags": exp.get("tags", [])
                })
            st.session_state.user_profile["experiences"] = experiences
        
        # 更新技能
        if profile_data.get("skills"):
            st.session_state.user_profile["skills"] = profile_data["skills"]
        
        # 保存到本地
        auto_save(user_id, st.session_state)
        print(f"成功从后端同步数据到本地")
        return True
        
    except Exception as e:
        print(f"同步后端数据出错: {e}")
        return False


def sync_to_backend(user_id: str) -> bool:
    """
    将本地用户数据同步到后端
    """
    try:
        profile = st.session_state.get("user_profile", {})
        
        # 检查是否有有效数据需要同步
        basic_info = profile.get("basic_info", {})
        has_data = (
            basic_info.get("name") or 
            basic_info.get("phone") or 
            basic_info.get("email") or
            profile.get("experiences")
        )
        
        if not has_data:
            print("没有有效数据需要同步到后端")
            return True  # 没有数据也算成功
        
        # 构建后端需要的格式
        backend_profile = {
            "user_id": user_id,
            "name": basic_info.get("name", ""),
            "phone": basic_info.get("phone", ""),
            "email": basic_info.get("email", ""),
            "education": profile.get("education", {}),
            "skills": profile.get("skills", [])
        }
        
        response = api_client.update_profile(user_id, backend_profile)
        
        if "error" in response:
            print(f"同步到后端失败: {response['error']}")
            return False
        
        # 同步经历数据
        for exp in profile.get("experiences", []):
            refined = exp.get("refined_content", {})
            if not refined or not isinstance(refined, dict):
                refined = {
                    "situation": exp.get("description", "")[:100] if exp.get("description") else "",
                    "task": "",
                    "action": "",
                    "result": ""
                }
            
            exp_data = {
                "id": exp.get("id", f"exp_{uuid.uuid4().hex[:8]}"),
                "type": exp.get("type", "internship"),
                "company": exp.get("company", ""),
                "role": exp.get("role", ""),
                "time": exp.get("time", ""),
                "raw_input": exp.get("description", ""),
                "refined_content": refined,
                "tags": exp.get("tags", [])
            }
            api_client.add_experience(user_id, exp_data)
        
        print(f"成功同步数据到后端")
        return True
        
    except Exception as e:
        print(f"同步到后端出错: {e}")
        return False


def init_session_state():
    """Initialize session state variables with persistence support"""
    
    # User identification
    if "user_id" not in st.session_state:
        st.session_state.user_id = f"user_{uuid.uuid4().hex[:8]}"
        # 先尝试从本地加载
        auto_load(st.session_state.user_id, st.session_state)
        # 然后尝试从后端同步（后端数据优先）
        sync_from_backend(st.session_state.user_id)
    
    # User profile data
    if "user_profile" not in st.session_state:
        st.session_state.user_profile = {
            "basic_info": {
                "name": "",
                "phone": "",
                "email": ""
            },
            "education": [],
            "experiences": [],
            "honors": [],
            "skills": []
        }
    
    # JD information
    if "jd_info" not in st.session_state:
        st.session_state.jd_info = {
            "job_type": "",
            "job_title": "",
            "company": "",
            "location": "",
            "jd_text": "",
            "keywords": [],
            "analysis": None
        }
    
    # Resume data
    if "resume_data" not in st.session_state:
        st.session_state.resume_data = None
    
    # Chat messages
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []
    
    # Optimization points
    if "optimization_points" not in st.session_state:
        st.session_state.optimization_points = []
    
    if "current_point_index" not in st.session_state:
        st.session_state.current_point_index = 0
    
    if "optimized_count" not in st.session_state:
        st.session_state.optimized_count = 0
    
    # Current step in multi-step forms
    if "current_step" not in st.session_state:
        st.session_state.current_step = 0
    
    # Navigation
    if "current_page" not in st.session_state:
        st.session_state.current_page = "home"
    
    # JD list for 信息仓库
    if "jd_list" not in st.session_state:
        st.session_state.jd_list = []
    
    # Chat history for 信息仓库
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []


def get_user_id() -> str:
    """Get current user ID"""
    return st.session_state.get("user_id", "")


def get_user_profile() -> Dict:
    """Get user profile"""
    return st.session_state.get("user_profile", {})


def update_user_profile(profile_data: Dict, sync_backend: bool = True):
    """Update user profile and auto-save to local storage and backend"""
    st.session_state.user_profile = profile_data
    user_id = st.session_state.get("user_id", "")
    
    # 自动保存到本地
    auto_save(user_id, st.session_state)
    
    # 同步到后端
    if sync_backend:
        sync_to_backend(user_id)


def get_jd_info() -> Dict:
    """Get JD information"""
    return st.session_state.get("jd_info", {})


def update_jd_info(jd_data: Dict):
    """Update JD information"""
    st.session_state.jd_info = jd_data


def get_resume_data() -> Optional[Dict]:
    """Get generated resume data"""
    return st.session_state.get("resume_data")


def update_resume_data(resume_data: Dict):
    """Update resume data"""
    st.session_state.resume_data = resume_data


def add_chat_message(role: str, content: str, message_type: str = "text"):
    """Add a message to chat history"""
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []
    
    st.session_state.chat_messages.append({
        "role": role,
        "content": content,
        "type": message_type
    })


def get_chat_messages() -> List[Dict]:
    """Get chat message history"""
    return st.session_state.get("chat_messages", [])


def clear_chat_messages():
    """Clear chat message history"""
    st.session_state.chat_messages = []


def set_optimization_points(points: List[Dict]):
    """Set optimization points"""
    st.session_state.optimization_points = points
    st.session_state.current_point_index = 0
    st.session_state.optimized_count = 0


def get_optimization_points() -> List[Dict]:
    """Get optimization points"""
    return st.session_state.get("optimization_points", [])


def mark_point_optimized(point_id: str):
    """Mark an optimization point as completed"""
    points = st.session_state.optimization_points
    for point in points:
        if point.get("id") == point_id:
            point["status"] = "optimized"
            break
    st.session_state.optimized_count += 1


def get_current_step() -> int:
    """Get current form step"""
    return st.session_state.get("current_step", 0)


def set_current_step(step: int):
    """Set current form step"""
    st.session_state.current_step = step


def next_step():
    """Go to next step"""
    st.session_state.current_step += 1


def prev_step():
    """Go to previous step"""
    st.session_state.current_step = max(0, st.session_state.current_step - 1)


def reset_session():
    """Reset all session state (for testing)"""
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    init_session_state()


def set_current_page(page: str):
    """Set current page for navigation"""
    st.session_state.current_page = page


def get_current_page() -> str:
    """Get current page"""
    return st.session_state.get("current_page", "home")


# ============ 信息仓库相关函数 ============

def get_jd_list() -> List[Dict]:
    """Get JD list from session state"""
    return st.session_state.get("jd_list", [])


def update_jd_list(jd_list: List[Dict]):
    """Update JD list in session state and auto-save"""
    st.session_state.jd_list = jd_list
    # 自动保存到本地
    auto_save(st.session_state.get("user_id", ""), st.session_state)


def add_jd(jd_content: str, match_result: Dict = None):
    """Add a new JD to the list and auto-save"""
    from datetime import datetime
    if "jd_list" not in st.session_state:
        st.session_state.jd_list = []
    
    jd_entry = {
        "id": f"jd_{len(st.session_state.jd_list) + 1}",
        "content": jd_content,
        "match_result": match_result or {},
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    st.session_state.jd_list.append(jd_entry)
    # 自动保存到本地
    auto_save(st.session_state.get("user_id", ""), st.session_state)


def get_chat_history() -> List[Dict]:
    """Get chat history from session state"""
    return st.session_state.get("chat_history", [])


def update_chat_history(chat_history: List[Dict]):
    """Update chat history in session state and auto-save"""
    st.session_state.chat_history = chat_history
    # 自动保存到本地
    auto_save(st.session_state.get("user_id", ""), st.session_state)


def add_chat_session(messages: List[Dict]):
    """Add a new chat session to history and auto-save"""
    from datetime import datetime
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    
    chat_entry = {
        "id": f"chat_{len(st.session_state.chat_history) + 1}",
        "messages": messages,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    st.session_state.chat_history.append(chat_entry)
    # 自动保存到本地
    auto_save(st.session_state.get("user_id", ""), st.session_state)
