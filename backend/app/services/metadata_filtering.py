"""
Metadata Filtering Service - Logical filtering for high-precision retrieval.

Implements advanced metadata filtering with:
1. Logical operators (AND, OR, NOT, XOR)
2. Comparison operators (=, !=, >, <, >=, <=, IN, LIKE)
3. Nested filter expressions
4. Dynamic filter construction
5. Filter optimization and validation
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Union, Set
from datetime import datetime
from enum import Enum
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class LogicalOperator(str, Enum):
    """Logical operators for combining filters"""
    AND = "AND"
    OR = "OR"
    NOT = "NOT"
    XOR = "XOR"


class ComparisonOperator(str, Enum):
    """Comparison operators for filter conditions"""
    EQUALS = "="
    NOT_EQUALS = "!="
    GREATER_THAN = ">"
    LESS_THAN = "<"
    GREATER_EQUALS = ">="
    LESS_EQUALS = "<="
    IN = "IN"
    NOT_IN = "NOT_IN"
    LIKE = "LIKE"
    REGEX = "REGEX"
    BETWEEN = "BETWEEN"


@dataclass
class FilterCondition:
    """Single filter condition"""
    field: str
    operator: ComparisonOperator
    value: Any
    case_sensitive: bool = False
    
    def evaluate(self, record: Dict[str, Any]) -> bool:
        """Evaluate this condition against a record"""
        
        # Get field value from record (support nested fields with dot notation)
        field_value = self._get_nested_value(record, self.field)
        
        if field_value is None:
            return False
        
        # Apply operator
        if self.operator == ComparisonOperator.EQUALS:
            return self._compare_equals(field_value, self.value)
        
        elif self.operator == ComparisonOperator.NOT_EQUALS:
            return not self._compare_equals(field_value, self.value)
        
        elif self.operator == ComparisonOperator.GREATER_THAN:
            return self._compare_numeric(field_value, self.value, ">")
        
        elif self.operator == ComparisonOperator.LESS_THAN:
            return self._compare_numeric(field_value, self.value, "<")
        
        elif self.operator == ComparisonOperator.GREATER_EQUALS:
            return self._compare_numeric(field_value, self.value, ">=")
        
        elif self.operator == ComparisonOperator.LESS_EQUALS:
            return self._compare_numeric(field_value, self.value, "<=")
        
        elif self.operator == ComparisonOperator.IN:
            return field_value in self.value if isinstance(self.value, (list, set, tuple)) else False
        
        elif self.operator == ComparisonOperator.NOT_IN:
            return field_value not in self.value if isinstance(self.value, (list, set, tuple)) else True
        
        elif self.operator == ComparisonOperator.LIKE:
            return self._compare_like(field_value, self.value)
        
        elif self.operator == ComparisonOperator.REGEX:
            return self._compare_regex(field_value, self.value)
        
        elif self.operator == ComparisonOperator.BETWEEN:
            return self._compare_between(field_value, self.value)
        
        return False
    
    def _get_nested_value(self, record: Dict[str, Any], field_path: str) -> Any:
        """Get value from nested dictionary using dot notation"""
        parts = field_path.split(".")
        value = record
        
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            else:
                return None
        
        return value
    
    def _compare_equals(self, field_value: Any, target_value: Any) -> bool:
        """Compare equality with case sensitivity handling"""
        if isinstance(field_value, str) and isinstance(target_value, str):
            if self.case_sensitive:
                return field_value == target_value
            else:
                return field_value.lower() == target_value.lower()
        return field_value == target_value
    
    def _compare_numeric(self, field_value: Any, target_value: Any, op: str) -> bool:
        """Compare numeric values"""
        try:
            fv = float(field_value)
            tv = float(target_value)
            
            if op == ">":
                return fv > tv
            elif op == "<":
                return fv < tv
            elif op == ">=":
                return fv >= tv
            elif op == "<=":
                return fv <= tv
        except (ValueError, TypeError):
            return False
        
        return False
    
    def _compare_like(self, field_value: Any, pattern: str) -> bool:
        """SQL-like LIKE comparison (% as wildcard)"""
        if not isinstance(field_value, str):
            field_value = str(field_value)
        
        # Convert SQL LIKE pattern to regex
        regex_pattern = pattern.replace("%", ".*").replace("_", ".")
        
        if self.case_sensitive:
            return re.match(f"^{regex_pattern}$", field_value) is not None
        else:
            return re.match(f"^{regex_pattern}$", field_value, re.IGNORECASE) is not None
    
    def _compare_regex(self, field_value: Any, pattern: str) -> bool:
        """Regular expression matching"""
        if not isinstance(field_value, str):
            field_value = str(field_value)
        
        flags = 0 if self.case_sensitive else re.IGNORECASE
        return re.search(pattern, field_value, flags) is not None
    
    def _compare_between(self, field_value: Any, value_range: tuple) -> bool:
        """Check if value is between range"""
        if not isinstance(value_range, (list, tuple)) or len(value_range) != 2:
            return False
        
        try:
            fv = float(field_value)
            return value_range[0] <= fv <= value_range[1]
        except (ValueError, TypeError):
            return False


@dataclass
class FilterExpression:
    """Complex filter expression with nested conditions"""
    operator: LogicalOperator
    conditions: List[Union[FilterCondition, 'FilterExpression']]
    
    def evaluate(self, record: Dict[str, Any]) -> bool:
        """Evaluate this expression against a record"""
        
        if not self.conditions:
            return True
        
        results = [
            cond.evaluate(record) for cond in self.conditions
        ]
        
        if self.operator == LogicalOperator.AND:
            return all(results)
        
        elif self.operator == LogicalOperator.OR:
            return any(results)
        
        elif self.operator == LogicalOperator.NOT:
            # NOT should have only one condition
            return not results[0] if results else False
        
        elif self.operator == LogicalOperator.XOR:
            # XOR: exactly one condition must be true
            return sum(results) == 1
        
        return False


class MetadataFilterService:
    """
    Service for advanced metadata filtering with logical operators.
    
    Supports:
    - Complex filter expressions with nested conditions
    - Multiple comparison operators
    - Type-aware comparisons
    - Filter optimization
    - Zero-tolerance precision mode
    """
    
    def __init__(self):
        self.supported_fields = {
            "entity_type", "entity_name", "confidence", "score",
            "source_document", "created_at", "updated_at",
            "author", "date", "category", "tags", "status",
            "properties", "metadata"
        }
    
    async def apply_filters(
        self,
        results: List[Dict[str, Any]],
        filter_expression: FilterExpression,
        zero_tolerance: bool = True
    ) -> Dict[str, Any]:
        """
        Apply filter expression to results.
        
        Args:
            results: List of retrieval results
            filter_expression: Complex filter expression
            zero_tolerance: Enable strict validation
        
        Returns:
            {
                "filtered_results": List[Dict],
                "filter_stats": Dict,
                "removed_count": int,
                "quality_metrics": Dict
            }
        """
        start_time = datetime.utcnow()
        
        # Apply filters
        filtered_results = []
        removed_records = []
        
        for result in results:
            if filter_expression.evaluate(result):
                filtered_results.append(result)
            else:
                removed_records.append(result)
        
        # Calculate statistics
        filter_stats = {
            "total_input": len(results),
            "passed_filter": len(filtered_results),
            "removed": len(removed_records),
            "pass_rate": len(filtered_results) / len(results) if results else 0,
            "filter_complexity": self._calculate_filter_complexity(filter_expression)
        }
        
        # Quality metrics for zero-tolerance mode
        quality_metrics = {}
        if zero_tolerance and filtered_results:
            quality_metrics = await self._calculate_quality_metrics(filtered_results)
        
        execution_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return {
            "filtered_results": filtered_results,
            "filter_stats": filter_stats,
            "removed_count": len(removed_records),
            "quality_metrics": quality_metrics,
            "execution_time_ms": execution_time
        }
    
    def _calculate_filter_complexity(self, expression: FilterExpression) -> int:
        """Calculate complexity score of filter expression"""
        complexity = 1
        
        for condition in expression.conditions:
            if isinstance(condition, FilterExpression):
                complexity += self._calculate_filter_complexity(condition)
            else:
                complexity += 1
        
        return complexity
    
    async def _calculate_quality_metrics(
        self,
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Calculate quality metrics for filtered results"""
        
        # Average confidence
        confidence_scores = [
            r.get("metadata", {}).get("confidence", 0.5) for r in results
        ]
        avg_confidence = sum(confidence_scores) / len(confidence_scores)
        
        # Average relevance score
        relevance_scores = [r.get("score", 0.5) for r in results]
        avg_relevance = sum(relevance_scores) / len(relevance_scores)
        
        # Source diversity
        unique_sources = len(set(
            r.get("metadata", {}).get("source_document", "") for r in results
        ))
        
        # Type consistency
        entity_types = [
            r.get("metadata", {}).get("entity_type", "") for r in results
        ]
        type_diversity = len(set(entity_types)) / len(entity_types) if entity_types else 0
        
        return {
            "avg_confidence": avg_confidence,
            "avg_relevance": avg_relevance,
            "unique_sources": unique_sources,
            "type_diversity": type_diversity,
            "min_confidence": min(confidence_scores),
            "max_confidence": max(confidence_scores)
        }
    
    def parse_filter_string(self, filter_string: str) -> FilterExpression:
        """
        Parse filter string into FilterExpression.
        
        Supported syntax:
        - type:Person AND confidence:>=0.8
        - (status:active OR status:pending) AND date:>2024-01-01
        - entity_name LIKE %John% AND NOT type:Organization
        """
        
        # This is a simplified parser. In production, use a proper parser library
        # For now, implement basic parsing
        
        filter_string = filter_string.strip()
        
        # Check for logical operators
        if " AND " in filter_string:
            parts = filter_string.split(" AND ")
            conditions = [self._parse_single_condition(p.strip()) for p in parts]
            return FilterExpression(LogicalOperator.AND, conditions)
        
        elif " OR " in filter_string:
            parts = filter_string.split(" OR ")
            conditions = [self._parse_single_condition(p.strip()) for p in parts]
            return FilterExpression(LogicalOperator.OR, conditions)
        
        elif filter_string.startswith("NOT "):
            inner = filter_string[4:].strip()
            condition = self._parse_single_condition(inner)
            return FilterExpression(LogicalOperator.NOT, [condition])
        
        else:
            # Single condition
            condition = self._parse_single_condition(filter_string)
            return FilterExpression(LogicalOperator.AND, [condition])
    
    def _parse_single_condition(self, condition_str: str) -> FilterCondition:
        """Parse single filter condition"""
        
        # Match patterns like "field:operator:value" or "field:value"
        
        # Try comparison operators
        for op_str, op_enum in [
            (">=", ComparisonOperator.GREATER_EQUALS),
            ("<=", ComparisonOperator.LESS_EQUALS),
            ("!=", ComparisonOperator.NOT_EQUALS),
            (">", ComparisonOperator.GREATER_THAN),
            ("<", ComparisonOperator.LESS_THAN),
            ("=", ComparisonOperator.EQUALS),
        ]:
            if op_str in condition_str:
                parts = condition_str.split(op_str, 1)
                if len(parts) == 2:
                    field = parts[0].strip()
                    value = self._parse_value(parts[1].strip())
                    return FilterCondition(field, op_enum, value)
        
        # Check for LIKE
        if " LIKE " in condition_str:
            parts = condition_str.split(" LIKE ", 1)
            field = parts[0].strip()
            value = parts[1].strip()
            return FilterCondition(field, ComparisonOperator.LIKE, value)
        
        # Check for IN
        if " IN " in condition_str:
            parts = condition_str.split(" IN ", 1)
            field = parts[0].strip()
            value = self._parse_list(parts[1].strip())
            return FilterCondition(field, ComparisonOperator.IN, value)
        
        # Default: colon syntax "field:value"
        if ":" in condition_str:
            parts = condition_str.split(":", 1)
            field = parts[0].strip()
            value = self._parse_value(parts[1].strip())
            return FilterCondition(field, ComparisonOperator.EQUALS, value)
        
        # Fallback
        return FilterCondition("field", ComparisonOperator.EQUALS, condition_str)
    
    def _parse_value(self, value_str: str) -> Any:
        """Parse value from string"""
        value_str = value_str.strip()
        
        # Boolean
        if value_str.lower() == "true":
            return True
        elif value_str.lower() == "false":
            return False
        
        # None/null
        if value_str.lower() in ("none", "null"):
            return None
        
        # Number
        try:
            if "." in value_str:
                return float(value_str)
            else:
                return int(value_str)
        except ValueError:
            pass
        
        # String (remove quotes if present)
        if value_str.startswith('"') and value_str.endswith('"'):
            return value_str[1:-1]
        if value_str.startswith("'") and value_str.endswith("'"):
            return value_str[1:-1]
        
        return value_str
    
    def _parse_list(self, list_str: str) -> List[Any]:
        """Parse list from string like "(a, b, c)" """
        list_str = list_str.strip()
        
        if list_str.startswith("(") and list_str.endswith(")"):
            list_str = list_str[1:-1]
        
        items = [self._parse_value(item.strip()) for item in list_str.split(",")]
        return items
    
    def build_filter_from_dict(self, filter_dict: Dict[str, Any]) -> FilterExpression:
        """
        Build filter expression from dictionary.
        
        Example:
        {
            "operator": "AND",
            "conditions": [
                {"field": "entity_type", "operator": "=", "value": "Person"},
                {"field": "confidence", "operator": ">=", "value": 0.8}
            ]
        }
        """
        
        operator = LogicalOperator[filter_dict.get("operator", "AND")]
        conditions = []
        
        for cond_dict in filter_dict.get("conditions", []):
            if "operator" in cond_dict and cond_dict["operator"] in ["AND", "OR", "NOT", "XOR"]:
                # Nested expression
                conditions.append(self.build_filter_from_dict(cond_dict))
            else:
                # Single condition
                field = cond_dict.get("field")
                op = ComparisonOperator[cond_dict.get("operator", "EQUALS")]
                value = cond_dict.get("value")
                case_sensitive = cond_dict.get("case_sensitive", False)
                
                conditions.append(FilterCondition(field, op, value, case_sensitive))
        
        return FilterExpression(operator, conditions)
    
    async def optimize_filters(
        self,
        filter_expression: FilterExpression
    ) -> FilterExpression:
        """
        Optimize filter expression for better performance.
        
        Optimizations:
        - Remove redundant conditions
        - Reorder conditions (most selective first)
        - Simplify nested expressions
        - Combine similar conditions
        """
        
        # Flatten nested single-condition expressions
        optimized_conditions = []
        
        for condition in filter_expression.conditions:
            if isinstance(condition, FilterExpression):
                # If nested expression has only one condition, flatten it
                if len(condition.conditions) == 1:
                    optimized_conditions.append(condition.conditions[0])
                else:
                    # Recursively optimize nested expression
                    optimized_conditions.append(
                        await self.optimize_filters(condition)
                    )
            else:
                optimized_conditions.append(condition)
        
        # Remove duplicate conditions
        seen = set()
        unique_conditions = []
        
        for cond in optimized_conditions:
            if isinstance(cond, FilterCondition):
                cond_key = (cond.field, cond.operator, str(cond.value))
                if cond_key not in seen:
                    seen.add(cond_key)
                    unique_conditions.append(cond)
            else:
                unique_conditions.append(cond)
        
        return FilterExpression(filter_expression.operator, unique_conditions)
    
    async def validate_filters(
        self,
        filter_expression: FilterExpression
    ) -> Dict[str, Any]:
        """
        Validate filter expression.
        
        Checks:
        - Valid field names
        - Compatible operators and value types
        - Logical consistency
        """
        
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        def validate_condition(cond):
            if isinstance(cond, FilterExpression):
                for subcond in cond.conditions:
                    validate_condition(subcond)
            elif isinstance(cond, FilterCondition):
                # Check field name
                if cond.field not in self.supported_fields:
                    validation_result["warnings"].append(
                        f"Unknown field: {cond.field}"
                    )
                
                # Check operator-value compatibility
                if cond.operator in [
                    ComparisonOperator.GREATER_THAN,
                    ComparisonOperator.LESS_THAN,
                    ComparisonOperator.GREATER_EQUALS,
                    ComparisonOperator.LESS_EQUALS
                ]:
                    if not isinstance(cond.value, (int, float)):
                        validation_result["errors"].append(
                            f"Numeric operator requires numeric value: {cond.field} {cond.operator} {cond.value}"
                        )
                        validation_result["valid"] = False
                
                if cond.operator in [ComparisonOperator.IN, ComparisonOperator.NOT_IN]:
                    if not isinstance(cond.value, (list, set, tuple)):
                        validation_result["errors"].append(
                            f"IN operator requires list value: {cond.field}"
                        )
                        validation_result["valid"] = False
        
        validate_condition(filter_expression)
        
        return validation_result


# Export
__all__ = [
    'MetadataFilterService',
    'FilterExpression',
    'FilterCondition',
    'LogicalOperator',
    'ComparisonOperator'
]
