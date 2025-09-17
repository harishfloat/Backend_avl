"""
Database models for saved queries.
"""
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import JSON, ForeignKey, String, Text, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class QueryStatus(str, Enum):
    """Query execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class QueryType(str, Enum):
    """Query types."""
    DATA_EXPLORATION = "data_exploration"
    AGGREGATION = "aggregation"
    FILTERING = "filtering"
    CHART_GENERATION = "chart_generation"
    CUSTOM = "custom"


class SavedQuery(BaseModel):
    """Database model for saved queries."""
    
    __tablename__ = "saved_queries"
    
    # Basic information
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Query details
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    query_type: Mapped[QueryType] = mapped_column(String(50), nullable=False)
    
    # Connection association
    connection_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("connections.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # Query parameters and configuration
    parameters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Metadata
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    metadata: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    
    # Usage tracking
    execution_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Relationships
    executions: Mapped[list["QueryExecution"]] = relationship(
        "QueryExecution",
        back_populates="saved_query",
        cascade="all, delete-orphan",
        order_by="QueryExecution.created_at.desc()"
    )
    
    def __repr__(self) -> str:
        return f"<SavedQuery(name='{self.name}', type='{self.query_type}')>"


class QueryExecution(BaseModel):
    """Database model for query execution history."""
    
    __tablename__ = "query_executions"
    
    # Query association
    saved_query_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("saved_queries.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # Execution details
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[QueryStatus] = mapped_column(String(20), nullable=False)
    
    # Results and metadata
    results: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    execution_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Error tracking
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # Connection context
    connection_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("connections.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # Conversation context (if executed from chat)
    conversation_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # Relationships
    saved_query: Mapped[Optional[SavedQuery]] = relationship(
        "SavedQuery",
        back_populates="executions"
    )
    
    def __repr__(self) -> str:
        return f"<QueryExecution(status='{self.status}', rows={self.row_count})>"