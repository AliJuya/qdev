from __future__ import annotations

from pydantic import BaseModel, ConfigDict


SCHEMA_NAMESPACE = "qbridge"


def schema_id(name: str, version: int) -> str:
    return f"{SCHEMA_NAMESPACE}.{name}.v{version}"


class SchemaTaggedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: str

    def to_primitive(self) -> dict[str, object]:
        return self.model_dump(mode="json")
