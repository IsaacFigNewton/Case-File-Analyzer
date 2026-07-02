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