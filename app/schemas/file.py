"""
Pydantic schemas for file endpoints.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class FileUploadResponse(BaseModel):
    """Schema for file upload responses."""
    file_id: str
    filename: str
    size: int
    content_type: str
    upload_path: str
    created_at: datetime


class FileMetadata(BaseModel):
    """Schema for file metadata."""
    file_id: str
    filename: str
    size: int
    content_type: str
    upload_path: str
    columns: Optional[List[str]] = None
    row_count: Optional[int] = None
    preview_data: Optional[List[Dict[str, Any]]] = None
    created_at: datetime


class FileListResponse(BaseModel):
    """Schema for file list responses."""
    files: List[FileMetadata]
    total: int


class FileAnalysisRequest(BaseModel):
    """Schema for file analysis requests."""
    file_id: str
    analyze_structure: bool = True
    generate_preview: bool = True
    preview_rows: int = Field(10, gt=0, le=100)


class FileAnalysisResponse(BaseModel):
    """Schema for file analysis responses."""
    file_id: str
    filename: str
    file_type: str
    structure: Dict[str, Any]
    preview: Optional[List[Dict[str, Any]]] = None
    statistics: Optional[Dict[str, Any]] = None
    recommendations: Optional[Dict[str, Any]] = None


class DataPreviewRequest(BaseModel):
    """Schema for data preview requests."""
    file_path: str
    file_type: str
    limit: int = Field(100, gt=0, le=1000)
    offset: int = Field(0, ge=0)
    columns: Optional[List[str]] = None


class DataPreviewResponse(BaseModel):
    """Schema for data preview responses."""
    data: List[Dict[str, Any]]
    columns: List[str]
    total_rows: Optional[int] = None
    has_more: bool