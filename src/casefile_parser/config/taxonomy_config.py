"""
Loads the classification taxonomies and the settings derived from them.

At import time every .tsv file in casefile_parser/taxonomies/ is read into
TAXONOMIES, a dict of DataFrames keyed by file name without the extension
(e.g. "OBJECT"). The OBJECT taxonomy's Path column is parsed from its string
form into a list of ancestor categories.

Also defines:
  - taxonomy_class_cols: for each taxonomy other than OBJECT, the column that
    holds its class labels (the first column with "Description" in its name,
    or the last column if there is none).
  - weapon_branch_filter / clothing_branch_filter: row filters that select
    the weapon-and-tool and clothing branches of the OBJECT taxonomy. The
    branch names (WEAPON_ROOTS, TOOL_ROOTS, ...) come from taxonomy_config.json.
"""
import os
import ast
from pathlib import Path

import pandas as pd

from ._loader import load_json

# Get taxonomy path relative to this file
_TAXONOMY_DIR = Path(__file__).parent.parent / "taxonomies"
# load all taxonomies into a dict of dataframes
TAXONOMIES = {
    filename.split(".")[0]: pd.read_csv(_TAXONOMY_DIR / filename, sep="\t")
    # Get all taxonomies in the directory
    for filename in os.listdir(_TAXONOMY_DIR)
    if filename.endswith(".tsv")
}


# Clean the OBJECTS taxonomy dataframe
# Parse the Path column from string representation to an actual list
def safe_parse_path(x):
    if pd.isna(x):
        return []
    try:
        # Replace 'nan' with None in the string before evaluating
        x_clean = x.replace('nan', 'None')
        parsed = ast.literal_eval(x_clean)
        # Filter out None values from the list
        return [item for item in parsed if item is not None]
    except:
        return []
TAXONOMIES["OBJECT"]['Path'] = TAXONOMIES["OBJECT"]['Path'].apply(safe_parse_path)


# Get names of class columns associated with each dataframe
taxonomy_class_col_lists = {
    # use the first class column with "Description" in it
    filename: [c for c in TAXONOMIES[filename].columns if "Description" in c]
    # Get all taxonomies in the directory
    for filename in TAXONOMIES.keys()
    # except the object taxonomy, because it's more complicated
    if filename != "OBJECT"
}
taxonomy_class_cols = dict()
for filename in taxonomy_class_col_lists.keys():
    try:
        taxonomy_class_cols[filename] = taxonomy_class_col_lists[filename][0]
    except IndexError as e:
        print(f"WARNING: No column with 'Description' in name for {filename}.tsv taxonomy. Falling back to last column in dataframe...")
        taxonomy_class_cols[filename] = TAXONOMIES[filename].columns[-1]


# OBJECT taxonomy branches, from taxonomy_config.json
_OBJECT_BRANCHES = load_json("taxonomy_config.json")["object_branches"]
WEAPON_ROOTS = set(_OBJECT_BRANCHES["weapon_roots"])
WEAPON_BRANCH_NOT = set(_OBJECT_BRANCHES["weapon_branch_exclude"])
TOOL_ROOTS = set(_OBJECT_BRANCHES["tool_roots"])
CLOTHING_ROOTS = set(_OBJECT_BRANCHES["clothing_roots"])
def weapon_branch_filter(x):
    return (
        len(x["Path"]) > 1
        and x["Path"][0] in WEAPON_ROOTS.union(TOOL_ROOTS)
        and x["Path"][1] not in WEAPON_BRANCH_NOT
    )
def clothing_branch_filter(x):
    return (
        len(x["Path"]) > 0
        and x["Path"][0] in CLOTHING_ROOTS)