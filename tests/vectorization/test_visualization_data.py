"""
Unit tests for vectorization.VisualizationData: each chart section, PCA
against scikit-learn, JSON safety, and identical output after a
DynamoDB-style round trip (Decimal numbers, lists instead of tuples).
"""
import json
import math
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from casefile_parser.vectorization.VisualizationData import (
    build_visualization_payload,
    feature_groups,
    pca_projection,
    prefix_sums,
)


@pytest.fixture
def vectorized_df():
    """Four case files shaped like VectorizationPipeline output (object dtypes included)."""
    rows = {
        "crime-report-100": {
            "crime_against": "Property",
            "offense_types_Burglary": 1, "offense_types_Robbery": 0, "offense_types_Arson": 0,
            "dates_start_components": [4, 12, 2023], "dates_end_components": None,
            "dates_start_linear_t": 739034.5, "dates_start_angular_x": -0.66, "dates_start_angular_y": 0.74,
            "dates_end_linear_t": 739034.5, "dates_end_angular_x": -0.66, "dates_end_angular_y": 0.74,
            "times_start_components": [22, 15], "times_end_components": [23, 0],
            "times_start_linear_t": 1335.0, "times_start_angular_x": 0.5, "times_start_angular_y": -0.86,
            "times_end_linear_t": None, "times_end_angular_x": None, "times_end_angular_y": None,
            "location_city": "Seattle",
            "location_landmark_Residence/Home": 1, "location_landmark_None": 0,
            "location_environment_residence": 1,
            "victim_person_count": 1, "suspect_person_count": 2,
            "victim_persons": [{"gender": "female"}],
            "suspect_force_Handgun": 0.0, "suspect_force_intimidation": 1.0,
            "evidence_collected_fingerprints": 0, "evidence_collected_statement_victim": True,
            "is_case_cleared": False,
        },
        "crime-report-101": {
            "crime_against": "Person",
            "offense_types_Burglary": 0, "offense_types_Robbery": 1, "offense_types_Arson": 0,
            "dates_start_components": [7, 1, 2022], "dates_end_components": [7, 2, 2022],
            "dates_start_linear_t": 738700.0, "dates_start_angular_x": 0.1, "dates_start_angular_y": -0.99,
            "dates_end_linear_t": 738701.0, "dates_end_angular_x": 0.12, "dates_end_angular_y": -0.99,
            "times_start_components": None, "times_end_components": None,
            "times_start_linear_t": None, "times_start_angular_x": None, "times_start_angular_y": None,
            "times_end_linear_t": None, "times_end_angular_x": None, "times_end_angular_y": None,
            "location_city": "Tacoma",
            "location_landmark_Residence/Home": 0, "location_landmark_None": 1,
            "location_environment_residence": 0,
            "victim_person_count": 2, "suspect_person_count": 1,
            "victim_persons": [],
            "suspect_force_Handgun": 1.0, "suspect_force_intimidation": 0.0,
            "evidence_collected_fingerprints": 1, "evidence_collected_statement_victim": False,
            "is_case_cleared": True,
        },
        "crime-report-102": {
            "crime_against": "Person",
            "offense_types_Burglary": 0, "offense_types_Robbery": 1, "offense_types_Arson": 1,
            "dates_start_components": [12, 31, 2023], "dates_end_components": None,
            "dates_start_linear_t": 739300.0, "dates_start_angular_x": 0.99, "dates_start_angular_y": 0.05,
            "dates_end_linear_t": None, "dates_end_angular_x": None, "dates_end_angular_y": None,
            "times_start_components": [9, 30], "times_end_components": None,
            "times_start_linear_t": 570.0, "times_start_angular_x": -0.4, "times_start_angular_y": 0.9,
            "times_end_linear_t": None, "times_end_angular_x": None, "times_end_angular_y": None,
            "location_city": "Seattle",
            "location_landmark_Residence/Home": 1, "location_landmark_None": 0,
            "location_environment_residence": 1,
            "victim_person_count": 3, "suspect_person_count": 1,
            "victim_persons": [],
            "suspect_force_Handgun": 1.0, "suspect_force_intimidation": 1.0,
            "evidence_collected_fingerprints": 1, "evidence_collected_statement_victim": True,
            "is_case_cleared": False,
        },
        "crime-report-103": {
            "crime_against": None,
            "offense_types_Burglary": 1, "offense_types_Robbery": 0, "offense_types_Arson": 0,
            "dates_start_components": None, "dates_end_components": None,
            "dates_start_linear_t": None, "dates_start_angular_x": None, "dates_start_angular_y": None,
            "dates_end_linear_t": None, "dates_end_angular_x": None, "dates_end_angular_y": None,
            "times_start_components": None, "times_end_components": None,
            "times_start_linear_t": None, "times_start_angular_x": None, "times_start_angular_y": None,
            "times_end_linear_t": None, "times_end_angular_x": None, "times_end_angular_y": None,
            "location_city": None,
            "location_landmark_Residence/Home": 0, "location_landmark_None": 1,
            "location_environment_residence": 0,
            "victim_person_count": 1, "suspect_person_count": 0,
            "victim_persons": [],
            "suspect_force_Handgun": 0.0, "suspect_force_intimidation": 0.0,
            "evidence_collected_fingerprints": 0, "evidence_collected_statement_victim": False,
            "is_case_cleared": False,
        },
    }
    return pd.DataFrame.from_dict(rows, orient="index").astype(object)


