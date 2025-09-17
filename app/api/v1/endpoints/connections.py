"""
Connection management endpoints.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from app.core.database import get_db
from app.core.exceptions import ConnectionError, NotFoundError
from app.models.connection import Connection, ConnectionStatus
from app.schemas.connection import (
    ConnectionCreate,
    ConnectionResponse,
    ConnectionSummary,
    ConnectionTestRequest,
    ConnectionTestResponse,
    ConnectionUpdate,
)
from app.services.data_sources.base import BaseDataSource

router = APIRouter()


@router.post("/", response_model=ConnectionResponse)
async def create_connection(
    connection_data: ConnectionCreate,
    db: AsyncSession = Depends(get_db)
) -> ConnectionResponse:
    """Create a new data source connection."""
    try:
        # Create connection instance
        connection = Connection(
            name=connection_data.name,
            description=connection_data.description,
            connection_type=connection_data.connection_type,
            config=connection_data.config,
            credentials=connection_data.credentials,
            file_path=connection_data.file_path,
            status=ConnectionStatus.INACTIVE
        )
        
        # Add to database
        db.add(connection)
        await db.commit()
        await db.refresh(connection)
        
        return ConnectionResponse.model_validate(connection)
        
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create connection: {str(e)}")


@router.get("/", response_model=List[ConnectionSummary])
async def list_connections(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
) -> List[ConnectionSummary]:
    """List all connections."""
    try:
        stmt = select(Connection).offset(skip).limit(limit).order_by(Connection.created_at.desc())
        result = await db.execute(stmt)
        connections = result.scalars().all()
        
        return [ConnectionSummary.model_validate(conn) for conn in connections]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list connections: {str(e)}")


@router.get("/{connection_id}", response_model=ConnectionResponse)
async def get_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> ConnectionResponse:
    """Get a specific connection by ID."""
    try:
        stmt = select(Connection).where(Connection.id == connection_id)
        result = await db.execute(stmt)
        connection = result.scalar_one_or_none()
        
        if not connection:
            raise NotFoundError(f"Connection with ID {connection_id} not found")
        
        return ConnectionResponse.model_validate(connection)
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Connection not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get connection: {str(e)}")


@router.put("/{connection_id}", response_model=ConnectionResponse)
async def update_connection(
    connection_id: UUID,
    connection_data: ConnectionUpdate,
    db: AsyncSession = Depends(get_db)
) -> ConnectionResponse:
    """Update a connection."""
    try:
        # Check if connection exists
        stmt = select(Connection).where(Connection.id == connection_id)
        result = await db.execute(stmt)
        connection = result.scalar_one_or_none()
        
        if not connection:
            raise NotFoundError(f"Connection with ID {connection_id} not found")
        
        # Update fields
        update_data = connection_data.model_dump(exclude_unset=True)
        if update_data:
            stmt = (
                update(Connection)
                .where(Connection.id == connection_id)
                .values(**update_data)
                .returning(Connection)
            )
            result = await db.execute(stmt)
            connection = result.scalar_one()
            
        await db.commit()
        await db.refresh(connection)
        
        return ConnectionResponse.model_validate(connection)
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Connection not found")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update connection: {str(e)}")


@router.delete("/{connection_id}")
async def delete_connection(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Delete a connection."""
    try:
        # Check if connection exists
        stmt = select(Connection).where(Connection.id == connection_id)
        result = await db.execute(stmt)
        connection = result.scalar_one_or_none()
        
        if not connection:
            raise NotFoundError(f"Connection with ID {connection_id} not found")
        
        # Delete connection
        stmt = delete(Connection).where(Connection.id == connection_id)
        await db.execute(stmt)
        await db.commit()
        
        return {"message": "Connection deleted successfully"}
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Connection not found")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete connection: {str(e)}")


@router.post("/test", response_model=ConnectionTestResponse)
async def test_connection(
    test_request: ConnectionTestRequest,
    db: AsyncSession = Depends(get_db)
) -> ConnectionTestResponse:
    """Test a connection."""
    try:
        connection = None
        
        # Get connection from ID or use provided config
        if test_request.connection_id:
            stmt = select(Connection).where(Connection.id == test_request.connection_id)
            result = await db.execute(stmt)
            connection = result.scalar_one_or_none()
            
            if not connection:
                raise NotFoundError(f"Connection with ID {test_request.connection_id} not found")
        
        elif test_request.connection_config:
            # Create temporary connection for testing
            connection = Connection(
                name=test_request.connection_config.name,
                description=test_request.connection_config.description,
                connection_type=test_request.connection_config.connection_type,
                config=test_request.connection_config.config,
                credentials=test_request.connection_config.credentials,
                file_path=test_request.connection_config.file_path,
            )
        
        if not connection:
            raise HTTPException(status_code=400, detail="No connection specified")
        
        # Test the connection
        data_source = BaseDataSource.create_data_source(connection)
        test_result = await data_source.test_connection()
        
        # Update connection status if this was an existing connection
        if test_request.connection_id and connection:
            new_status = ConnectionStatus.ACTIVE if test_result["success"] else ConnectionStatus.ERROR
            stmt = (
                update(Connection)
                .where(Connection.id == test_request.connection_id)
                .values(
                    status=new_status,
                    last_error=None if test_result["success"] else test_result["message"]
                )
            )
            await db.execute(stmt)
            await db.commit()
        
        return ConnectionTestResponse(**test_result)
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Connection not found")
    except ConnectionError as e:
        return ConnectionTestResponse(
            success=False,
            message=str(e),
            details={"error": str(e)}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to test connection: {str(e)}")


@router.get("/{connection_id}/schema")
async def get_connection_schema(
    connection_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get schema information for a connection."""
    try:
        # Get connection
        stmt = select(Connection).where(Connection.id == connection_id)
        result = await db.execute(stmt)
        connection = result.scalar_one_or_none()
        
        if not connection:
            raise NotFoundError(f"Connection with ID {connection_id} not found")
        
        # Get schema from data source
        data_source = BaseDataSource.create_data_source(connection)
        schema = await data_source.get_schema()
        
        return schema
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Connection not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get schema: {str(e)}")


@router.get("/{connection_id}/preview")
async def get_connection_preview(
    connection_id: UUID,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """Get data preview for a connection."""
    try:
        # Get connection
        stmt = select(Connection).where(Connection.id == connection_id)
        result = await db.execute(stmt)
        connection = result.scalar_one_or_none()
        
        if not connection:
            raise NotFoundError(f"Connection with ID {connection_id} not found")
        
        # Get preview from data source
        data_source = BaseDataSource.create_data_source(connection)
        preview = await data_source.get_preview(limit=limit, offset=offset)
        
        return preview
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Connection not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get preview: {str(e)}")