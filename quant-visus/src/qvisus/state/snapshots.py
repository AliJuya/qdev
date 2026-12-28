from __future__ import annotations

from qvisus.contracts.orders import OrderSnapshot
from qvisus.contracts.positions import PositionSnapshot


def upsert_position(positions: tuple[PositionSnapshot, ...], snapshot: PositionSnapshot) -> tuple[PositionSnapshot, ...]:
    rows = [item for item in positions if not (item.symbol == snapshot.symbol and item.account_id == snapshot.account_id)]
    rows.append(snapshot)
    rows.sort(key=lambda item: (item.symbol, item.account_id))
    return tuple(rows)


def upsert_order(orders: tuple[OrderSnapshot, ...], snapshot: OrderSnapshot) -> tuple[OrderSnapshot, ...]:
    rows = [item for item in orders if item.client_order_id != snapshot.client_order_id]
    rows.append(snapshot)
    rows.sort(key=lambda item: item.client_order_id)
    return tuple(rows)

