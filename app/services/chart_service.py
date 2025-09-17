"""
Chart generation and management service.
"""
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from app.core.exceptions import ValidationError
from app.services.ai_service import AIService

logger = logging.getLogger(__name__)


class ChartService:
    """Service for generating and managing charts."""
    
    def __init__(self):
        """Initialize chart service."""
        self.ai_service = AIService()
        self.supported_chart_types = {
            "bar": {"name": "Bar Chart", "categories": ["categorical", "comparison"]},
            "line": {"name": "Line Chart", "categories": ["time_series", "continuous"]},
            "scatter": {"name": "Scatter Plot", "categories": ["correlation", "numeric"]},
            "pie": {"name": "Pie Chart", "categories": ["categorical", "parts_of_whole"]},
            "doughnut": {"name": "Doughnut Chart", "categories": ["categorical", "parts_of_whole"]},
            "area": {"name": "Area Chart", "categories": ["time_series", "cumulative"]},
            "histogram": {"name": "Histogram", "categories": ["distribution", "numeric"]},
            "box": {"name": "Box Plot", "categories": ["distribution", "statistical"]},
            "heatmap": {"name": "Heatmap", "categories": ["correlation", "matrix"]},
            "radar": {"name": "Radar Chart", "categories": ["multivariate", "comparison"]}
        }
    
    async def generate_chart_from_question(
        self,
        question: str,
        data: Dict[str, Any],
        chart_type: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate a chart configuration from a natural language question.
        
        Args:
            question: Natural language question about the data
            data: Data to visualize
            chart_type: Optional specific chart type
            context: Optional context information
            
        Returns:
            Complete chart configuration
        """
        try:
            # Validate inputs
            if not data or not data.get("data"):
                raise ValidationError("No data provided for chart generation")
            
            # Use AI service to generate chart
            chart_result = await self.ai_service.generate_chart(
                question=question,
                data=data,
                chart_type=chart_type,
                context=context
            )
            
            # Enhance chart with actual data
            enhanced_chart = self._enhance_chart_with_data(chart_result, data, question)
            
            # Validate and optimize chart configuration
            validated_chart = self._validate_and_optimize_chart(enhanced_chart)
            
            return validated_chart
            
        except Exception as e:
            logger.error(f"Chart generation failed: {e}")
            # Return fallback chart
            return self._create_fallback_chart(data, chart_type, str(e))
    
    async def suggest_charts(
        self,
        data: Dict[str, Any],
        question: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Suggest appropriate chart types for the given data.
        
        Args:
            data: Data to analyze
            question: Optional question context
            
        Returns:
            List of suggested chart configurations
        """
        try:
            # Get AI suggestions
            ai_suggestions = await self.ai_service.suggest_visualizations(data, question)
            
            # Enhance suggestions with actual chart configs
            enhanced_suggestions = []
            for suggestion in ai_suggestions:
                enhanced_suggestion = await self._create_chart_from_suggestion(suggestion, data)
                enhanced_suggestions.append(enhanced_suggestion)
            
            return enhanced_suggestions
            
        except Exception as e:
            logger.error(f"Chart suggestion failed: {e}")
            return self._create_fallback_suggestions(data)
    
    def create_chart(
        self,
        chart_type: str,
        data: Dict[str, Any],
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create a chart with specific type and configuration.
        
        Args:
            chart_type: Type of chart to create
            data: Data to visualize
            config: Optional chart configuration
            
        Returns:
            Chart configuration
        """
        try:
            # Validate chart type
            if chart_type not in self.supported_chart_types:
                raise ValidationError(f"Unsupported chart type: {chart_type}")
            
            # Create base configuration
            base_config = self._create_base_chart_config(chart_type, data)
            
            # Apply custom configuration
            if config:
                base_config = self._merge_chart_configs(base_config, config)
            
            # Validate and return
            return self._validate_and_optimize_chart(base_config)
            
        except Exception as e:
            logger.error(f"Chart creation failed: {e}")
            return self._create_fallback_chart(data, chart_type, str(e))
    
    def get_supported_chart_types(self) -> Dict[str, Any]:
        """Get list of supported chart types with metadata."""
        return self.supported_chart_types
    
    def _enhance_chart_with_data(
        self,
        chart_result: Dict[str, Any],
        data: Dict[str, Any],
        question: str
    ) -> Dict[str, Any]:
        """Enhance AI-generated chart with actual data."""
        try:
            chart_config = chart_result.get("chart_config", {})
            df = pd.DataFrame(data["data"])
            
            # Determine best columns for the chart based on question and data
            columns_info = self._analyze_columns_for_chart(df, question)
            
            # Update chart data based on chart type
            chart_type = chart_config.get("type", "bar")
            
            if chart_type in ["bar", "line"]:
                chart_config = self._configure_bar_line_chart(chart_config, df, columns_info)
            elif chart_type in ["pie", "doughnut"]:
                chart_config = self._configure_pie_chart(chart_config, df, columns_info)
            elif chart_type == "scatter":
                chart_config = self._configure_scatter_chart(chart_config, df, columns_info)
            elif chart_type == "histogram":
                chart_config = self._configure_histogram(chart_config, df, columns_info)
            elif chart_type == "box":
                chart_config = self._configure_box_plot(chart_config, df, columns_info)
            elif chart_type == "heatmap":
                chart_config = self._configure_heatmap(chart_config, df, columns_info)
            
            # Update the result
            chart_result["chart_config"] = chart_config
            chart_result["data_columns"] = list(df.columns)
            chart_result["row_count"] = len(df)
            
            return chart_result
            
        except Exception as e:
            logger.error(f"Chart enhancement failed: {e}")
            return chart_result
    
    def _analyze_columns_for_chart(self, df: pd.DataFrame, question: str) -> Dict[str, Any]:
        """Analyze DataFrame columns to determine best chart configuration."""
        columns_info = {
            "numeric": [],
            "categorical": [],
            "datetime": [],
            "text": [],
            "recommended_x": None,
            "recommended_y": None,
            "recommended_group": None
        }
        
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                columns_info["numeric"].append({
                    "name": col,
                    "min": float(df[col].min()),
                    "max": float(df[col].max()),
                    "mean": float(df[col].mean()),
                    "unique_count": df[col].nunique()
                })
            elif pd.api.types.is_datetime64_any_dtype(df[col]):
                columns_info["datetime"].append({
                    "name": col,
                    "min": str(df[col].min()),
                    "max": str(df[col].max()),
                    "unique_count": df[col].nunique()
                })
            elif df[col].nunique() < 20:  # Likely categorical
                columns_info["categorical"].append({
                    "name": col,
                    "unique_count": df[col].nunique(),
                    "values": df[col].unique().tolist()[:10]  # First 10 values
                })
            else:
                columns_info["text"].append({
                    "name": col,
                    "unique_count": df[col].nunique()
                })
        
        # Make recommendations based on data types
        if columns_info["datetime"]:
            columns_info["recommended_x"] = columns_info["datetime"][0]["name"]
        elif columns_info["categorical"]:
            columns_info["recommended_x"] = columns_info["categorical"][0]["name"]
        
        if columns_info["numeric"]:
            columns_info["recommended_y"] = columns_info["numeric"][0]["name"]
        
        if len(columns_info["categorical"]) > 1:
            columns_info["recommended_group"] = columns_info["categorical"][1]["name"]
        
        return columns_info
    
    def _configure_bar_line_chart(
        self,
        config: Dict[str, Any],
        df: pd.DataFrame,
        columns_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Configure bar or line chart with actual data."""
        x_col = columns_info["recommended_x"] or df.columns[0]
        y_col = columns_info["recommended_y"] or df.columns[-1]
        
        # Group and aggregate data if needed
        if pd.api.types.is_numeric_dtype(df[y_col]):
            grouped = df.groupby(x_col)[y_col].sum().reset_index()
        else:
            grouped = df[x_col].value_counts().reset_index()
            grouped.columns = [x_col, 'count']
            y_col = 'count'
        
        config["data"] = {
            "labels": grouped[x_col].astype(str).tolist(),
            "datasets": [{
                "label": y_col.replace('_', ' ').title(),
                "data": grouped[y_col].tolist(),
                "backgroundColor": self._generate_colors(len(grouped)),
                "borderColor": self._generate_border_colors(len(grouped)),
                "borderWidth": 1
            }]
        }
        
        # Update axes
        config.setdefault("options", {}).setdefault("scales", {})
        config["options"]["scales"]["x"] = {
            "title": {"display": True, "text": x_col.replace('_', ' ').title()}
        }
        config["options"]["scales"]["y"] = {
            "title": {"display": True, "text": y_col.replace('_', ' ').title()}
        }
        
        return config
    
    def _configure_pie_chart(
        self,
        config: Dict[str, Any],
        df: pd.DataFrame,
        columns_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Configure pie chart with actual data."""
        # Use categorical column for pie chart
        if columns_info["categorical"]:
            col = columns_info["categorical"][0]["name"]
            data = df[col].value_counts()
        elif columns_info["numeric"]:
            # Use numeric column, group by ranges
            col = columns_info["numeric"][0]["name"]
            data = pd.cut(df[col], bins=5).value_counts()
        else:
            # Fallback
            col = df.columns[0]
            data = df[col].value_counts()
        
        # config["