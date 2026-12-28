from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContractModel(BaseModel):
    """Immutable base model for all cross-package contracts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_name: str
    schema_version: str = "1.0.0"
    tags: tuple[str, ...] = ()
    extensions: dict[str, Any] = Field(default_factory=dict)

