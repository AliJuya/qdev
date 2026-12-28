# Open Questions

## Graphify

- What is the approved installation path for Graphify in this environment?
- Should the repo standardize on `graphify . --update` or on an environment-specific wrapper command?

## Versioned Data-State Files

- Are `_exchange_info/*.json` and `_universe/*.json` intended curated source-of-truth snapshots, or are they generated operational outputs that only happen to be tracked today?
- If they are intentionally versioned, where is the regeneration contract documented?

## API Documentation Ownership

- Should `qabyss/provider/ABYSS_API.md` remain the package-local deep reference while `docs/api.md` stays the onboarding surface?
- Or should API docs eventually live in a single canonical location?

## Architecture

- When the active-use constraint is lifted, should `qabyss/__main__.py` be split into command modules?
- Should `qabyss/ingest/updater.py` be decomposed into monthly, daily, cleanup, and universe orchestration modules?

## Dataset Roadmap

- Are `trades`, `book_ticker`, and `funding_rate` meant to become first-class local datasets soon, or are they only placeholders for future expansion?

## Continuation Discipline

- Should this repository add a repo-specific `AGENTS.md` to supplement the global rules with local policy for tracked data-state files, research outputs, and Graphify usage?
