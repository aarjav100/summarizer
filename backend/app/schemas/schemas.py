from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional, Dict, Any
from datetime import datetime

# Auth Schemas
class UserBase(BaseModel):
    email: str
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None

class UserCreate(UserBase):
    clerk_id: str

class SignupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)

class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserResponse"

class UserResponse(UserBase):
    id: str
    clerk_id: str
    role: str
    plan: str
    created_at: datetime
    
    class Config:
        from_attributes = True

# Project Schemas
class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None

class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

# File Item Schemas
class FileUploadRequest(BaseModel):
    project_id: str
    file_type: str # 'pdf', 'image', 'video', 'audio', 'url', 'text'
    source_url: Optional[str] = None
    text_content: Optional[str] = None

class FileItemResponse(BaseModel):
    id: str
    user_id: Optional[str] = None
    project_id: str
    filename: str
    file_type: str
    file_size_bytes: int
    storage_url: Optional[str]
    source_url: Optional[str]
    status: str
    is_favorite: bool
    is_single_use: bool = True
    single_use_consumed: bool = False
    created_at: datetime
    
    class Config:
        from_attributes = True

# Multi-LLM Provider & Selection Schemas
class LLMModelInfo(BaseModel):
    id: str
    name: str
    provider: str # 'OpenAI', 'Gemini', 'Claude', 'OpenRouter', 'DeepSeek', 'Grok', 'Mistral', 'Cohere', 'Ollama'
    description: str
    max_tokens: int
    input_cost_per_1k: float
    output_cost_per_1k: float
    supports_vision: bool = False

class LLMUsageMetrics(BaseModel):
    model_name: str
    provider: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    response_time_ms: float
    estimated_cost_usd: float

# Summary Request & Response
class SummaryRequest(BaseModel):
    file_id: str
    summary_types: List[str] # ['short', 'medium', 'detailed', 'bullet', 'takeaways', 'glossary', 'action_items', 'faq', 'timeline', 'mcq', 'structured_json']
    model_id: Optional[str] = "gpt-4o"
    custom_prompt: Optional[str] = None
    chunk_offset: int = 0
    force_regenerate: bool = False

class KnowledgeBaseStatusResponse(BaseModel):
    file_id: str
    status: str
    file_status: Optional[str] = None
    version: int
    total_pages: int
    pages_processed: int
    last_completed_batch: int
    total_batches: int
    total_words: int
    retry_count: int = 0
    error_message: Optional[str] = None

class SummaryItemResponse(BaseModel):
    summary_type: str
    title: str
    content: str
    cached: bool = False
    version: int = 1

class DocumentCoverage(BaseModel):
    total_pages: int
    summarized_pages: int
    remaining_pages: int
    total_words: int
    summarized_words: int
    remaining_words: int
    chunk_char_limit: int
    chunks_processed: int
    total_chunks: int
    next_chunk_offset: Optional[int] = None
    model_used: str

class SummaryResponse(BaseModel):
    file_id: str
    summaries: List[SummaryItemResponse]
    metrics: LLMUsageMetrics
    coverage: Optional[DocumentCoverage] = None
    kb_status: Optional[KnowledgeBaseStatusResponse] = None

# Chat & Citation Schemas
class Citation(BaseModel):
    chunk_id: str
    page_number: Optional[int] = None
    timestamp_seconds: Optional[float] = None
    source_text: str

class ChatMessageCreate(BaseModel):
    chat_id: str
    message: str
    model_id: Optional[str] = "gpt-4o"
    file_id: Optional[str] = None
    use_full_context: Optional[bool] = False

class ChatMessageResponse(BaseModel):
    id: str
    sender: str
    content: str
    citations: Optional[List[Citation]] = None
    model_name: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True
