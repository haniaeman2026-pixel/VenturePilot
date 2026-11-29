from pydantic import BaseModel, Field
from typing import Optional

class StartupRequest(BaseModel):
    idea: str = Field(min_length=20, max_length=5000)
    industry: str = Field(default="General", max_length=120)
    target_market: str = Field(default="Not specified", max_length=300)
    location: str = Field(default="Global", max_length=160)
    budget: float = Field(default=10000, ge=0)
    currency: str = Field(default="USD", max_length=8)
    founder_experience: str = Field(default="Not specified", max_length=500)
    session_id: Optional[str] = None

class ApprovalRequest(BaseModel):
    approved: bool
    notes: str = Field(default="", max_length=4000)

class SettingsRequest(BaseModel):
    groq_api_key: Optional[str] = None
    groq_model: str = Field(default="openai/gpt-oss-20b", max_length=120)
    temperature: float = Field(default=0.25, ge=0, le=1.5)

class RevisionRequest(BaseModel):
    notes: str = Field(min_length=3, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
