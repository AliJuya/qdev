from qbridge.contracts.capabilities import BrokerCapabilities


BINANCE_USDM_CAPABILITIES = BrokerCapabilities(
    venue="binance_usdm",
    supports_market=True,
    supports_limit=True,
    supports_stop_market=True,
    supports_stop_limit=True,
    supports_take_profit=True,
    supports_trailing_stop=True,
    supports_bracket_order=False,
    supports_oco=False,
    supports_reduce_only=True,
    supports_post_only=True,
    supports_cancel_replace=True,
    supports_partial_fill_events=True,
    supports_position_mode=True,
    supports_subaccounts=True,
)
