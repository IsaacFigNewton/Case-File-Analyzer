"""
PrefixTree: a tree of delimiter-separated prefixes stored as nested dicts.

Each prefix (e.g. "victim_person") is split on the delimiter and merged
into the tree, so prefixes that share leading tokens share branches:
{"victim": {"person": {}, "age": {}}}. Leaves are empty dicts.
PrefixTreeSeqClassifier builds its category tree from one of these.
"""
from typing import List, Dict

class PrefixTree:
    
    def __init__(self, prefixes: List[str], delim:str='_') -> None:
        split_prefixes = [p.split(delim) for p in prefixes]
        linked_lists = list()
        for prefix in split_prefixes:
            # add the linked lists to the list of prefixes
            linked_lists.append(self.to_linked_list(prefix))
        self.prefixes = self.deep_merge(linked_lists)
        
    def deep_merge(self, dicts: List[dict]):
        """
        Merge two dictionaries, including nested dictionaries.
        assumes terminals are empty dicts
        """
        if len(dicts) == 0:
            raise ValueError(f"Can't merge empty list of dicts")
        
        # start with a copy of the first dict
        merged = dicts[0].copy()
        for d in dicts[1:]:
            shared_keys = set(merged.keys()).intersection(set(d.keys()))
            for key in shared_keys:
                merged[key] = self.deep_merge([merged[key], d[key]])
            # add keys in d but not merged
            for key in set(d.keys()) - shared_keys:
                merged[key] = d[key]
        
        # return the combined dict
        return merged

    def to_linked_list(self, prefixes: List[str]) -> Dict[str, dict]:
        # if it's a split prefix (split on underscores)
        if len(prefixes) == 1:
            return {prefixes[0]: dict()}
        # return a linked list of substrings
        return {prefixes[0]: self.to_linked_list(prefixes[1:])}
    
    def add_string(self, string: str, delim:str='_') -> None:
        split_string = string.split(delim)
        self.prefixes = self.deep_merge([self.prefixes, self.to_linked_list(split_string)])