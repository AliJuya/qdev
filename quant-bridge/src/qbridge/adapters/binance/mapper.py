from __future__ import annotations

from decimal import Decimal
from typing import Any

from qbridge.contracts.account_state import (
    AccountAssetSnapshot,
    AccountPositionSnapshot,
    AccountStateSnapshot,
)
from qbridge.contracts.balances import BalanceSnapshot
from qbridge.contracts.fills import Fill
from qbridge.contracts.income import IncomeRecord
from qbridge.contracts.order_history import OrderHistoryEntry
from qbridge.contracts.orders import OrderAck, OrderReference, OrderRequest, OrderState, SubmissionReceipt
from qbridge.contracts.position_history import PositionHistoryEntry
from qbridge.contracts.positions import PositionSnapshot
from qbridge.contracts.trade_history import TradeHistoryEntry
from qbridge.core.enums import (
    AccountMode,
    LiquidityIndicator,
    MarginMode,
    OrderStatus,
    OrderTransport,
    OrderType,
    PositionSide,
    Side,
    TimeInForce,
)
from qbridge.core.time import from_unix_ms, utc_now


BINANCE_TO_ORDER_STATUS = {
    "NEW": OrderStatus.ACCEPTED,
    "PARTIALLY_FILLED": OrderStatus.PARTIALLY_FILLED,
    "FILLED": OrderStatus.FILLED,
    "CANCELED": OrderStatus.CANCELED,
    "REJECTED": OrderStatus.REJECTED,
    "EXPIRED": OrderStatus.EXPIRED,
}

BINANCE_TO_ORDER_TYPE = {
    "LIMIT": OrderType.LIMIT,
    "MARKET": OrderType.MARKET,
    "STOP": OrderType.STOP,
    "STOP_MARKET": OrderType.STOP_MARKET,
    "TAKE_PROFIT": OrderType.TAKE_PROFIT,
    "TAKE_PROFIT_MARKET": OrderType.TAKE_PROFIT_MARKET,
    "TRAILING_STOP_MARKET": OrderType.TRAILING_STOP_MARKET,
}

BINANCE_TO_TIF = {
    "GTC": TimeInForce.GTC,
    "IOC": TimeInForce.IOC,
    "FOK": TimeInForce.FOK,
    "GTX": TimeInForce.GTX,
    "GTD": TimeInForce.GTD,
}

BINANCE_ALGO_TO_ORDER_STATUS = {
    "NEW": OrderStatus.ACCEPTED,
    "TRIGGERED": OrderStatus.FILLED,
    "CANCELED": OrderStatus.CANCELED,
    "EXPIRED": OrderStatus.EXPIRED,
    "FINISHED": OrderStatus.FILLED,
}


def map_order_request_to_binance_payload(request: OrderRequest, *, hedge_mode: bool, response_type: str = "ACK") -> dict[str, Any]:
    payload: dict[str, Any] = {
        "symbol": request.symbol,
        "side": request.side.value.upper(),
        "type": request.order_type.value.upper(),
        "quantity": request.quantity,
        "newOrderRespType": response_type,
    }
    if request.client_order_id is not None:
        payload["newClientOrderId"] = request.client_order_id
    if request.time_in_force is not None:
        payload["timeInForce"] = request.time_in_force.value.upper()
    if request.price is not None:
        payload["price"] = request.price
    if request.stop_price is not None:
        payload["stopPrice"] = request.stop_price
    if hedge_mode:
        payload["positionSide"] = request.position_side.value.upper()
    elif request.reduce_only:
        payload["reduceOnly"] = True
    if request.post_only:
        payload["timeInForce"] = "GTX"
    for key, value in request.metadata.items():
        payload[key] = value
    return payload


def map_algo_order_request_to_binance_payload(request: OrderRequest, *, hedge_mode: bool, response_type: str = "ACK") -> dict[str, Any]:
    payload: dict[str, Any] = {
        "algoType": "CONDITIONAL",
        "symbol": request.symbol,
        "side": request.side.value.upper(),
        "type": request.order_type.value.upper(),
        "clientAlgoId": request.client_order_id,
        "newOrderRespType": response_type,
    }
    if hedge_mode:
        payload["positionSide"] = request.position_side.value.upper()
    elif request.reduce_only:
        payload["reduceOnly"] = True
    if request.quantity is not None:
        payload["quantity"] = request.quantity
    if request.price is not None:
        payload["price"] = request.price
    if request.stop_price is not None:
        payload["triggerPrice"] = request.stop_price
    if request.time_in_force is not None:
        payload["timeInForce"] = request.time_in_force.value.upper()
    for key, value in request.metadata.items():
        payload[key] = value
    return payload


