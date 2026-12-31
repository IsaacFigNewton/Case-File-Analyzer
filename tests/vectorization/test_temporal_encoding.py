"""
Unit tests for date and time encoding: vectorization_config, SpiralVectorizer,
CyclicVectorizer, TemporalProcessor, DataImputer's temporal filling and the
date/time vectorizers CaseFileMapper builds from the config.
"""
import math

import numpy as np
import pandas as pd
import pytest

from casefile_parser.config.vectorization_config import (
    TEMPORAL_FIELD_PAIRS,
    DATE_ENCODING,
    TIME_ENCODING,
)
from casefile_parser.vectorization.SpiralVectorizer import SpiralVectorizer
from casefile_parser.vectorization.CyclicVectorizer import CyclicVectorizer
from casefile_parser.vectorization.TemporalProcessor import TemporalProcessor
from casefile_parser.vectorization.DataImputer import DataImputer
from casefile_parser.schema_maps.CaseFileMapper import date_vectorizer, time_vectorizer


class TestVectorizationConfig:
    def test_field_pairs_are_tuples(self):
        assert TEMPORAL_FIELD_PAIRS == [("dates_start", "dates_end"), ("times_start", "times_end")]

    @pytest.mark.parametrize("encoding", [DATE_ENCODING, TIME_ENCODING])
    def test_components_match_weights(self, encoding):
        assert len(encoding["components"]) == len(encoding["weights"])
        assert encoding["cycle_length"] > 0
        assert encoding["formats"]

    def test_date_weights_are_in_days(self):
        weights = dict(zip(DATE_ENCODING["components"], DATE_ENCODING["weights"]))
        assert weights == {"month": 30.44, "day": 1, "year": 365.25}
        assert DATE_ENCODING["cycle_length"] == 365.25

    def test_time_weights_are_in_minutes(self):
        weights = dict(zip(TIME_ENCODING["components"], TIME_ENCODING["weights"]))
        assert weights == {"hour": 60, "minute": 1}
        assert TIME_ENCODING["cycle_length"] == 1440


class TestSpiralVectorizer:
    def test_linear_t_is_weighted_sum(self):
        result = SpiralVectorizer([60, 1], cycle_length=1440).predict([17, 23])
        assert result["linear_t"] == 17 * 60 + 23
        assert result["components"] == [17, 23]

    def test_angle_uses_cycle_length(self):
        result = SpiralVectorizer([1], cycle_length=4).predict([1])  # a quarter turn
        assert result["angular_x"] == pytest.approx(0, abs=1e-12)
        assert result["angular_y"] == pytest.approx(1)

    def test_default_cycle_length_treats_linear_t_as_radians(self):
        result = SpiralVectorizer([1, 2]).predict([0.5, 0.25])
        assert result["angular_x"] == pytest.approx(math.cos(1.0))
        assert result["angular_y"] == pytest.approx(math.sin(1.0))

    def test_none_gives_all_none(self):
        result = SpiralVectorizer([1, 1]).predict(None)
        assert result.isna().all()

    def test_wrong_number_of_values_raises(self):
        with pytest.raises(ValueError):
            SpiralVectorizer([1, 1]).predict([1])

    def test_non_positive_cycle_length_raises(self):
        with pytest.raises(ValueError):
            SpiralVectorizer([1], cycle_length=0)


class TestCyclicVectorizer:
    def test_values_one_period_apart_coincide(self):
        vec = CyclicVectorizer(period=7)
        a, b = vec.predict(2), vec.predict(9)
        assert a["angular_x"] == pytest.approx(b["angular_x"])
        assert a["angular_y"] == pytest.approx(b["angular_y"])

    def test_half_period_is_opposite(self):
        result = CyclicVectorizer(period=24).predict(12)
        assert result["angular_x"] == pytest.approx(-1)

    def test_non_positive_period_raises(self):
        with pytest.raises(ValueError):
            CyclicVectorizer(period=-1)


class TestTemporalProcessor:
    @pytest.mark.parametrize("value, expected", [
        ("2024-06-14", [6, 14, 2024]),
        (" 2024-06-14 ", [6, 14, 2024]),
        ("None", None),
        ("06/14/2024", None),
        (None, None),
        (float("nan"), None),
    ])
    def test_parse_date_components(self, value, expected):
        assert TemporalProcessor.parse_date_components(value) == expected

    @pytest.mark.parametrize("value, expected", [
        ("17:23", [17, 23]),
        ("17:23:05", [17, 23]),
        ("25:00", None),
        ("None", None),
        (None, None),
    ])
    def test_parse_time_components(self, value, expected):
        assert TemporalProcessor.parse_time_components(value) == expected

    def test_parse_components_uses_given_formats_and_order(self):
        result = TemporalProcessor.parse_components("14/06/2024", ["%d/%m/%Y"], ["year", "month"])
        assert result == [2024, 6]

    def test_clean_temporal_fields_defaults_to_config_pairs(self):
        df = pd.DataFrame({
            "dates_start": ["2024-06-14", None],
            "dates_end": [None, "2024-06-15"],
            "times_start": [None, None],
        })
        cleaned, _ = TemporalProcessor.clean_temporal_fields(df)
        assert cleaned["dates_end"].tolist() == ["2024-06-14", "2024-06-15"]
        assert cleaned["dates_start"].tolist() == ["2024-06-14", "2024-06-15"]
        assert "times_end" in cleaned.columns


class TestDataImputerTemporal:
    def test_fills_linear_and_angular_columns_from_config_pairs(self):
        df = pd.DataFrame({
            "dates_start_linear_t": [1.0, np.nan],
            "dates_end_linear_t": [np.nan, 2.0],
            "dates_start_angular_x": [0.5, np.nan],
            "dates_end_angular_x": [np.nan, 0.25],
        })
        cleaned, _ = DataImputer.impute_temporal_bidirectional(df)
        assert cleaned["dates_end_linear_t"].tolist() == [1.0, 2.0]
        assert cleaned["dates_start_linear_t"].tolist() == [1.0, 2.0]
        assert cleaned["dates_start_angular_x"].tolist() == [0.5, 0.25]


class TestCaseFileMapperVectorizers:
    def test_consecutive_days_are_one_day_apart(self):
        a = date_vectorizer.predict([6, 14, 2024])
        b = date_vectorizer.predict([6, 15, 2024])
        assert b["linear_t"] - a["linear_t"] == pytest.approx(1)

    def test_same_date_in_consecutive_years_has_same_angle(self):
        a = date_vectorizer.predict([6, 14, 2024])
        b = date_vectorizer.predict([6, 14, 2025])
        assert b["linear_t"] - a["linear_t"] == pytest.approx(365.25)
        assert a["angular_x"] == pytest.approx(b["angular_x"])
        assert a["angular_y"] == pytest.approx(b["angular_y"])

    def test_time_is_minutes_since_midnight(self):
        assert time_vectorizer.predict([17, 23])["linear_t"] == 17 * 60 + 23

    def test_noon_is_opposite_midnight(self):
        noon = time_vectorizer.predict([12, 0])
        midnight = time_vectorizer.predict([0, 0])
        assert noon["angular_x"] == pytest.approx(-1)
        assert midnight["angular_x"] == pytest.approx(1)
