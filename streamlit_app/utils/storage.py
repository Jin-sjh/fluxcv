"""
本地存储管理模块 - 实现数据的持久化存储
使用JSON文件保存用户数据
"""

import json
import os
from typing import Dict, List, Any
from datetime import datetime

# 数据存储目录
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


def _ensure_data_dir():
    """确保数据目录存在"""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)


def _get_user_file_path(user_id: str) -> str:
    """获取用户数据文件路径"""
    _ensure_data_dir()
    return os.path.join(DATA_DIR, f"user_{user_id}.json")


def save_user_data(user_id: str, data: Dict[str, Any]) -> bool:
    """
    保存用户数据到本地JSON文件
    
    Args:
        user_id: 用户ID
        data: 要保存的数据字典
    
    Returns:
        bool: 保存是否成功
    """
    try:
        _ensure_data_dir()
        file_path = _get_user_file_path(user_id)
        
        # 添加保存时间戳
        data["_last_saved"] = datetime.now().isoformat()
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return True
    except Exception as e:
        print(f"保存用户数据失败: {e}")
        return False


def load_user_data(user_id: str) -> Dict[str, Any]:
    """
    从本地JSON文件加载用户数据
    
    Args:
        user_id: 用户ID
    
    Returns:
        Dict: 用户数据，如果不存在则返回空字典
    """
    try:
        file_path = _get_user_file_path(user_id)
        
        if not os.path.exists(file_path):
            return {}
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return data
    except Exception as e:
        print(f"加载用户数据失败: {e}")
        return {}


def delete_user_data(user_id: str) -> bool:
    """
    删除用户数据文件
    
    Args:
        user_id: 用户ID
    
    Returns:
        bool: 删除是否成功
    """
    try:
        file_path = _get_user_file_path(user_id)
        
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
        
        return False
    except Exception as e:
        print(f"删除用户数据失败: {e}")
        return False


def get_all_user_ids() -> List[str]:
    """
    获取所有已保存的用户ID列表
    
    Returns:
        List[str]: 用户ID列表
    """
    try:
        _ensure_data_dir()
        user_ids = []
        
        for filename in os.listdir(DATA_DIR):
            if filename.startswith("user_") and filename.endswith(".json"):
                # 提取用户ID (user_xxx.json -> xxx)
                user_id = filename[5:-5]  # 去掉前缀 "user_" 和后缀 ".json"
                user_ids.append(user_id)
        
        return user_ids
    except Exception as e:
        print(f"获取用户列表失败: {e}")
        return []


def export_all_data(user_id: str) -> Dict[str, Any]:
    """
    导出用户的所有数据
    
    Args:
        user_id: 用户ID
    
    Returns:
        Dict: 完整的用户数据
    """
    data = load_user_data(user_id)
    
    # 移除内部字段
    data.pop("_last_saved", None)
    
    return data


def import_data(user_id: str, data: Dict[str, Any]) -> bool:
    """
    导入用户数据
    
    Args:
        user_id: 用户ID
        data: 要导入的数据
    
    Returns:
        bool: 导入是否成功
    """
    try:
        # 移除可能存在的内部字段
        data.pop("_last_saved", None)
        
        return save_user_data(user_id, data)
    except Exception as e:
        print(f"导入数据失败: {e}")
        return False


def auto_save(user_id: str, session_state: Any) -> bool:
    """
    自动保存当前会话状态到本地
    
    Args:
        user_id: 用户ID
        session_state: Streamlit的session_state对象
    
    Returns:
        bool: 保存是否成功
    """
    try:
        data = {
            "user_id": user_id,
            "user_profile": session_state.get("user_profile", {}),
            "jd_info": session_state.get("jd_info", {}),
            "jd_list": session_state.get("jd_list", []),
            "chat_messages": session_state.get("chat_messages", []),
            "chat_history": session_state.get("chat_history", []),
            "resume_data": session_state.get("resume_data"),
            "optimization_points": session_state.get("optimization_points", []),
        }
        
        return save_user_data(user_id, data)
    except Exception as e:
        print(f"自动保存失败: {e}")
        return False


def auto_load(user_id: str, session_state: Any) -> bool:
    """
    从本地加载数据到会话状态
    
    Args:
        user_id: 用户ID
        session_state: Streamlit的session_state对象
    
    Returns:
        bool: 加载是否成功
    """
    try:
        data = load_user_data(user_id)
        
        if not data:
            return False
        
        # 恢复会话状态
        if "user_profile" in data:
            session_state.user_profile = data["user_profile"]
        if "jd_info" in data:
            session_state.jd_info = data["jd_info"]
        if "jd_list" in data:
            session_state.jd_list = data["jd_list"]
        if "chat_messages" in data:
            session_state.chat_messages = data["chat_messages"]
        if "chat_history" in data:
            session_state.chat_history = data["chat_history"]
        if "resume_data" in data:
            session_state.resume_data = data["resume_data"]
        if "optimization_points" in data:
            session_state.optimization_points = data["optimization_points"]
        
        return True
    except Exception as e:
        print(f"自动加载失败: {e}")
        return False
