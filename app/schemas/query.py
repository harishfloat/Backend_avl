"""
Pydantic schemas for query endpoints.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.query import QueryStatus, QueryType


class QueryExecuteRequest(BaseModel):
    """Schema for query execution requests."""
    query: str = Field(..., min_length=1)
    connection_id: UUID
    parameters: Dict[str, Any] = Field(default_factory=dict)
    limit: Optional[int] = Field(None, gt=0, le=10000)


class QueryExecuteResponse(BaseModel):
    """Schema for query execution responses."""
    execution_id: UUID
    status: QueryStatus
    results: Optional[Dict[str, Any]] = None
    row_count: Optional[int] = None
    execution_time_ms: Optional[int] = None
    error_message: Optional[str] = None


class SavedQueryBase(BaseModel):
    """Base schema for saved queries."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    query_text: str = Field(..., min_length=1)
    query_type: QueryType
    connection_id: Optional[UUID] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SavedQueryCreate(SavedQueryBase):
    """Schema for creating a saved query."""
    pass


class SavedQueryUpdate(BaseModel):
    """Schema for updating a saved query."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    query_text: Optional[str] = Field(None, min_length=1)
    query_type: Optional[QueryType] = None
    connection_id: Optional[UUID] = None
    parameters: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class SavedQueryResponse(SavedQueryBase):
    """Schema for saved query responses."""
    id: UUID
    execution_count: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SavedQuerySummary(BaseModel):
    """Schema for saved query summary (list view)."""
    id: UUID
    name: str
    query_type: QueryType
    connection_id: Optional[UUID] = None
    execution_count: int
    tags: List[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class QueryExecutionResponse(BaseModel):
    """Schema for query execution history responses."""
    id: UUID
    saved_query_id: Optional[UUID] = None
    query_text: str
    status: QueryStatus
    results: Optional[Dict[str, Any]] = None
    row_count: Optional[int] = None
    execution_time_ms: Optional[int] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    connection_id: Optional[UUID] = None
    conversation_id: Optional[UUID] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class QueryHistoryRequest(BaseModel):
    """Schema for query history requests."""
    connection_id: Optional[UUID] = None
    conversation_id: Optional[UUID] = None
    status: Optional[QueryStatus] = None
    limit: int = Field(50, gt=0, le=1000)
    offset: int = Field(0, ge=0)


class QueryHistoryResponse(BaseModel):
    """Schema for query history responses."""
    executions: List[QueryExecutionResponse]
    total: int
    limit: int
    offset: int