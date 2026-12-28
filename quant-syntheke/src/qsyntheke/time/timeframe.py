from typing import Annotated

from pydantic import BeforeValidator

from qsyntheke.core.invariants import normalize_non_empty_text

TimeFrame = Annotated[str, BeforeValidator(normalize_non_empty_text)]

__all__ = ["TimeFrame"]