def _to_dynamodb_shape(value):
    """What a vectorized row looks like after to_ddb/from_ddb: Decimals, lists, None."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return None if isinstance(value, float) and math.isnan(value) else Decimal(str(value))
    if isinstance(value, (list, tuple)):
        return [_to_dynamodb_shape(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_dynamodb_shape(v) for k, v in value.items()}
    return value


class TestSections:
    def test_feature_groups(self):
        groups = feature_groups([
            "crime_against", "offense_types_Burglary", "offense_types_Arson",
            "dates_start_linear_t", "victim_person_count", "is_case_cleared",
        ])
        assert groups["Crime"] == 1
        assert groups["Offense"] == 2
        assert groups["Dates"] == 1
        assert groups["Victim"] == 1
        assert groups["Other"] == 1

    def test_prefix_sums_skip_empty_labels_and_zeros(self, vectorized_df):
        assert prefix_sums(vectorized_df, "location_landmark_") == {"Residence/Home": 2}
        assert prefix_sums(vectorized_df, "offense_types_", top_n=2) == {"Burglary": 2, "Robbery": 2}

    def test_payload_sections(self, vectorized_df):
        payload = build_visualization_payload(vectorized_df)
        assert payload["n_casefiles"] == 4
        assert payload["n_features"] == len(vectorized_df.columns)
        assert payload["crime_against"] == {"Person": 2, "Property": 1}
        assert payload["offense_types"] == {"Burglary": 2, "Robbery": 2, "Arson": 1}
        assert payload["locations"] == {
            "city": {"Seattle": 2, "Tacoma": 1},
            "landmark": {"Residence/Home": 2},
            "environment": {"residence": 2},
        }
        assert payload["evidence_collected"] == {"Statement Victim": 2, "Fingerprints": 2}
        assert payload["suspect_force"] == {"Handgun": 2, "intimidation": 2}
        assert payload["agent_counts"] == {
            "victim_person_count": [1, 2, 3, 1],
            "suspect_person_count": [2, 1, 1, 0],
        }
        assert payload["column_types"]["nested"] == 5  # 4 component columns + victim_persons

    def test_temporal(self, vectorized_df):
        temporal = build_visualization_payload(vectorized_df)["temporal"]
        assert temporal["date_components"] == {
            "month": [4, 7, 12, 7], "day": [12, 1, 31, 2], "year": [2023, 2022, 2023, 2022],
        }
        assert temporal["time_components"] == {"hour": [22, 9, 23], "minute": [15, 30, 0]}
        dates = temporal["spirals"]["dates"]
        assert dates["linear_t"] == [739034.5, 738700, 739300, 739034.5, 738701]
        assert dates["start"] == {"x": [-0.66, 0.1, 0.99], "y": [0.74, -0.99, 0.05]}
        assert dates["end"] == {"x": [-0.66, 0.12], "y": [0.74, -0.99]}
        assert temporal["spirals"]["times"]["end"] == {"x": [], "y": []}

    def test_feature_names_select_and_order_columns(self, vectorized_df):
        payload = build_visualization_payload(vectorized_df, feature_names=["offense_types_Arson", "missing_col"])
        assert payload["n_features"] == 1
        assert payload["offense_types"] == {"Arson": 1}


class TestPCA:
    def test_matches_sklearn_up_to_sign(self, vectorized_df):
        sk = pytest.importorskip("sklearn")
        from sklearn.decomposition import PCA
        from sklearn.preprocessing import StandardScaler

        result = pca_projection(vectorized_df)
        numeric = vectorized_df[[c for c in vectorized_df.columns if c not in (
            "crime_against", "location_city", "victim_persons",
            "dates_start_components", "dates_end_components",
            "times_start_components", "times_end_components",
        )]]
        X = numeric.apply(lambda s: pd.to_numeric(s.map(lambda v: float(v) if v is not None else np.nan)))
        X = X.fillna(X.mean()).loc[:, lambda d: d.std(ddof=0) > 0]
        expected = PCA(n_components=2).fit(StandardScaler().fit_transform(X))
        scores = PCA(n_components=2).fit_transform(StandardScaler().fit_transform(X))

        assert result["n_features_used"] == X.shape[1]
        np.testing.assert_allclose(result["explained_variance_ratio"], expected.explained_variance_ratio_, atol=1e-9)
        ours = np.array([[p["pc1"], p["pc2"]] for p in result["points"]])
        for k in range(2):
            same = np.allclose(ours[:, k], scores[:, k], atol=1e-9)
            flipped = np.allclose(ours[:, k], -scores[:, k], atol=1e-9)
            assert same or flipped

    def test_points_carry_id_and_label(self, vectorized_df):
        points = pca_projection(vectorized_df)["points"]
        assert [p["casefile_id"] for p in points] == list(vectorized_df.index)
        assert [p["crime_against"] for p in points] == ["Property", "Person", "Person", None]

    def test_deterministic(self, vectorized_df):
        assert pca_projection(vectorized_df) == pca_projection(vectorized_df.copy())

    def test_single_row_gives_note(self, vectorized_df):
        result = pca_projection(vectorized_df.iloc[:1])
        assert result["points"] == [] and "note" in result

    def test_constant_features_give_note(self):
        result = pca_projection(pd.DataFrame({"a": [1, 1], "b": [0, 0]}, index=["x", "y"]))
        assert result["points"] == [] and "constant" in result["note"]


class TestSerialization:
    def test_payload_is_strict_json(self, vectorized_df):
        json.dumps(build_visualization_payload(vectorized_df), allow_nan=False)

    def test_dynamodb_round_trip_gives_same_payload(self, vectorized_df):
        ddb_df = vectorized_df.apply(lambda col: col.map(_to_dynamodb_shape))
        assert isinstance(ddb_df.iloc[0]["victim_person_count"], Decimal)
        native = build_visualization_payload(vectorized_df)
        round_tripped = build_visualization_payload(ddb_df)
        assert json.dumps(native, sort_keys=True) == json.dumps(round_tripped, sort_keys=True)

    def test_empty_frame(self):
        payload = build_visualization_payload(pd.DataFrame())
        assert payload["n_casefiles"] == 0
        assert payload["pca"]["points"] == []
        json.dumps(payload, allow_nan=False)
