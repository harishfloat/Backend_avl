"""
JSON data source implementation.
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from jsonpath_ng import parse as jsonpath_parse

from app.core.exceptions import ConnectionError, FileProcessingError, QueryExecutionError
from app.services.data_sources.base import BaseDataSource


class JSONDataSource(BaseDataSource):
    """JSON data source implementation."""
    
    def __init__(self, connection):
        super().__init__(connection)
        self._data: Optional[Any] = None
        self._df: Optional[pd.DataFrame] = None
    
    def _validate_connection(self) -> None:
        """Validate JSON connection configuration."""
        super()._validate_connection()
        
        config = self.connection.config
        if not config.get("file_path"):
            raise ConnectionError("file_path is required for JSON connections")
        
        file_path = Path(config["file_path"])
        if not file_path.exists():
            raise ConnectionError(f"JSON file not found: {file_path}")
        
        if not file_path.is_file():
            raise ConnectionError(f"Path is not a file: {file_path}")
        
        # Check file extension
        if file_path.suffix.lower() not in ['.json', '.jsonl']:
            raise ConnectionError(f"Unsupported file format: {file_path.suffix}")
    
    async def _load_data(self) -> Any:
        """Load JSON data if not already loaded."""
        if self._data is not None:
            return self._data
        
        try:
            config = self.connection.config
            file_path = config["file_path"]
            encoding = config.get("encoding", "utf-8")
            
            with open(file_path, 'r', encoding=encoding) as f:
                if file_path.endswith('.jsonl'):
                    # JSON Lines format
                    self._data = [json.loads(line) for line in f if line.strip()]
                else:
                    # Regular JSON
                    self._data = json.load(f)
            
            return self._data
            
        except json.JSONDecodeError as e:
            raise FileProcessingError(f"Invalid JSON format: {str(e)}")
        except Exception as e:
            raise FileProcessingError(f"Failed to load JSON file: {str(e)}")
    
    async def _load_dataframe(self) -> pd.DataFrame:
        """Convert JSON data to DataFrame."""
        if self._df is not None:
            return self._df
        
        data = await self._load_data()
        config = self.connection.config
        
        try:
            # Apply JSONPath if specified
            if config.get("json_path"):
                jsonpath_expr = jsonpath_parse(config["json_path"])
                matches = [match.value for match in jsonpath_expr.find(data)]
                if matches:
                    data = matches[0] if len(matches) == 1 else matches
            
            # Convert to DataFrame
            if isinstance(data, list):
                # List of records
                self._df = pd.json_normalize(data)
            elif isinstance(data, dict):
                # Single record or nested structure
                if all(isinstance(v, (list, dict)) for v in data.values()):
                    # Nested structure - try to find tabular data
                    tabular_data = self._extract_tabular_data(data)
                    self._df = pd.json_normalize(tabular_data)
                else:
                    # Single record
                    self._df = pd.json_normalize([data])
            else:
                raise FileProcessingError("JSON data is not in a supported tabular format")
            
            return self._df
            
        except Exception as e:
            raise FileProcessingError(f"Failed to convert JSON to DataFrame: {str(e)}")
    
    def _extract_tabular_data(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract tabular data from nested JSON structure."""
        # Look for arrays that might contain tabular data
        for key, value in data.items():
            if isinstance(value, list) and value:
                # Check if list contains objects (potential table rows)
                if isinstance(value[0], dict):
                    return value
        
        # If no obvious tabular data found, return the original structure
        return [data]
    
    async def test_connection(self) -> Dict[str, Any]:
        """Test JSON file connection."""
        try:
            data = await self._load_data()
            df = await self._load_dataframe()
            
            return {
                "success": True,
                "message": "JSON file loaded successfully",
                "details": {
                    "file_path": self.connection.config["file_path"],
                    "data_type": type(data).__name__,
                    "rows": len(df),
                    "columns": len(df.columns),
                    "size_mb": round(os.path.getsize(self.connection.config["file_path"]) / (1024 * 1024), 2),
                    "json_path": self.connection.config.get("json_path"),
                },
                "data_preview": self._dataframe_to_dict(df.head(5))
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"Failed to connect to JSON file: {str(e)}",
                "details": {"error": str(e)}
            }
    
    async def get_schema(self) -> Dict[str, Any]:
        """Get JSON file schema."""
        df = await self._load_dataframe()
        data = await self._load_data()
        
        return {
            "tables": [{
                "name": Path(self.connection.config["file_path"]).stem,
                "type": "json_file",
                "columns": self._get_column_info(df),
                "row_count": len(df)
            }],
            "total_tables": 1,
            "file_info": {
                "path": self.connection.config["file_path"],
                "size": os.path.getsize(self.connection.config["file_path"]),
                "encoding": self.connection.config.get("encoding", "utf-8"),
                "data_type": type(data).__name__,
                "json_path": self.connection.config.get("json_path")
            }
        }
    
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """Execute query on JSON data."""
        try:
            df = await self._load_dataframe()
            
            # For JSON, we'll interpret the query as pandas operations
            result_df = self._execute_pandas_query(df, query, parameters)
            
            # Apply limit if specified
            if limit:
                result_df = result_df.head(limit)
            
            return self._dataframe_to_dict(result_df)
            
        except Exception as e:
            raise QueryExecutionError(f"Failed to execute query: {str(e)}")
    
    def _execute_pandas_query(
        self,
        df: pd.DataFrame,
        query: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> pd.DataFrame:
        """Execute pandas query operations."""
        query_lower = query.lower().strip()
        
        # Handle JSONPath queries
        if query.startswith("$.") or query.startswith("$["):
            return self._handle_jsonpath_query(query)
        
        # Handle simple SELECT operations
        if query_lower.startswith("select"):
            return self._handle_select_query(df, query)
        
        # Handle pandas query() method
        if "where" in query_lower or any(op in query_lower for op in ["==", "!=", ">", "<", ">=", "<="]):
            return self._handle_filter_query(df, query)
        
        # Default: return original dataframe
        return df
    
    def _handle_jsonpath_query(self, query: str) -> pd.DataFrame:
        """Handle JSONPath queries."""
        try:
            data = self._data
            jsonpath_expr = jsonpath_parse(query)
            matches = [match.value for match in jsonpath_expr.find(data)]
            
            if not matches:
                return pd.DataFrame()
            
            # Convert matches to DataFrame
            if isinstance(matches[0], dict):
                return pd.json_normalize(matches)
            elif isinstance(matches[0], list):
                # Flatten list of lists
                flattened = []
                for match in matches:
                    if isinstance(match, list):
                        flattened.extend(match)
                    else:
                        flattened.append(match)
                return pd.json_normalize(flattened)
            else:
                # Simple values
                return pd.DataFrame({"value": matches})
                
        except Exception:
            return pd.DataFrame()
    
    def _handle_select_query(self, df: pd.DataFrame, query: str) -> pd.DataFrame:
        """Handle SELECT queries."""
        query_lower = query.lower()
        
        if "select *" in query_lower:
            return df
        
        # Extract column names (simplified)
        if "select" in query_lower:
            try:
                select_part = query.split("FROM")[0] if "FROM" in query.upper() else query
                columns_part = select_part.replace("SELECT", "").replace("select", "").strip()
                
                if columns_part and columns_part != "*":
                    columns = [col.strip().strip("[]\"'") for col in columns_part.split(",")]
                    # Filter valid columns
                    valid_columns = [col for col in columns if col in df.columns]
                    if valid_columns:
                        return df[valid_columns]
            except:
                pass
        
        return df
    
    def _handle_filter_query(self, df: pd.DataFrame, query: str) -> pd.DataFrame:
        """Handle filtering queries."""
        try:
            # Use pandas query method for filtering
            return df.query(query)
        except Exception:
            # If pandas query fails, return original dataframe
            return df
    
    async def get_preview(
        self,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Get preview of JSON data."""
        df = await self._load_dataframe()
        
        # Apply limit and offset
        preview_df = self._apply_limit_offset(df, limit, offset)
        
        return {
            **self._dataframe_to_dict(preview_df),
            "total_rows": len(df),
            "has_more": offset + len(preview_df) < len(df),
            "json_path": self.connection.config.get("json_path")
        }