from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Sequence

from qmyth.core.constants import AGG_TRADE_SOURCE_COLUMNS, KLINE_SOURCE_COLUMNS
from qmyth.core.contracts import FeatureContext, FeatureFrame
from qmyth.core.errors import DependencyUnavailableError


class AbyssFrameSource:
    def __init__(
        self,
        abyss_api: object | None = None,
        *,
        data_root: str | Path | None = None,
        exchange: str = "binance",
        market: str = "usdm_futures",
        qabyss_repo: str | Path | None = None,
    ) -> None:
        self.abyss_api = abyss_api or self._build_abyss_api(
            data_root=data_root,
            exchange=exchange,
            market=market,
            qabyss_repo=qabyss_repo,
        )

    def read_klines(
        self,
        *,
        symbols: str | Sequence[str],
        interval: str,
        start: object | None = None,
        end: object | None = None,
        columns: Sequence[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
    ) -> FeatureFrame:
        normalized_columns = tuple(columns) if columns is not None else KLINE_SOURCE_COLUMNS
        frame = self.abyss_api.read(
            dataset="klines",
            symbols=symbols,
            interval=interval,
            start=start,
            end=end,
            columns=normalized_columns,
            engine="arrow",
            output="pandas",
            timestamp_mode=timestamp_mode,
            numeric_mode=numeric_mode,
            include_symbol_column=True,
        )
        context = FeatureContext.from_frame(frame, dataset="klines", source="qabyss.read")
        return FeatureFrame.from_pandas(frame, dataset="klines", context=context)

    def read_agg_trades(
        self,
        *,
        symbols: str | Sequence[str],
        start: object | None = None,
        end: object | None = None,
        columns: Sequence[str] | None = None,
        timestamp_mode: str = "datetime",
        numeric_mode: str = "float64",
    ) -> FeatureFrame:
        normalized_columns = tuple(columns) if columns is not None else AGG_TRADE_SOURCE_COLUMNS
        frame = self.abyss_api.read(
            dataset="agg_trades",
            symbols=symbols,
            start=start,
            end=end,
            columns=normalized_columns,
            engine="arrow",
            output="pandas",
            timestamp_mode=timestamp_mode,
            numeric_mode=numeric_mode,
            include_symbol_column=True,
        )
        context = FeatureContext.from_frame(frame, dataset="agg_trades", source="qabyss.read")
        return FeatureFrame.from_pandas(frame, dataset="agg_trades", context=context)

    def coerce(self, frame: Any, *, dataset: str) -> FeatureFrame:
        context = FeatureContext.from_frame(frame, dataset=dataset, source="qabyss.frame")
        return FeatureFrame.from_pandas(frame, dataset=dataset, context=context)

    def _build_abyss_api(
        self,
        *,
        data_root: str | Path | None,
        exchange: str,
        market: str,
        qabyss_repo: str | Path | None,
    ) -> object:
        qabyss_module = _import_qabyss(qabyss_repo=qabyss_repo)
        path_value = None if data_root is None else Path(data_root)
        return qabyss_module.AbyssAPI(data_root=path_value, exchange=exchange, market=market)


def _import_qabyss(*, qabyss_repo: str | Path | None = None):
    try:
        import qabyss

        return qabyss
    except ImportError:
        candidate_roots = _candidate_qabyss_import_roots(qabyss_repo=qabyss_repo)
        for candidate in candidate_roots:
            if candidate.is_dir() and (candidate / "qabyss" / "__init__.py").exists():
                candidate_text = str(candidate)
                if candidate_text not in sys.path:
                    sys.path.insert(0, candidate_text)
                import qabyss

                return qabyss
    raise DependencyUnavailableError(
        "Unable to import qabyss. Install quant-abyss as a package or point qabyss_repo at the repo root."
    )


def _candidate_qabyss_import_roots(*, qabyss_repo: str | Path | None) -> tuple[Path, ...]:
    candidate_repo_roots = _candidate_qabyss_repo_roots(qabyss_repo=qabyss_repo)
    import_roots: list[Path] = []
    for repo_root in candidate_repo_roots:
        for candidate in (repo_root, repo_root / "src"):
            if candidate not in import_roots:
                import_roots.append(candidate)
    return tuple(import_roots)


def _candidate_qabyss_repo_roots(*, qabyss_repo: str | Path | None) -> tuple[Path, ...]:
    if qabyss_repo is not None:
        return (Path(qabyss_repo).expanduser().resolve(),)
    repo_root = Path(__file__).resolve().parents[3]
    cwd_parent = Path.cwd().parent
    return (
        repo_root.parent / "quant-abyss",
        repo_root.parent / "QuantAbyss",
        cwd_parent / "quant-abyss",
        cwd_parent / "QuantAbyss",
    )
