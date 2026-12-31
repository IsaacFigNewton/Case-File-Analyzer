"""
Stringlike: a lenient string type for pydantic models.

Any value is converted with str() before validation, and None is allowed, so
numbers or other scalars in LLM output still validate as strings.
"""
from typing import Any
from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema

class Stringlike(str):
    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: Any,
        handler: GetCoreSchemaHandler,
    ) -> core_schema.CoreSchema:
        # Validate using Pydantic's string schema, then coerce to Stringlike
        str_schema = handler.generate_schema(str)
        
        validator = core_schema.no_info_before_validator_function(
            cls.validate,
            str_schema,
        )
        
        return core_schema.nullable_schema(validator)

    @staticmethod
    def validate(value: Any) -> str:
        try:
            return str(value)
        except Exception as e:
            raise TypeError(f"Value cannot be coerced to string: {e!s}")