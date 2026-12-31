"""
SeqClass: one node in the category tree built by PrefixTreeSeqClassifier.

A Sequence is a string split on a delimiter, e.g. "dates_start_linear_t"
becomes ["dates", "start", "linear", "t"]. A SeqClass holds:
  - items:    the sequences filed under this node, stored as delimiter-joined
              strings relative to this node (the root holds full names; the
              "dates" node holds "start_linear_t"; "dates" -> "start" holds
              "linear_t").
  - children: sub-categories keyed by the next token of a sequence.

to_dict() and __str__() serialize the tree to a dict / indented JSON for
inspection.
"""
from typing import List
import json

type Sequence = List[str]

class SeqClass:
    def __init__(self,
          items: list,
          children: dict
        ) -> None:
        self.items = items
        self.children = children
    
    def to_dict(self) -> dict:
        return {
            "items": self.items,
            "children": {
                key: value.to_dict()
                for key, value in self.children.items()
            }
        }

    def __str__(self, indent=4) -> str:
        return json.dumps(
            self.to_dict(),
            indent=indent
        )