def map_binance_order_to_reference(payload: dict[str, Any], *, venue: str) -> OrderReference:
    client_order_id = payload.get("clientOrderId")
    venue_order_id = str(payload.get("orderId")) if payload.get("orderId") is not None else None
    return OrderReference(
        order_id=client_order_id or f"{venue}:{venue_order_id}",
        venue=venue,
        symbol=payload["symbol"],
        client_order_id=client_order_id,
        venue_order_id=venue_order_id,
    )


def map_binance_order_to_state(payload: dict[str, Any], *, venue: str, account_id: str) -> OrderState:
    executed_qty = _decimal_or_none(payload.get("executedQty"))
    quantity = Decimal(str(payload.get("origQty", payload.get("quantity"))))
    remaining = quantity - executed_qty if executed_qty is not None else None
    return OrderState(
        reference=map_binance_order_to_reference(payload, venue=venue),
        account_id=account_id,
        side=Side(payload["side"].lower()),
        order_type=BINANCE_TO_ORDER_TYPE[payload["type"]],
        position_side=_map_position_side(payload.get("positionSide")),
        status=BINANCE_TO_ORDER_STATUS.get(payload.get("status", "NEW"), OrderStatus.SUBMITTED),
        quantity=quantity,
        executed_quantity=executed_qty,
        remaining_quantity=remaining,
        avg_price=_positive_decimal_or_none(payload.get("avgPrice")),
        price=_positive_decimal_or_none(payload.get("price")),
        stop_price=_positive_decimal_or_none(payload.get("stopPrice")),
        time_in_force=BINANCE_TO_TIF.get(payload.get("timeInForce")),
        reduce_only=bool(payload.get("reduceOnly", False)),
        post_only=payload.get("timeInForce") == "GTX",
    )


def map_binance_order_to_ack(payload: dict[str, Any], *, venue: str) -> OrderAck:
    return OrderAck(reference=map_binance_order_to_reference(payload, venue=venue))


def map_binance_order_to_receipt(payload: dict[str, Any], *, venue: str, account_id: str, intent_id: str) -> SubmissionReceipt:
    state = map_binance_order_to_state(payload, venue=venue, account_id=account_id)
    ack = OrderAck(reference=state.reference, status=state.status)
    return SubmissionReceipt(intent_id=intent_id, accepted=True, primary_order=ack, message=payload.get("status"))


def map_binance_algo_to_reference(payload: dict[str, Any], *, venue: str) -> OrderReference:
    client_order_id = payload.get("clientAlgoId")
    venue_order_id = str(payload.get("algoId")) if payload.get("algoId") is not None else None
    symbol = payload.get("symbol", "UNKNOWN")
    return OrderReference(
        order_id=client_order_id or f"{venue}:algo:{venue_order_id}",
        venue=venue,
        symbol=symbol,
        client_order_id=client_order_id,
        venue_order_id=venue_order_id,
    )


def map_binance_algo_to_state(payload: dict[str, Any], *, venue: str, account_id: str) -> OrderState:
    return OrderState(
        reference=map_binance_algo_to_reference(payload, venue=venue),
        account_id=account_id,
        side=Side(payload["side"].lower()),
        order_type=BINANCE_TO_ORDER_TYPE[payload.get("orderType", payload.get("type"))],
        position_side=_map_position_side(payload.get("positionSide")),
        status=BINANCE_ALGO_TO_ORDER_STATUS.get(payload.get("algoStatus", "NEW"), OrderStatus.ACCEPTED),
        quantity=Decimal(str(payload["quantity"])),
        executed_quantity=None,
        remaining_quantity=Decimal(str(payload["quantity"])),
        avg_price=_positive_decimal_or_none(payload.get("actualPrice")),
        price=_positive_decimal_or_none(payload.get("price")),
        stop_price=_positive_decimal_or_none(payload.get("triggerPrice")),
        time_in_force=BINANCE_TO_TIF.get(payload.get("timeInForce")),
        reduce_only=bool(payload.get("reduceOnly", False)),
        post_only=False,
    )


