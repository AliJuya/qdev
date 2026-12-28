# Open Questions

## Naming Stability

Current import name:

- `qsyntheke`

Repo name:

- `quant-syntheke`

This is intentional for now, but the broader naming convention across sibling repos should be frozen before large downstream migrations begin.

## Contract Expansion Gate

When should a new contract family be added?

Suggested rule:

- only after a real downstream repo needs it
- and only when it represents a stable boundary, not temporary implementation detail

## Schema Versioning

We still need a firm rule for:

- contract version fields
- deprecation windows
- JSON compatibility policy

## Cross-Repo Fixtures

Should this repo own canonical JSON fixtures for:

- bars
- fills
- manifests
- risk decisions

Probably yes, but only when sibling conformance tests begin depending on them.
