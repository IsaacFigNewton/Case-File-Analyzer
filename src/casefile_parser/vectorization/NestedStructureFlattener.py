"""
Nested structure flattening for case file data.

Refactored to use modular processors and aggregators for cleaner separation of concerns.
"""

from typing import Dict, Any, List
from enum import Enum
import numpy as np
import pandas as pd
from pydantic import BaseModel


class FieldType(Enum):
    """Enum for categorizing field types for statistics computation."""
    INT_FLOAT = "int_float"
    BOOLEAN = "boolean"
    NDARRAY = "ndarray"
    OTHER = "other"

class NestedStructureFlattener:
    """
    Flattens nested Pydantic schema structures into a single Pandas Series,
    computing summary statistics for collections of schema instances.
    """

    def __init__(self):
        """Initialize NestedStructureFlattener with specialized processors."""
        pass

    def _ensure_proper_dtype(self, series: pd.Series) -> pd.Series:
        """
        Ensures pandas Series have appropriate dtypes instead of generic 'object'.

        Args:
            series: Input Series that may have 'object' dtype

        Returns:
            Series with proper numeric dtype if applicable
        """
        # If already numeric, return as-is
        if pd.api.types.is_numeric_dtype(series):
            return series

        # Try to convert object Series to numeric
        if series.dtype == 'object':
            # Attempt numeric conversion
            try:
                # Check if all non-null values are numeric
                non_null_series = series.dropna()
                if len(non_null_series) > 0:
                    # Try converting to numeric, coercing errors
                    converted = pd.to_numeric(non_null_series, errors='coerce')
                    # If conversion succeeded for all values, use it
                    if converted.notna().all():
                        result = pd.to_numeric(series, errors='coerce')
                        # Choose appropriate int/float type
                        if result.notna().any():
                            if (result.dropna() % 1 == 0).all():
                                # All values are integers
                                return result.astype('Int64')  # Nullable integer
                            else:
                                return result.astype('float64')
            except:
                pass

        return series

    def _infer_field_type(self, series: pd.Series) -> FieldType:
        """
        Infers the type category of a series for statistics computation.
        
        Returns:
            FieldType enum: INT_FLOAT, BOOLEAN, NDARRAY, or OTHER
        """
        clean_series = series.dropna()
        # Get first non-null value to determine type
        sample_value = clean_series.dtype if len(clean_series)> 0 else None
        t = type(sample_value)
        quant_dtypes = {pd.Int8Dtype, pd.Int16Dtype, pd.Int32Dtype, pd.Int64Dtype, pd.Float32Dtype, pd.Float64Dtype}
        if t in quant_dtypes:
            return FieldType.INT_FLOAT
            
        elif t == bool:
            return FieldType.BOOLEAN
            
        elif t == np.ndarray:
            return FieldType.NDARRAY
            
        else:
            return FieldType.OTHER


    def _compute_statistics(self, series: pd.Series, field_type: FieldType) -> Dict:
        """
        Computes summary statistics for a series based on its field type.
        
        Args:
            series: Pandas Series containing field values across instances
            field_type: The inferred type category
        
        Returns:
            Dict of statistic names to computed values
        """
        stats = {}
        match field_type:
            case FieldType.INT_FLOAT:
                # Numeric statistics for int/float types
                stats["mean"] = series.mean()
                stats["skew"] = series.skew()
                stats["std"] = series.std()
                stats["max"] = series.max()
                stats["min"] = series.min()
                stats["sum"] = series.sum()
                stats["non_nan_count"] = series.notna().sum()
            
            case FieldType.BOOLEAN:
                # Boolean statistics
                non_nan_values = series.dropna()
                true_count = non_nan_values.sum()
                total_count = len(non_nan_values)
                
                stats["true_ratio"] = true_count / total_count if total_count > 0 else np.nan
                stats["non_nan_count"] = total_count
            
            case FieldType.NDARRAY:
                # Vector statistics (element-wise mean across all arrays)
                non_nan_arrays = [arr for arr in series if arr != np.nan]
                
                if len(non_nan_arrays) > 0:
                    stacked = np.stack(non_nan_arrays)
                    stats["mean"] = np.mean(stacked, axis=0)  # Returns mean vector
                else:
                    stats["mean"] = np.nan
                    stats["non_nan_count"] = len(non_nan_arrays)
            
            case _:
                # for other types, only track count (or skip)
                stats["non_nan_count"] = series.notna().sum()
        
        return stats
    
    
    def apply_catamorphism(self, prefix: str, schema_instances: List[BaseModel]) -> Dict:
        """
        Folds a list of schema instances into aggregated statistics.
        
        Args:
            prefix: The name of the field containing the current schema list
            schema_instances: List of Pydantic schema instances to fold
        
        Returns:
            Dict of prefixed field names to their aggregated statistics
        """
        aggregated_stats = {}        
        # Create count field for number of folded schemas
        aggregated_stats[f"{prefix}_count"] = len(schema_instances)
        
        if len(schema_instances) == 0:
            return aggregated_stats
        
        # Step 1: Recursively flatten each schema instance
        flattened_instances = []
        for instance in schema_instances:
            # flatten the instance
            flattened_series = self(instance)
            # add it to the list of flattened instances
            flattened_instances.append(flattened_series)
        
        # Step 2: Combine flattened instances into DataFrame for aggregation
        instances_df = pd.DataFrame(flattened_instances)
        
        # Step 3: Aggregate fields across instances based on type
        for column_name in instances_df.columns:
            column_data = instances_df[column_name]
            field_type = self._infer_field_type(column_data)
            
            stats = self._compute_statistics(column_data, field_type)
            
            # Prefix each statistic with the field context
            for stat_name, stat_value in stats.items():
                aggregated_stats[f"{prefix}_{column_name}_{stat_name}"] = stat_value
        
        return aggregated_stats
    

    def __call__(self, schema_instance: BaseModel) -> pd.Series:
        """
        Main entry point: processes a schema instance and returns a flattened Series.
        
        Args:
            schema_instance: A Pydantic schema instance (e.g., CaseFileVectorized)
        
        Returns:
            pd.Series containing all flattened fields and computed statistics
        """
        non_schema_fields = {}
        schema_fields = {}
        schema_list_fields = {}
        
        # Step 1: Iterate over all fields in the schema instance,
        #   grouping them based on their decomposition complexity
        for field_name, field_value in schema_instance.model_dump().items():
            
            # Collect lists of nested schemas for catamorphism
            if isinstance(field_value, list)\
                    and len(field_value) > 0\
                    and issubclass(type(field_value[0]), BaseModel):
                schema_list_fields[field_name] = field_value

            # Flatten non-list schema fields (i.e. fields that have single Pydantic schema instances)
            elif issubclass(type(field_value), BaseModel):
                schema_fields[field_name] = field_value
            
            # Flatten, concatenate the rows of pandas Series fields (i.e. fields that have a pandas Series as their value)
            elif isinstance(field_value, pd.Series):
                for row_idx, row_value in field_value.items():
                    non_schema_fields[f"{field_name}_{row_idx}"] = row_value

            # Concatenate primitive/non-schema fields directly
            else:
                non_schema_fields[field_name] = field_value
        
        # Step 2: Convert non-schema fields to Pandas Series
        non_schema_series = pd.Series(non_schema_fields)
        
        # Step 3: Flatten singleton schema instances
        schema_results = dict()
        for field_name, field_value in schema_fields.items():
            flattened_schema = self(field_value)  # Returns a pd.Series
            schema_results.update({
                f"{field_name}_{k}": v
                for k, v in flattened_schema.items()  # Need .items() to iterate over Series
            })
        schema_series = pd.Series(schema_results)

        # Step 4: Apply catamorphism to each list of schema instances
        catamorphism_results = {}
        for field_name, schema_list in schema_list_fields.items():
            flattened_stats = self.apply_catamorphism(field_name, schema_list)
            catamorphism_results.update(flattened_stats)
        catamorphism_series = pd.Series(catamorphism_results)
        
        # Step 5: Compose final result by concatenating all series
        result = pd.concat([non_schema_series, schema_series, catamorphism_series])

        # Step 6: Ensure proper dtypes (convert 'object' to numeric where applicable)
        result = self._ensure_proper_dtype(result)

        return result