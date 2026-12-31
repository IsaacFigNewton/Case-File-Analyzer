"""
Package-wide constants shared across parsing and analysis.

  - DEFAULT_EMBEDDING_MODEL: the SentenceTransformer ('all-MiniLM-L6-v2')
    used to embed free text, e.g. to match strings against taxonomy entries.
    It is loaded when this module is imported.
  - DEFAULT_PREFIXES: the PrefixTree of feature-column prefixes (offense,
    dates_start, victim_person, ...) that PrefixTreeSeqClassifier uses by
    default to group vectorized columns into categories.
"""
import os
import ast
from pathlib import Path
import pandas as pd
from sentence_transformers import SentenceTransformer

from ..utils.PrefixTree import PrefixTree

DEFAULT_EMBEDDING_MODEL = SentenceTransformer('all-MiniLM-L6-v2')

DEFAULT_PREFIXES = PrefixTree(
    prefixes=[
        "crime_against",
        "offense",

        "dates_start",
        "dates_end",
        "times_start",
        "times_end",
        "location_city",

        "victim_person",
        "victim_organization",
        "victim_age",
        "victim_gender",
        "victim_height",

        "suspect_person",
        "suspect_organization",
        "suspect_age",
        "suspect_gender",
        "suspect_height",
        "suspect_has",
        
        "weapon",
        "drug",
        "damaged",
        "stolen",

        "evidence_collected",
        "evidence_collected_statement",
        "suspect_motives",

        "escape_method_object",
    ],
    delim="_"
)