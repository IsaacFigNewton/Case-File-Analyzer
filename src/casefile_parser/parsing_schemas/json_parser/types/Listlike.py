"""
Listlike[T]: a lenient list type for pydantic models.

Any iterable (tuple, set, generator, ...) is converted to a list before its
items are validated as T, and None is allowed. The parsing schemas use it so
that slightly malformed LLM output still validates.
"""
from typing import Any,\
                        TypeVar,\
                        Generic
from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema

# Create a generic sequence type
T = TypeVar("T")

# Use the generic sequence type to accept arbitrary sequence-like types
class Listlike(Generic[T]):
    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        # Extract the inner type from the generic
        if hasattr(source_type, "__args__"):
            item_type = source_type.__args__[0]
        else:
            item_type = Any  # fallback

        # Create the inner item schema from the handler
        item_schema = handler.generate_schema(item_type)

        # Base schema: a list of item_schema
        list_schema = core_schema.list_schema(item_schema)

        # Validator to coerce anything iterable to list
        str_validator = core_schema.no_info_before_validator_function(
            cls.validate,
            list_schema,
        )

        # Wrap in nullable
        return core_schema.nullable_schema(str_validator)

    @staticmethod
    def validate(value: Any) -> list:
        try:
            return list(value)
        except Exception as e:
            raise TypeError(f"Value cannot be coerced to list: {e!s}")