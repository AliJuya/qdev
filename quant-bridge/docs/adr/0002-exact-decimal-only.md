# ADR 0002: Exact Decimal Only

## Status

Accepted

## Decision

Execution contracts reject `float` inputs and normalize monetary and quantity values through exact `Decimal` parsing.

## Why

Order validation, filter checks, idempotent request generation, and reconciliation must not depend on binary floating point behavior.

## Consequences

- contract validation rejects `float`
- tests enforce this boundary
- adapters may convert to venue-specific string payloads only at the edge