def map_binance_algo_to_receipt(payload: dict[str, Any], *, venue: str, account_id: str, intent_id: str) -> SubmissionReceipt:
    state = map_binance_algo_to_state(payload, venue=venue, account_id=account_id)
    ack = OrderAck(reference=state.reference, status=state.status)
    return SubmissionReceipt(intent_id=intent_id, accepted=True, primary_order=ack, message=payload.get("algoStatus"))


def map_binance_balance(payload: dict[str, Any], *, venue: str, account_id: str) -> BalanceSnapshot:
    return BalanceSnapshot(
        account_id=account_id,
        venue=venue,
        asset=payload["asset"],
        wallet_balance=payload["balance"],
        available_balance=payload["availableBalance"],
        cross_wallet_balance=payload.get("crossWalletBalance"),
        unrealized_pnl=payload.get("crossUnPnl"),
    )


def map_binance_position(payload: dict[str, Any], *, venue: str, account_id: str) -> PositionSnapshot:
    return PositionSnapshot(
        account_id=account_id,
        venue=venue,
        symbol=payload["symbol"],
        position_side=_map_position_side(payload.get("positionSide")),
        quantity=payload.get("positionAmt", "0"),
        entry_price=_positive_decimal_or_none(payload.get("entryPrice")),
        break_even_price=_positive_decimal_or_none(payload.get("breakEvenPrice")),
        mark_price=_positive_decimal_or_none(payload.get("markPrice")),
        unrealized_pnl=payload.get("unRealizedProfit"),
        realized_pnl=payload.get("realizedPnl"),
        margin_mode=_margin_mode_from_payload(payload),
    )


def map_binance_account_state(
    payload: dict[str, Any],
    *,
    venue: str,
    account_id: str,
    account_mode: AccountMode,
    position_details: list[dict[str, Any]] | None = None,
) -> AccountStateSnapshot:
    details_by_key: dict[tuple[str, PositionSide], dict[str, Any]] = {}
    for item in position_details or ():
        details_by_key[(item["symbol"], _map_position_side(item.get("positionSide")))] = item

    assets = tuple(
        AccountAssetSnapshot(
            account_id=account_id,
            venue=venue,
            asset=item["asset"],
            wallet_balance=item["walletBalance"],
            unrealized_profit=item["unrealizedProfit"],
            margin_balance=item["marginBalance"],
            maint_margin=item["maintMargin"],
            initial_margin=item["initialMargin"],
            position_initial_margin=item["positionInitialMargin"],
            open_order_initial_margin=item["openOrderInitialMargin"],
            cross_wallet_balance=item["crossWalletBalance"],
            cross_unpnl=item["crossUnPnl"],
            available_balance=item["availableBalance"],
            max_withdraw_amount=item["maxWithdrawAmount"],
            updated_at=_timestamp_or_now(item.get("updateTime")),
        )
        for item in payload.get("assets", [])
    )

    positions = tuple(
        _map_account_position_snapshot(
            item,
            detail=details_by_key.get((item["symbol"], _map_position_side(item.get("positionSide")))),
            venue=venue,
            account_id=account_id,
        )
        for item in payload.get("positions", [])
    )

    return AccountStateSnapshot(
        account_id=account_id,
        venue=venue,
        account_mode=account_mode,
        multi_assets_mode=_bool_or_none(payload.get("multiAssetsMargin")),
        total_initial_margin=payload.get("totalInitialMargin", "0"),
        total_maint_margin=payload.get("totalMaintMargin", "0"),
        total_wallet_balance=payload.get("totalWalletBalance", "0"),
        total_unrealized_profit=payload.get("totalUnrealizedProfit", "0"),
        total_margin_balance=payload.get("totalMarginBalance", "0"),
        total_position_initial_margin=payload.get("totalPositionInitialMargin", "0"),
        total_open_order_initial_margin=payload.get("totalOpenOrderInitialMargin", "0"),
        total_cross_wallet_balance=payload.get("totalCrossWalletBalance", "0"),
        total_cross_unpnl=payload.get("totalCrossUnPnl", "0"),
        available_balance=payload.get("availableBalance", "0"),
        max_withdraw_amount=payload.get("maxWithdrawAmount", "0"),
        assets=assets,
        positions=positions,
        updated_at=utc_now(),
    )


