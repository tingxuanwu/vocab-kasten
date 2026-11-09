"""Field types shared by the schemas."""

from typing import Annotated, Any

from pydantic import BeforeValidator, Field


def _id_to_str(value: Any) -> Any:
    # The database key is an integer; the API always sends IDs as JSON strings (openapi.yaml).
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return value


Id = Annotated[str, BeforeValidator(_id_to_str)]
"""An integer database key, carried and serialized as a string."""

NonNegativeInt = Annotated[int, Field(ge=0)]

PositiveDays = Annotated[int, Field(ge=1)]
"""An interval in days. At least 1; the allowed values themselves are a scheduling rule (#4)."""
