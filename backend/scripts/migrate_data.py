"""
Data Migration Script
将旧数据格式迁移到新的统一数据结构
"""

import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List


DATA_DIR = Path(__file__).parent.parent / "data"


def backup_file(filepath: Path) -> None:
    """备份原文件"""
    if filepath.exists():
        backup_path = filepath.with_suffix(f".backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        with open(backup_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"已备份: {backup_path}")


def migrate_experience(exp: Dict[str, Any]) -> Dict[str, Any]:
    """迁移单个经历数据"""
    migrated = {
        "id": exp.get("id", ""),
        "type": exp.get("type", "other"),
        "company": exp.get("company", ""),
        "role": exp.get("role", ""),
        "time": exp.get("time", ""),
        "raw_input": exp.get("raw_input", ""),
        "description": exp.get("description", ""),
        "star": None,
        "tags": exp.get("tags", []),
    }
    
    if "refined_content" in exp and exp["refined_content"]:
        migrated["star"] = exp["refined_content"]
    elif "star" in exp and exp["star"]:
        migrated["star"] = exp["star"]
    
    if "user_id" in exp:
        del exp["user_id"]
    
    return migrated


def migrate_user_profile(user_id: str, profile: Dict[str, Any], experiences: List[Dict[str, Any]]) -> Dict[str, Any]:
    """迁移用户档案数据"""
    now = datetime.now().isoformat()
    
    migrated = {
        "user_id": user_id,
        "user_profile": {
            "user_id": user_id,
            "basic_info": {
                "name": profile.get("name", ""),
                "phone": profile.get("phone", ""),
                "email": profile.get("email", ""),
            },
            "education": profile.get("education", []),
            "experiences": [migrate_experience(exp) for exp in experiences],
            "honors": profile.get("honors", []),
            "skills": profile.get("skills", []),
            "created_at": profile.get("created_at", now),
            "updated_at": now,
        }
    }
    
    return migrated


def migrate_profiles_json():
    """迁移 profiles.json 文件"""
    profiles_path = DATA_DIR / "profiles.json"
    experiences_path = DATA_DIR / "experiences.json"
    
    if not profiles_path.exists():
        print("profiles.json 不存在，跳过迁移")
        return
    
    backup_file(profiles_path)
    
    with open(profiles_path, 'r', encoding='utf-8') as f:
        profiles = json.load(f)
    
    experiences_data = {}
    if experiences_path.exists():
        with open(experiences_path, 'r', encoding='utf-8') as f:
            experiences_data = json.load(f)
    
    for user_id, profile in profiles.items():
        user_experiences = []
        if user_id in experiences_data:
            user_experiences = list(experiences_data[user_id].values())
        
        migrated_data = migrate_user_profile(user_id, profile, user_experiences)
        
        user_file_path = DATA_DIR / f"{user_id}.json"
        with open(user_file_path, 'w', encoding='utf-8') as f:
            json.dump(migrated_data, f, ensure_ascii=False, indent=2)
        print(f"已迁移用户: {user_id} -> {user_file_path}")
    
    print(f"\n迁移完成！共迁移 {len(profiles)} 个用户")


def migrate_user_files():
    """迁移现有的 user_*.json 文件"""
    for json_file in DATA_DIR.glob("user_*.json"):
        if json_file.name == "user_demo_001.json" or json_file.name == "user_demo_002.json" or json_file.name == "user_demo_003.json":
            continue
        
        backup_file(json_file)
        
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if "user_profile" in data:
            profile = data["user_profile"]
            
            if "basic_info" not in profile:
                profile["basic_info"] = {
                    "name": data.get("name", profile.get("name", "")),
                    "phone": data.get("phone", profile.get("phone", "")),
                    "email": data.get("email", profile.get("email", "")),
                }
            
            if "experiences" in profile:
                profile["experiences"] = [migrate_experience(exp) for exp in profile["experiences"]]
            
            if "created_at" not in profile:
                profile["created_at"] = datetime.now().isoformat()
            if "updated_at" not in profile:
                profile["updated_at"] = datetime.now().isoformat()
            
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"已更新用户文件: {json_file}")


def main():
    """主迁移函数"""
    print("=" * 50)
    print("FluxCV 数据迁移脚本")
    print("=" * 50)
    print(f"数据目录: {DATA_DIR}")
    print()
    
    print("步骤 1: 迁移 profiles.json")
    migrate_profiles_json()
    
    print("\n步骤 2: 更新用户文件格式")
    migrate_user_files()
    
    print("\n" + "=" * 50)
    print("迁移完成！")
    print("=" * 50)


if __name__ == "__main__":
    main()