def map_binance_order_history_entry(payload: dict[str, Any], *, venue: str, account_id: str) -> OrderHistoryEntry:
    executed_qty = _decimal_or_none(payload.get("executedQty"))
    quantity = Decimal(str(payload.get("origQty", payload.get("quantity"))))
    remaining = quantity - executed_qty if executed_qty is not None else None
    return OrderHistoryEntry(
        reference=map_binance_order_to_reference(payload, venue=venue),
        account_id=account_id,
        side=Side(payload["side"].lower()),
        order_type=BINANCE_TO_ORDER_TYPE[payload["type"]],
        position_side=_map_position_side(payload.get("positionSide")),
        status=BINANCE_TO_ORDER_STATUS.get(payload.get("status", "NEW"), OrderStatus.SUBMITTED),
        quantity=quantity,
        executed_quantity=executed_qty,
        remaining_quantity=remaining,
        avg_price=_positive_decimal_or_none(payload.get("avgPrice")),
        price=_positive_decimal_or_none(payload.get("price")),
        stop_price=_positive_decimal_or_none(payload.get("stopPrice")),
        time_in_force=BINANCE_TO_TIF.get(payload.get("timeInForce")),
        reduce_only=bool(payload.get("reduceOnly", False)),
        post_only=payload.get("timeInForce") == "GTX",
        close_position=_bool_or_none(payload.get("closePosition")),
        transport=OrderTransport.STANDARD,
        created_at=_timestamp_or_now(payload.get("time")),
        updated_at=_timestamp_or_now(payload.get("updateTime")),
    )


def map_binance_algo_history_entry(payload: dict[str, Any], *, venue: str, account_id: str) -> OrderHistoryEntry:
    quantity = Decimal(str(payload["quantity"]))
    status = BINANCE_ALGO_TO_ORDER_STATUS.get(payload.get("algoStatus", "NEW"), OrderStatus.ACCEPTED)
    remaining = None if status == OrderStatus.FILLED else quantity
    return OrderHistoryEntry(
        reference=map_binance_algo_to_reference(payload, venue=venue),
        account_id=account_id,
        side=Side(payload["side"].lower()),
        order_type=BINANCE_TO_ORDER_TYPE[payload.get("orderType", payload.get("type"))],
        position_side=_map_position_side(payload.get("positionSide")),
        status=status,
        quantity=quantity,
        executed_quantity=None,
        remaining_quantity=remaining,
        avg_price=_positive_decimal_or_none(payload.get("actualPrice")),
        price=_positive_decimal_or_none(payload.get("price")),
        stop_price=_positive_decimal_or_none(payload.get("triggerPrice")),
        time_in_force=BINANCE_TO_TIF.get(payload.get("timeInForce")),
        reduce_only=bool(payload.get("reduceOnly", False)),
        post_only=False,
        close_position=_bool_or_none(payload.get("closePosition")),
        transport=OrderTransport.CONDITIONAL,
        created_at=_timestamp_or_now(payload.get("createTime")),
        updated_at=_timestamp_or_now(payload.get("updateTime")),
    )


def map_binance_trade_history_entry(payload: dict[str, Any], *, venue: str, account_id: str) -> TradeHistoryEntry:
    return TradeHistoryEntry(
        account_id=account_id,
        venue=venue,
        symbol=payload["symbol"],
        trade_id=str(payload["id"]),
        order_id=str(payload["orderId"]),
        side=Side(payload["side"].lower()),
        position_side=_map_position_side(payload.get("positionSide")),
        quantity=payload["qty"],
        price=payload["price"],
        quote_quantity=payload.get("quoteQty", "0"),
        realized_pnl=_decimal_or_none(payload.get("realizedPnl")),
        fee_amount=_decimal_or_none(payload.get("commission")),
        fee_asset=payload.get("commissionAsset"),
        liquidity=LiquidityIndicator.MAKER if bool(payload.get("maker", False)) else LiquidityIndicator.TAKER,
        occurred_at=_timestamp_or_now(payload.get("time")),
    )


def map_trade_history_to_position_history(entry: TradeHistoryEntry) -> PositionHistoryEntry:
    return PositionHistoryEntry(
        account_id=entry.account_id,
        venue=entry.venue,
        symbol=entry.symbol,
        position_side=entry.position_side,
        side=entry.side,
        quantity_delta=_signed_quantity_delta(entry.side, entry.position_side, entry.quantity),
        execution_price=entry.price,
        quote_quantity=entry.quote_quantity,
        realized_pnl=entry.realized_pnl,
        fee_amount=entry.fee_amount,
        fee_asset=entry.fee_asset,
        order_id=entry.order_id,
        trade_id=entry.trade_id,
        occurred_at=entry.occurred_at,
    )


