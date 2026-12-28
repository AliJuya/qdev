# ADR 0001: Versioned Broker-Neutral Contracts

## Status

Accepted

## Decision

All durable request, event, and state models use explicit `schema_version` fields and inherit from a shared immutable base model.

## Why

`QuantBridge` sits between runtime strategy systems and external venues. Its payloads will appear in:

- event journals
- reconciliation outputs
- tests
- operational tooling
- future migrations

Schema drift without explicit versioning would make replay and compatibility unsafe.

## Consequences

- every contract class gets a stable schema identifier
- event decoding routes by `schema_version`
- future breaking changes should create new schema versions, not silent mutations
