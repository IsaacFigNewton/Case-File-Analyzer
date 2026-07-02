from abc import ABC
from pydantic import BaseModel

class IMapper(ABC):
    """
    IMapper is just a blank interface whose fields will be used to associate
        parsed schema instances' fields with vector schema fields
    """
    def __init__(self):
        pass


    def to_dict(self):
        return vars(self)
    
    def __call__(self, source:BaseModel):
        pass