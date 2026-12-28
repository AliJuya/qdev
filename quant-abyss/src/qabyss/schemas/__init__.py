from qabyss.schemas.agg_trades import AGG_TRADES_SCHEMA
from qabyss.schemas.klines import KLINES_SCHEMA


SCHEMAS = {
    "klines": KLINES_SCHEMA,
    "agg_trades": AGG_TRADES_SCHEMA,
}


def get_schema(dataset: str):
    from qabyss.config.datasets import resolve_dataset

    definition = resolve_dataset(dataset)
    try:
        return SCHEMAS[definition.slug]
    except KeyError as exc:
        raise ValueError(f"schema is not implemented for dataset '{dataset}'") from exc


__all__ = ["AGG_TRADES_SCHEMA", "KLINES_SCHEMA", "SCHEMAS", "get_schema"]
