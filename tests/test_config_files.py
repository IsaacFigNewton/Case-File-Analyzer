"""
Tests for the JSON config files in casefile_parser/config and the modules
that read them: taxonomy branches, parsing lookup tables, entity preservation
word lists and feature prefixes.
"""
import re

import pandas as pd
import pytest

from casefile_parser.config._loader import load_json
from casefile_parser.config import taxonomy_config
from casefile_parser.config.parsing_config import EMBEDDING_MODEL_NAME, VAGUE_TIMES, STREET_SUFFIXES
from casefile_parser.config.entity_preservation import (
    PRESERVE_COMPOUNDS,
    SAFE_DECOMPOSITION_PATTERNS,
    IGNORED_LEADING_WORDS,
)
from casefile_parser.config.vectorization_config import FEATURE_PREFIXES, FEATURE_PREFIX_DELIM
from casefile_parser.config.config import IDENTIFIER_PATTERNS
from casefile_parser.config.constants import DEFAULT_PREFIXES
from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import serialize_time
from casefile_parser.postprocessing.triplet_parser.EntityPreserver import EntityPreserver


class TestTaxonomyBranches:
    def test_branch_sets_come_from_json(self):
        branches = load_json("taxonomy_config.json")["object_branches"]
        assert taxonomy_config.WEAPON_ROOTS == set(branches["weapon_roots"])
        assert taxonomy_config.WEAPON_BRANCH_NOT == set(branches["weapon_branch_exclude"])
        assert taxonomy_config.TOOL_ROOTS == set(branches["tool_roots"])
        assert taxonomy_config.CLOTHING_ROOTS == set(branches["clothing_roots"])

    @pytest.mark.parametrize("path, is_weapon, is_clothing", [
        (["Weapons", "Knives"], True, False),
        (["Tools", "Hand Tools"], True, False),
        (["Weapons", "Gun Care & Accessories"], False, False),
        (["Clothing"], False, True),
        (["Costumes & Accessories", "Masks"], False, True),
        (["Electronics", "Phones"], False, False),
        ([], False, False),
    ])
    def test_branch_filters(self, path, is_weapon, is_clothing):
        row = pd.Series({"Path": path})
        assert bool(taxonomy_config.weapon_branch_filter(row)) is is_weapon
        assert bool(taxonomy_config.clothing_branch_filter(row)) is is_clothing


class TestParsingConfig:
    def test_embedding_model_name(self):
        assert EMBEDDING_MODEL_NAME == load_json("parsing_config.json")["embedding_model"]

    def test_vague_times_are_tuples_longest_first(self):
        assert all(isinstance(t, tuple) and len(t) == 2 for t in VAGUE_TIMES.values())
        lengths = [len(word) for word in VAGUE_TIMES]
        assert lengths == sorted(lengths, reverse=True)
        assert "description" not in VAGUE_TIMES

    @pytest.mark.parametrize("text, expected", [
        ("midnight", [0, 0]),
        ("around midnight", [0, 0]),
        ("late at night", [21, 0]),
        ("this afternoon", [15, 0]),
        ("noon", [12, 0]),
        ("in the morning", [9, 0]),
    ])
    def test_serialize_time_prefers_longest_vague_word(self, text, expected):
        assert serialize_time(text) == expected

    def test_street_suffixes_are_lowercase(self):
        assert STREET_SUFFIXES == {s.lower() for s in STREET_SUFFIXES}
        assert {"st", "street", "ave", "way"} <= STREET_SUFFIXES

    @pytest.mark.parametrize("text, matches", [
        ("123 Main Street", True),
        ("45 elm ave", True),
        ("9 Oak Circle", True),
        ("12 Pine Way", True),
        ("the main street", False),
    ])
    def test_address_pattern_uses_street_suffixes(self, text, matches):
        pattern = re.compile(IDENTIFIER_PATTERNS["address_number"], re.IGNORECASE)
        assert bool(pattern.search(text)) is matches


class TestEntityPreservationConfig:
    def test_compounds_combine_all_categories(self):
        groups = load_json("entity_preservation.json")["preserve_compounds"]
        expected = {term for terms in groups.values() if isinstance(terms, list) for term in terms}
        assert PRESERVE_COMPOUNDS == expected
        assert "Identity Theft" in PRESERVE_COMPOUNDS

    def test_patterns_compile(self):
        for pattern in SAFE_DECOMPOSITION_PATTERNS:
            re.compile(pattern)

    def test_entity_preserver_uses_config(self):
        preserver = EntityPreserver()
        assert preserver.preserve_compounds == set(PRESERVE_COMPOUNDS)
        assert preserver.should_preserve_entity("identity theft")
        assert not preserver.should_preserve_entity("cutting tool")  # safe decomposition pattern
        assert "the" in IGNORED_LEADING_WORDS


class TestFeaturePrefixes:
    def test_default_prefixes_tree_built_from_config(self):
        assert FEATURE_PREFIX_DELIM == "_"
        assert "victim_person" in FEATURE_PREFIXES
        assert DEFAULT_PREFIXES is not None
