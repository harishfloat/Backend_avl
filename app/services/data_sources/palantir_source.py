"""
Palantir data source implementation.
"""
from typing import Any, Dict, List, Optional

import pandas as pd
import httpx

from app.core.exceptions import ConnectionError, QueryExecutionError
from app.services.data_sources.base import BaseDataSource


class PalantirDataSource(BaseDataSource):
    """Palantir data source implementation."""
    
    def __init__(self, connection):
        super().__init__(connection)
        self._client: Optional[httpx.AsyncClient] = None
        self._access_token: Optional[str] = None
    
    def _validate_connection(self) -> None:
        """Validate Palantir connection configuration."""
        super()._validate_connection()
        
        config = self.connection.config
        required_fields = ["hostname", "dataset_rid", "client_id", "client_secret"]
        
        for field in required_fields:
            if not config.get(field):
                raise ConnectionError(f"{field} is required for Palantir connections")
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get authenticated HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=f"https://{self.connection.config['hostname']}",
                timeout=30.0,
                headers={"Content-Type": "application/json"}
            )
        return self._client
    
    async def _authenticate(self) -> str:
        """Authenticate with Palantir and get access token."""
        if self._access_token:
            return self._access_token
        
        client = await self._get_client()
        config = self.connection.config
        
        try:
            response = await client.post("/multipass/api/oauth2/token", json={
                "grant_type": "client_credentials",
                "client_id": config["client_id"],
                "client_secret": config["client_secret"]
            })
            
            if response.status_code != 200:
                raise ConnectionError(f"Authentication failed: {response.text}")
            
            token_data = response.json()
            self._access_token = token_data["access_token"]
            
            # Set authorization header for future requests
            self._client.headers["Authorization"] = f"Bearer {self._access_token}"
            
            return self._access_token
            
        except httpx.RequestError as e:
            raise ConnectionError(f"Failed to authenticate with Palantir: {str(e)}")
    
    async def test_connection(self) -> Dict[str, Any]:
        """Test Palantir connection."""
        try:
            await self._authenticate()
            
            # Try to get dataset info
            client = await self._get_client()
            config = self.connection.config
            
            response = await client.get(
                f"/api/v1/datasets/{config['dataset_rid']}/info"
            )
            
            if response.status_code == 200:
                dataset_info = response.json()
                return {
                    "success": True,
                    "message": "Successfully connected to Palantir",
                    "details": {
                        "hostname": config["hostname"],
                        "dataset_rid": config["dataset_rid"],
                        "dataset_name": dataset_info.get("name", "Unknown"),
                        "branch": config.get("branch", "master")
                    }
                }
            else:
                return {
                    "success": False,
                    "message": f"Failed to access dataset: {response.text}",
                    "details": {"status_code": response.status_code}
                }
                
        except Exception as e:
            return {
                "success": False,
                "message": f"Connection test failed: {str(e)}",
                "details": {"error": str(e)}
            }
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get Palantir dataset schema."""
        try:
            await self._authenticate()
            client = await self._get_client()
            config = self.connection.config
            
            # Get dataset schema
            response = await client.get(
                f"/api/v1/datasets/{config['dataset_rid']}/schema",
                params={"branch": config.get("branch", "master")}
            )
            
            if response.status_code != 200:
                raise ConnectionError(f"Failed to get schema: {response.text}")
            
            schema_data = response.json()
            
            # Convert Palantir schema to our format
            columns = []
            for field in schema_data.get("fields", []):
                columns.append({
                    "name": field["name"],
                    "dtype": field["type"],
                    "nullable": field.get("nullable", True),
                    "description": field.get("description")
                })
            
            return {
                "tables": [{
                    "name": schema_data.get("name", "palantir_dataset"),
                    "type": "palantir_dataset",
                    "columns": columns,
                    "row_count": None  # Palantir doesn't always provide row count
                }],
                "total_tables": 1,
                "dataset_info": {
                    "rid": config["dataset_rid"],
                    "branch": config.get("branch", "master"),
                    "hostname": config["hostname"]
                }
            }
            
        except Exception as e:
            raise ConnectionError(f"Failed to get schema: {str(e)}")
    
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """Execute query on Palantir dataset."""
        try:
            await self._authenticate()
            client = await self._get_client()
            config = self.connection.config
            
            # Prepare query payload
            query_payload = {
                "query": query,
                "branch": config.get("branch", "master")
            }
            
            if parameters:
                query_payload["parameters"] = parameters
            
            if limit:
                query_payload["limit"] = limit
            
            # Execute query
            response = await client.post(
                f"/api/v1/datasets/{config['dataset_rid']}/query",
                json=query_payload
            )
            
            if response.status_code != 200:
                raise QueryExecutionError(f"Query execution failed: {response.text}")
            
            result_data = response.json()
            
            # Convert to DataFrame format
            if "data" in result_data:
                df = pd.DataFrame(result_data["data"])
                return {
                    **self._dataframe_to_dict(df),
                    "query_id": result_data.get("queryId"),
                    "execution_time_ms": result_data.get("executionTimeMs")
                }
            else:
                return {
                    "data": [],
                    "columns": [],
                    "row_count": 0,
                    "query_id": result_data.get("queryId")
                }
                
        except Exception as e:
            raise QueryExecutionError(f"Failed to execute query: {str(e)}")
    
    async def get_preview(
        self,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Get preview of Palantir dataset."""
        try:
            # Use a simple SELECT query to get preview data
            query = f"SELECT * FROM dataset LIMIT {limit}"
            if offset > 0:
                query += f" OFFSET {offset}"
            
            result = await self.execute_query(query, limit=limit)
            
            # Add preview-specific metadata
            result["has_more"] = len(result.get("data", [])) == limit
            
            return result
            
        except Exception as e:
            raise QueryExecutionError(f"Failed to get preview: {str(e)}")
    
    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
            self._access_token = None
    
    def __del__(self):
        """Cleanup when object is destroyed."""
        if self._client:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self.close())
                else:
                    asyncio.run(self.close())
            except:
                pass  # Ignore errors during cleanup