def map_binance_income_record(payload: dict[str, Any], *, venue: str, account_id: str) -> IncomeRecord:
    symbol = payload.get("symbol") or None
    info = payload.get("info") or None
    trade_id = payload.get("tradeId") or None
    return IncomeRecord(
        account_id=account_id,
        venue=venue,
        asset=payload["asset"],
        income_type=payload["incomeType"],
        income=payload["income"],
        symbol=symbol,
        info=info,
        transaction_id=str(payload["tranId"]),
        trade_id=str(trade_id) if trade_id is not None else None,
        occurred_at=_timestamp_or_now(payload.get("time")),
    )


def map_fill_from_order(payload: dict[str, Any], *, venue: str, side: Side) -> Fill | None:
    executed_qty = _decimal_or_none(payload.get("executedQty"))
    avg_price = _positive_decimal_or_none(payload.get("avgPrice"))
    if executed_qty is None or avg_price is None or executed_qty == Decimal("0"):
        return None
    return Fill(
        order_id=str(payload.get("orderId")),
        client_order_id=payload.get("clientOrderId"),
        venue_order_id=str(payload.get("orderId")) if payload.get("orderId") is not None else None,
        venue=venue,
        symbol=payload["symbol"],
        side=side,
        quantity=executed_qty,
        price=avg_price,
        liquidity=LiquidityIndicator.UNKNOWN,
    )


def _map_position_side(value: str | None) -> PositionSide:
    if value is None:
        return PositionSide.BOTH
    return PositionSide(value.lower())


def _map_account_position_snapshot(
    payload: dict[str, Any],
    *,
    detail: dict[str, Any] | None,
    venue: str,
    account_id: str,
) -> AccountPositionSnapshot:
    source = detail or payload
    return AccountPositionSnapshot(
        account_id=account_id,
        venue=venue,
        symbol=payload["symbol"],
        position_side=_map_position_side(payload.get("positionSide")),
        quantity=source.get("positionAmt", payload.get("positionAmt", "0")),
        entry_price=_positive_decimal_or_none(source.get("entryPrice")),
        break_even_price=_positive_decimal_or_none(source.get("breakEvenPrice")),
        mark_price=_positive_decimal_or_none(source.get("markPrice")),
        unrealized_pnl=source.get("unRealizedProfit", payload.get("unrealizedProfit")),
        realized_pnl=source.get("realizedPnl"),
        margin_mode=_margin_mode_from_payload(source),
        isolated_margin=_decimal_or_none(payload.get("isolatedMargin")),
        isolated_wallet=_decimal_or_none(payload.get("isolatedWallet")),
        notional=_decimal_or_none(payload.get("notional")),
        initial_margin=_decimal_or_none(payload.get("initialMargin")),
        maint_margin=_decimal_or_none(payload.get("maintMargin")),
        updated_at=_timestamp_or_now(source.get("updateTime", payload.get("updateTime"))),
    )


def _decimal_or_none(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _positive_decimal_or_none(value: Any) -> Decimal | None:
    if value is None:
        return None
    decimal_value = Decimal(str(value))
    if decimal_value <= Decimal("0"):
        return None
    return decimal_value


def _timestamp_or_now(value: Any):
    if value is None:
        return utc_now()
    milliseconds = int(value)
    if milliseconds <= 0:
        return utc_now()
    return from_unix_ms(milliseconds)


def _bool_or_none(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1"}:
            return True
        if lowered in {"false", "0"}:
            return False
    return bool(value)


def _margin_mode_from_payload(payload: dict[str, Any]) -> MarginMode:
    margin_type = str(payload.get("marginType", "")).lower()
    if margin_type == "cross":
        return MarginMode.CROSS
    if margin_type == "isolated":
        return MarginMode.ISOLATED
    return MarginMode.UNKNOWN


def _signed_quantity_delta(side: Side, position_side: PositionSide, quantity: Decimal) -> Decimal:
    if position_side == PositionSide.SHORT:
        return quantity if side == Side.SELL else -quantity
    return quantity if side == Side.BUY else -quantity
