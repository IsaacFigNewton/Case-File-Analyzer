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