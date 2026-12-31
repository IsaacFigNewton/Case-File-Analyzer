"""
Test suite for SchemaMapper: conversion between CSV edge lists and the JSON case file schema.
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from casefile_parser.storage.SchemaMapper import SchemaMapper


class TestSchemaMapper:
    """CSV edge list <-> JSON schema conversion."""

    def test_csv_to_json_schema(self):
        """Each filename in the edge list becomes one JSON case file."""
        json_files = SchemaMapper().csv_to_json_schema(pd.DataFrame({
            "filename": ["case1", "case1", "case2"],
            "source": ["John Doe", "Jane Smith", "Bob Wilson"],
            "target": ["Bank", "Car", "Store"],
            "relation": ["robbed", "stole", "robbed"],
        }))

        assert [f["filename"] for f in json_files] == ["case1", "case2"]
        assert json_files[0]["incident_case_id"] == "case1"
        assert "Converted from CSV edge list" in json_files[0]["additional_notes"]

    def test_json_schema_to_csv(self):
        """JSON case files become edge-list rows for every case."""
        csv_df = SchemaMapper().json_schema_to_csv([
            {
                "filename": "case1",
                "incident_case_id": "2023-001",
                "primary_offense_type": "burglary",
                "victims_and_targets": ["John Doe"],
                "suspects_and_aggressors": ["Jane Smith"],
            },
            {
                "filename": "case2",
                "incident_case_id": "2023-002",
                "primary_offense_type": "theft",
                "victims_and_targets": ["Bob Wilson"],
                "harm_objects_stolen": [{"name": "wallet", "value": 50}],
            },
        ])

        assert {"filename", "source", "target", "relation"} <= set(csv_df.columns)
        assert set(csv_df["filename"]) == {"case1", "case2"}

    def test_csv_to_json_schema_requires_filename_column(self):
        """Conversion needs a filename column to group edges into case files."""
        with pytest.raises(ValueError, match="must have 'filename' column"):
            SchemaMapper().csv_to_json_schema(pd.DataFrame({"source": ["A"], "target": ["B"]}))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
