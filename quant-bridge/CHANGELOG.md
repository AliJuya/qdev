# Changelog

## 0.2.0

- added broker-neutral account-state and history contracts
- added async and sync bridge APIs for account snapshot, order history, trade history, income history, realized pnl history, and derived position history
- extended the Binance USD-M adapter with current account, historical order, trade, and income reads
- documented Binance-specific history constraints and the trade-derived position-history rule
- added a read-only live Binance explorer script for direct CLI inspection of live bridge results

## 0.1.0

- initialized the QuantBridge package foundation
- added exact-decimal core invariants and versioned contracts
- added async public API boundary and adapter protocol
- added event codec and in-memory journal/store primitives
- added initial config, registry, and security modules
- added architecture guard tests and first ADRs
