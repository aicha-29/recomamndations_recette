# backend/app/models/user.py
from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    username: str

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserPreferences(BaseModel):
    categories: List[str] = []
    areas: List[str] = []
    tags: List[str] = []
    ingredients: List[str] = []
    restrictions: List[str] = []
    liked_recipes: List[str] = []
    time_spent: Dict[str, int] = {}
    profile_vector: Optional[List[float]] = None
    vector_last_updated: Optional[datetime] = None


class UserInDB(BaseModel):
    id: str
    email: str
    username: str
    hashed_password: str
    first_login: bool = True
    preferences: UserPreferences
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user_id: str
    first_login: bool