"""
Pydantic schemas for chat endpoints.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.chat import MessageRole, MessageType


class ConversationBase(BaseModel):
    """Base schema for conversations."""
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    connection_id: Optional[UUID] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConversationCreate(ConversationBase):
    """Schema for creating a conversation."""
    pass


class ConversationUpdate(BaseModel):
    """Schema for updating a conversation."""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    connection_id: Optional[UUID] = None
    metadata: Optional[Dict[str, Any]] = None


class MessageBase(BaseModel):
    """Base schema for messages."""
    content: str = Field(..., min_length=1)
    role: MessageRole
    message_type: MessageType = MessageType.TEXT
    metadata: Dict[str, Any] = Field(default_factory=dict)


class MessageCreate(MessageBase):
    """Schema for creating a message."""
    pass


class MessageResponse(MessageBase):
    """Schema for message responses."""
    id: UUID
    conversation_id: UUID
    generated_query: Optional[str] = None
    query_results: Optional[Dict[str, Any]] = None
    chart_config: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ConversationResponse(ConversationBase):
    """Schema for conversation responses."""
    id: UUID
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class ConversationSummary(BaseModel):
    """Schema for conversation summary (list view)."""
    id: UUID
    title: str
    description: Optional[str] = None
    connection_id: Optional[UUID] = None
    message_count: int = 0
    last_message_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ChatRequest(BaseModel):
    """Schema for chat requests."""
    message: str = Field(..., min_length=1)
    conversation_id: Optional[UUID] = None
    connection_id: Optional[UUID] = None
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Schema for chat responses."""
    conversation_id: UUID
    user_message: MessageResponse
    assistant_message: MessageResponse
    context: Dict[str, Any] = Field(default_factory=dict)


class QueryGenerationRequest(BaseModel):
    """Schema for query generation requests."""
    question: str = Field(..., min_length=1)
    connection_id: UUID
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)


class QueryGenerationResponse(BaseModel):
    """Schema for query generation responses."""
    query: str
    explanation: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    suggestions: List[str] = Field(default_factory=list)


class ChartGenerationRequest(BaseModel):
    """Schema for chart generation requests."""
    question: str = Field(..., min_length=1)
    data: Dict[str, Any]
    chart_type: Optional[str] = None
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ChartGenerationResponse(BaseModel):
    """Schema for chart generation responses."""
    chart_config: Dict[str, Any]
    chart_type: str
    title: str
    description: Optional[str] = None