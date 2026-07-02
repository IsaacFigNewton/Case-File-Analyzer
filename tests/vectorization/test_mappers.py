"""
Unit tests for ObjectMapper and NestedStructureFlattener.

Tests the mapping of ObjectParsed instances to ObjectVectorized,
and flattening of vectorized objects into pandas Series.
"""

import pytest
import pandas as pd
import numpy as np

from casefile_parser.parsing_schemas.json_parser.types.Stringlike import Stringlike
from casefile_parser.parsing_schemas.json_parser.ObjectParsed import ObjectParsed

from casefile_parser.schema_maps.ObjectMapper import ObjectMapper

from casefile_parser.vectorization_schemas.ObjectVectorized import ObjectVectorized

from casefile_parser.vectorization.NestedStructureFlattener import NestedStructureFlattener


class TestObjectMapper:
    """Test ObjectMapper and NestedStructureFlattener integration."""

    @pytest.fixture
    def mapper(self):
        """Create ObjectMapper instance."""
        return ObjectMapper()

    @pytest.fixture
    def flattener(self):
        """Create NestedStructureFlattener instance."""
        return NestedStructureFlattener()

    @pytest.fixture
    def test_object(self):
        """Create test ObjectParsed instance."""
        return ObjectParsed(
            name=None,
            color=Stringlike("blue"),
            obj_subtype=Stringlike("idk"),
            obj_type=Stringlike("American Football Pants"),
            style=Stringlike("camo")
        )

    def test_object_mapper_produces_vectorized_object(self, mapper, test_object):
        """Test that ObjectMapper produces ObjectVectorized instance."""
        result = mapper(test_object)

        assert isinstance(result, ObjectVectorized)
        assert hasattr(result, 'entity_type')
        assert hasattr(result, 'color')

    def test_object_mapper_vectorizes_entity_type(self, mapper, test_object):
        """Test that ObjectMapper correctly vectorizes entity_type field."""
        result = mapper(test_object)

        # entity_type should be a pandas Series of integers (one-hot encoded)
        assert isinstance(result.entity_type, pd.Series)
        assert all(isinstance(x, (int, np.integer)) for x in result.entity_type)
        assert len(result.entity_type) == 559  # Expected taxonomy size

        # Should have some 1s (activated categories) and mostly 0s
        assert result.entity_type.sum() > 0
        assert result.entity_type.max() == 1

    def test_object_mapper_vectorizes_color(self, mapper, test_object):
        """Test that ObjectMapper correctly vectorizes color field."""
        result = mapper(test_object)

        # color should be pandas Series with RGB values
        assert isinstance(result.color, pd.Series)
        assert len(result.color) == 3

        # Blue color should be [0, 0, 255]
        assert result.color["color.red"] == 0
        assert result.color["color.green"] == 0
        assert result.color["color.blue"] == 255

    def test_flattener_produces_pandas_series(self, mapper, flattener, test_object):
        """Test that NestedStructureFlattener produces pandas Series."""
        vectorized = mapper(test_object)
        result = flattener(vectorized)

        assert isinstance(result, pd.Series)

    def test_flattener_output_shape(self, mapper, flattener, test_object):
        """Test that flattener output has expected number of features."""
        vectorized = mapper(test_object)
        result = flattener(vectorized)

        # Should have 562 features total (559 entity_type + 3 color)
        assert result.shape == (562,)

    def test_flattener_color_columns(self, mapper, flattener, test_object):
        """Test that flattener creates correct color column names."""
        vectorized = mapper(test_object)
        result = flattener(vectorized)

        expected_color_cols = [
            "color_color.red",
            "color_color.green",
            "color_color.blue"
        ]
        actual_color_cols = [col for col in result.index if "entity_type" not in col]

        assert expected_color_cols == actual_color_cols

    def test_flattener_color_values(self, mapper, flattener, test_object):
        """Test that flattener preserves color values correctly."""
        vectorized = mapper(test_object)
        result = flattener(vectorized)

        # Blue should be [0, 0, 255]
        assert result["color_color.red"] == 0
        assert result["color_color.green"] == 0
        assert result["color_color.blue"] == 255

    def test_flattener_entity_type_columns_exist(self, mapper, flattener, test_object):
        """Test that flattener creates entity_type columns."""
        vectorized = mapper(test_object)
        result = flattener(vectorized)

        entity_type_cols = [col for col in result.index if "entity_type" in col]

        # Should have 559 entity_type columns
        assert len(entity_type_cols) == 559

    def test_flattener_all_numeric_values(self, mapper, flattener, test_object):
        """Test that all flattened values are numeric."""
        vectorized = mapper(test_object)
        result = flattener(vectorized)

        # All values should be numeric (int or float)
        assert all(isinstance(v, (int, float, np.integer, np.floating)) for v in result.values)