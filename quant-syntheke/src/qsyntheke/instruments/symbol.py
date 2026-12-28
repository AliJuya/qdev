from typing import Annotated

from pydantic import BeforeValidator

from qsyntheke.core.invariants import normalize_symbol_text

Symbol = Annotated[str, BeforeValidator(normalize_symbol_text)]

__all__ = ["Symbol"]

