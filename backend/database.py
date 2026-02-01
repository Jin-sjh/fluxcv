"""
Database module for fluxCV
Supports both in-memory storage (development) and Supabase (production)
"""

import os
from typing import Optional, List
from supabase import create_client, Client
from pydantic import BaseModel
import json

# Try to initialize Supabase client
supabase: Optional[Client] = None
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        print("✅ Supabase client initialized")
    except Exception as e:
        print(f"⚠️ Failed to initialize Supabase: {e}")
        supabase = None
else:
    print("⚠️ Supabase credentials not found, using in-memory storage")

# In-memory fallback storage
_memory_storage = {
    "profiles": {},
    "experiences": {},
    "chat_sessions": {}
}


class Database:
    """Database abstraction layer"""
    
    @staticmethod
    def is_connected() -> bool:
        """Check if Supabase is connected"""
        return supabase is not None
    
    # ============ User Profile Operations ============
    
    @staticmethod
    async def get_profile(user_id: str) -> Optional[dict]:
        """Get user profile by ID"""
        if supabase:
            try:
                response = supabase.table("profiles").select("*").eq("user_id", user_id).single().execute()
                return response.data
            except Exception as e:
                print(f"Supabase error (get_profile): {e}")
        
        # Fallback to memory
        return _memory_storage["profiles"].get(user_id)
    
    @staticmethod
    async def create_or_update_profile(user_id: str, profile_data: dict) -> bool:
        """Create or update user profile"""
        profile_data["user_id"] = user_id
        
        if supabase:
            try:
                # Check if profile exists
                existing = await Database.get_profile(user_id)
                if existing:
                    response = supabase.table("profiles").update(profile_data).eq("user_id", user_id).execute()
                else:
                    response = supabase.table("profiles").insert(profile_data).execute()
                return True
            except Exception as e:
                print(f"Supabase error (create_or_update_profile): {e}")
        
        # Fallback to memory
        _memory_storage["profiles"][user_id] = profile_data
        return True
    
    # ============ Experience Operations ============
    
    @staticmethod
    async def get_experiences(user_id: str) -> List[dict]:
        """Get all experiences for a user"""
        if supabase:
            try:
                response = supabase.table("experiences").select("*").eq("user_id", user_id).execute()
                return response.data or []
            except Exception as e:
                print(f"Supabase error (get_experiences): {e}")
        
        # Fallback to memory
        return list(_memory_storage["experiences"].get(user_id, {}).values())
    
    @staticmethod
    async def add_experience(user_id: str, experience_id: str, experience_data: dict) -> bool:
        """Add experience to user profile"""
        experience_data["user_id"] = user_id
        experience_data["id"] = experience_id
        
        if supabase:
            try:
                response = supabase.table("experiences").insert(experience_data).execute()
                return True
            except Exception as e:
                print(f"Supabase error (add_experience): {e}")
        
        # Fallback to memory
        if user_id not in _memory_storage["experiences"]:
            _memory_storage["experiences"][user_id] = {}
        _memory_storage["experiences"][user_id][experience_id] = experience_data
        return True
    
    @staticmethod
    async def update_experience(user_id: str, experience_id: str, experience_data: dict) -> bool:
        """Update experience"""
        if supabase:
            try:
                response = supabase.table("experiences").update(experience_data).eq("id", experience_id).eq("user_id", user_id).execute()
                return True
            except Exception as e:
                print(f"Supabase error (update_experience): {e}")
        
        # Fallback to memory
        if user_id in _memory_storage["experiences"]:
            _memory_storage["experiences"][user_id][experience_id] = experience_data
        return True
    
    @staticmethod
    async def delete_experience(user_id: str, experience_id: str) -> bool:
        """Delete experience"""
        if supabase:
            try:
                response = supabase.table("experiences").delete().eq("id", experience_id).eq("user_id", user_id).execute()
                return True
            except Exception as e:
                print(f"Supabase error (delete_experience): {e}")
        
        # Fallback to memory
        if user_id in _memory_storage["experiences"]:
            _memory_storage["experiences"][user_id].pop(experience_id, None)
        return True
    
    # ============ Chat Session Operations ============
    
    @staticmethod
    async def get_chat_session(session_id: str) -> Optional[dict]:
        """Get chat session by ID"""
        if supabase:
            try:
                response = supabase.table("chat_sessions").select("*").eq("session_id", session_id).single().execute()
                return response.data
            except Exception as e:
                print(f"Supabase error (get_chat_session): {e}")
        
        return _memory_storage["chat_sessions"].get(session_id)
    
    @staticmethod
    async def save_chat_session(session_id: str, session_data: dict) -> bool:
        """Save or update chat session"""
        session_data["session_id"] = session_id
        
        if supabase:
            try:
                existing = await Database.get_chat_session(session_id)
                if existing:
                    response = supabase.table("chat_sessions").update(session_data).eq("session_id", session_id).execute()
                else:
                    response = supabase.table("chat_sessions").insert(session_data).execute()
                return True
            except Exception as e:
                print(f"Supabase error (save_chat_session): {e}")
        
        _memory_storage["chat_sessions"][session_id] = session_data
        return True
    
    @staticmethod
    async def get_user_chat_sessions(user_id: str) -> List[dict]:
        """Get all chat sessions for a user"""
        if supabase:
            try:
                response = supabase.table("chat_sessions").select("*").eq("user_id", user_id).execute()
                return response.data or []
            except Exception as e:
                print(f"Supabase error (get_user_chat_sessions): {e}")
        
        return [
            session for session in _memory_storage["chat_sessions"].values()
            if session.get("user_id") == user_id
        ]


# SQL for creating Supabase tables (for reference)
"""
-- Create profiles table
CREATE TABLE profiles (
    user_id UUID PRIMARY KEY,
    name TEXT,
    phone TEXT,
    email TEXT,
    education JSONB,
    skills TEXT[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create experiences table
CREATE TABLE experiences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES profiles(user_id) ON DELETE CASCADE,
    type TEXT CHECK (type IN ('internship', 'project', 'campus', 'other')),
    company TEXT,
    role TEXT,
    time TEXT,
    raw_input TEXT,
    refined_content JSONB,
    tags TEXT[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create chat_sessions table
CREATE TABLE chat_sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES profiles(user_id) ON DELETE CASCADE,
    job_type TEXT,
    messages JSONB DEFAULT '[]',
    extracted_experiences JSONB DEFAULT '[]',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_experiences_user_id ON experiences(user_id);
CREATE INDEX idx_chat_sessions_user_id ON chat_sessions(user_id);

-- Enable RLS (Row Level Security)
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE experiences ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_sessions ENABLE ROW LEVEL SECURITY;

-- Create policies
CREATE POLICY "Users can only access their own profile"
    ON profiles FOR ALL
    USING (auth.uid() = user_id);

CREATE POLICY "Users can only access their own experiences"
    ON experiences FOR ALL
    USING (auth.uid() = user_id);

CREATE POLICY "Users can only access their own chat sessions"
    ON chat_sessions FOR ALL
    USING (auth.uid() = user_id);
"""
